from __future__ import annotations

import json
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4


@dataclass(slots=True)
class StoredMessage:
	id: int
	role: str
	content: str
	sources: list[dict[str, str]] = field(default_factory=list)
	error: str | None = None


@dataclass(slots=True)
class StoredSession:
	id: str
	title: str
	messages: list[StoredMessage]
	updated_at: int


class SessionRepository:
	def __init__(self, database_path: Path):
		self.database_path = database_path
		self.database_path.parent.mkdir(parents=True, exist_ok=True)
		self._lock = threading.RLock()
		self._initialize()

	def _connect(self) -> sqlite3.Connection:
		connection = sqlite3.connect(self.database_path, timeout=30)
		connection.row_factory = sqlite3.Row
		connection.execute("PRAGMA journal_mode=WAL")
		connection.execute("PRAGMA foreign_keys=ON")
		return connection

	def _initialize(self) -> None:
		with self._connect() as connection:
			connection.executescript(
				"""
				CREATE TABLE IF NOT EXISTS chat_sessions (
					id TEXT PRIMARY KEY,
					title TEXT NOT NULL,
					created_at INTEGER NOT NULL,
					updated_at INTEGER NOT NULL
				);
				CREATE TABLE IF NOT EXISTS chat_messages (
					id INTEGER PRIMARY KEY AUTOINCREMENT,
					session_id TEXT NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
					role TEXT NOT NULL,
					content TEXT NOT NULL,
					sources_json TEXT NOT NULL DEFAULT '[]',
					error TEXT,
					created_at INTEGER NOT NULL
				);
				"""
			)

	def create_session(self) -> StoredSession:
		now = int(time.time() * 1000)
		session_id = str(uuid4())
		with self._lock, self._connect() as connection:
			connection.execute(
				"INSERT INTO chat_sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
				(session_id, "Cuộc trò chuyện mới", now, now),
			)
		return StoredSession(session_id, "Cuộc trò chuyện mới", [], now)

	def session_exists(self, session_id: str) -> bool:
		with self._connect() as connection:
			row = connection.execute("SELECT 1 FROM chat_sessions WHERE id = ?", (session_id,)).fetchone()
		return row is not None

	def list_sessions(self) -> list[StoredSession]:
		with self._connect() as connection:
			rows = connection.execute("SELECT * FROM chat_sessions ORDER BY updated_at DESC").fetchall()
			return [self._hydrate(connection, row) for row in rows]

	def append_message(
		self,
		session_id: str,
		role: str,
		content: str,
		*,
		sources: list[dict[str, str]] | None = None,
		error: str | None = None,
	) -> StoredMessage:
		now = int(time.time() * 1000)
		with self._lock, self._connect() as connection:
			cursor = connection.execute(
				"INSERT INTO chat_messages (session_id, role, content, sources_json, error, created_at) VALUES (?, ?, ?, ?, ?, ?)",
				(session_id, role, content, json.dumps(sources or [], ensure_ascii=False), error, now),
			)
			if role == "user":
				connection.execute(
					"UPDATE chat_sessions SET title = CASE WHEN NOT EXISTS (SELECT 1 FROM chat_messages WHERE session_id = ? AND id != ?) THEN ? ELSE title END, updated_at = ? WHERE id = ?",
					(session_id, cursor.lastrowid, content[:38], now, session_id),
				)
			else:
				connection.execute("UPDATE chat_sessions SET updated_at = ? WHERE id = ?", (now, session_id))
		return StoredMessage(int(cursor.lastrowid), role, content, sources or [], error)

	def clear_session(self, session_id: str) -> None:
		now = int(time.time() * 1000)
		with self._lock, self._connect() as connection:
			connection.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
			connection.execute(
				"UPDATE chat_sessions SET title = ?, updated_at = ? WHERE id = ?",
				("Cuộc trò chuyện mới", now, session_id),
			)

	def delete_session(self, session_id: str) -> bool:
		with self._lock, self._connect() as connection:
			cursor = connection.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
		return cursor.rowcount > 0

	def _hydrate(self, connection: sqlite3.Connection, row: sqlite3.Row) -> StoredSession:
		message_rows = connection.execute(
			"SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id",
			(row["id"],),
		).fetchall()
		messages = [
			StoredMessage(
				id=message["id"],
				role=message["role"],
				content=message["content"],
				sources=json.loads(message["sources_json"]),
				error=message["error"],
			)
			for message in message_rows
		]
		return StoredSession(row["id"], row["title"], messages, row["updated_at"])
