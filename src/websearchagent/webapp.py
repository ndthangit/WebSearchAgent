from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import asdict
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agent import SearchResult, ask_agent, clear_agent_session
from .config.config import get_settings, repo_root
from .models.session import SessionRepository, StoredSession


class ChatRequest(BaseModel):
	session_id: str = Field(min_length=1)
	message: str = Field(min_length=1, max_length=4000)


class ChatSource(BaseModel):
	title: str
	url: str
	snippet: str


class ChatResponse(BaseModel):
	answer: str
	sources: list[ChatSource] = Field(default_factory=list)
	error: str | None = None


class SessionMessageResponse(BaseModel):
	id: int
	role: str
	content: str
	sources: list[ChatSource] = Field(default_factory=list)
	error: str | None = None


class SessionResponse(BaseModel):
	id: str
	title: str
	messages: list[SessionMessageResponse] = Field(default_factory=list)
	updatedAt: int


def _dist_dir() -> Path:
	return repo_root() / "src" / "web" / "dist"


def _serialize_sources(results: object) -> list[ChatSource]:
	items: list[ChatSource] = []
	for result in results or []:
		if isinstance(result, SearchResult):
			items.append(ChatSource(**asdict(result)))
		elif isinstance(result, dict):
			items.append(
				ChatSource(
					title=str(result.get("title", "")),
					url=str(result.get("url", "")),
					snippet=str(result.get("snippet", "")),
				)
			)
	return items


def _serialize_session(session: StoredSession) -> SessionResponse:
	return SessionResponse(
		id=session.id,
		title=session.title,
		messages=[
			SessionMessageResponse(
				id=message.id,
				role=message.role,
				content=message.content,
				sources=[ChatSource(**source) for source in message.sources],
				error=message.error,
			)
			for message in session.messages
		],
		updatedAt=session.updated_at,
	)


def create_app() -> FastAPI:
	app = FastAPI(title="WebSearchAgent Web", version="0.1.0")
	repository = SessionRepository(get_settings().DATABASE_PATH)
	app.add_middleware(
		CORSMiddleware,
		allow_origins=["*"],
		allow_credentials=True,
		allow_methods=["*"],
		allow_headers=["*"],
	)

	@app.get("/api/health")
	async def health() -> dict[str, str]:
		return {"status": "ok"}

	@app.get("/api/sessions", response_model=list[SessionResponse])
	async def list_sessions() -> list[SessionResponse]:
		return [_serialize_session(session) for session in repository.list_sessions()]

	@app.post("/api/sessions", response_model=SessionResponse, status_code=201)
	async def create_session() -> SessionResponse:
		return _serialize_session(repository.create_session())

	@app.delete("/api/sessions/{session_id}", status_code=204)
	async def delete_session(session_id: str) -> None:
		if not repository.delete_session(session_id):
			raise HTTPException(status_code=404, detail="Session not found")
		clear_agent_session(session_id)

	@app.delete("/api/sessions/{session_id}/messages", status_code=204)
	async def clear_session(session_id: str) -> None:
		if not repository.session_exists(session_id):
			raise HTTPException(status_code=404, detail="Session not found")
		repository.clear_session(session_id)
		clear_agent_session(session_id)

	@app.post("/api/chat", response_model=ChatResponse)
	async def chat(request: ChatRequest) -> ChatResponse:
		query = request.message.strip()
		if not query:
			raise HTTPException(status_code=400, detail="Message must not be empty")
		if not repository.session_exists(request.session_id):
			raise HTTPException(status_code=404, detail="Session not found")

		repository.append_message(request.session_id, "user", query)
		try:
			state = ask_agent(query, request.session_id)
		except Exception as exc:  # pragma: no cover
			repository.append_message(
				request.session_id,
				"assistant",
				f"Không thể xử lý yêu cầu: {exc}",
				error=str(exc),
			)
			raise HTTPException(status_code=503, detail=str(exc)) from exc

		answer = str(state.get("answer", "")).strip() or "Mình chưa tạo được câu trả lời cho truy vấn này."
		error = state.get("error")
		sources = _serialize_sources(state.get("results", []))
		repository.append_message(
			request.session_id,
			"assistant",
			answer,
			sources=[source.model_dump() for source in sources],
			error=str(error) if error else None,
		)
		return ChatResponse(answer=answer, sources=sources, error=str(error) if error else None)

	dist_dir = _dist_dir()
	assets_dir = dist_dir / "assets"
	if assets_dir.exists():
		app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

		@app.get("/{path:path}", include_in_schema=False)
		async def spa(path: str):
			if path.startswith("api/"):
				raise HTTPException(status_code=404, detail="Not found")
			candidate = dist_dir / path
			if path and candidate.is_file():
				return FileResponse(candidate)
			index_file = dist_dir / "index.html"
			if index_file.is_file():
				return FileResponse(index_file)
			return HTMLResponse(
				"<h1>WebSearchAgent</h1><p>Build the frontend with <code>npm run build</code> in src/web first.</p>"
			)
	return app


app = create_app()


def main() -> None:
	parser = ArgumentParser(prog="websearchagent-web")
	parser.add_argument("--host", default="127.0.0.1")
	parser.add_argument("--port", type=int, default=8000)
	parser.add_argument("--reload", action="store_true")
	args = parser.parse_args()
	uvicorn.run("websearchagent.webapp:app", host=args.host, port=args.port, reload=args.reload)
