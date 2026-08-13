from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path
from uuid import uuid4

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from .agent import ask_agent, clear_agent_session, upload_agent_file
from .config.config import get_settings


console = Console()


def _render_answer(answer: str) -> None:
    console.print(Panel(answer, title="WebSearchAgent", border_style="cyan"))


def _render_error(error: Exception) -> None:
    console.print(f"[red]Khong the khoi tao hoac chay agent:[/red] {error}")


def _render_help() -> None:
    help_table = Table(title="Lệnh hỗ trợ", show_header=True, header_style="bold magenta")
    help_table.add_column("Lệnh")
    help_table.add_column("Mô tả")
    help_table.add_row("/new", "Tạo session mới")
    help_table.add_row("/reset", "Xóa checkpoint của session hiện tại")
    help_table.add_row("/upload <đường-dẫn>", "Đưa file vào workspace của session")
    help_table.add_row("/session", "Hiển thị session ID hiện tại")
    help_table.add_row("/workspace", "Hiển thị thư mục workspace vật lý")
    help_table.add_row("/clear", "Xóa màn hình terminal")
    help_table.add_row("/help", "Hiển thị trợ giúp")
    help_table.add_row("/exit", "Thoát chương trình")
    console.print(help_table)


def _upload_file(source_value: str, session_id: str) -> None:
    source = Path(source_value.strip().strip('"')).expanduser().resolve()
    if not source.is_file():
        console.print(f"[red]Không tìm thấy file:[/red] {source}")
        return

    data = source.read_bytes()
    if len(data) > 10 * 1024 * 1024:
        console.print("[red]File vượt quá giới hạn 10 MB.[/red]")
        return

    text_suffixes = {".txt", ".md", ".json", ".csv", ".xml", ".yaml", ".yml", ".py", ".js", ".ts", ".tsx", ".css", ".html"}
    if source.suffix.lower() in text_suffixes:
        content = data.decode("utf-8", errors="replace")
        encoding = "utf-8"
    else:
        content = base64.b64encode(data).decode("ascii")
        encoding = "base64"

    destination = f"/sessions/{session_id}/uploads/{source.name}"
    upload_agent_file(session_id, destination, content, encoding)
    console.print(f"[green]Đã upload:[/green] {destination}")


def _run_once(query: str, session_id: str, plain: bool = False) -> int:
    try:
        state = ask_agent(query, session_id)
    except (RuntimeError, OSError) as exc:
        if plain:
            console.print(str(exc), style="red", markup=False, stderr=True)
        else:
            _render_error(exc)
        return 1

    answer = str(state.get("answer", ""))
    if plain:
        console.print(answer, markup=False)
    else:
        _render_answer(answer)
    return 0


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="websearchagent",
        description="WebSearchAgent CLI. Use the 'run' command to start the agent.",
        epilog=(
            "Examples:\n"
            "  websearchagent run\n"
            "  websearchagent run --prompt \"Research LangGraph\"\n"
            "  websearchagent run --prompt \"Continue\" --session my-session --plain"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("command", choices=("run",), help="Run the agent")
    parser.add_argument("--prompt", help="Send one request to the agent, then exit")
    parser.add_argument("--session", help="Reuse a session ID; defaults to a new session")
    parser.add_argument("--plain", action="store_true", help="Print only the answer, without a Rich panel")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    session_id = args.session or str(uuid4())
    query = (args.prompt or "").strip()
    if not query and not sys.stdin.isatty():
        query = sys.stdin.read().strip()
    if query:
        return _run_once(query, session_id, plain=args.plain)

    console.print(
        Panel(
            "Deep WebSearchAgent\nNhập câu hỏi hoặc dùng /help để xem các lệnh.",
            border_style="green",
        )
    )

    while True:
        query = Prompt.ask("[bold cyan]Bạn[/bold cyan]").strip()

        if query.lower() in {"/exit", "/quit", "exit", "quit"}:
            console.print("Tạm biệt.")
            return 0

        if query.lower() == "/clear":
            console.clear()
            continue

        if query.lower() in {"/help", "help"}:
            _render_help()
            continue

        if query.lower() == "/new":
            session_id = str(uuid4())
            console.print(f"[green]Đã tạo session mới:[/green] {session_id}")
            continue

        if query.lower() == "/reset":
            clear_agent_session(session_id)
            console.print("[green]Đã xóa checkpoint của session hiện tại.[/green]")
            continue

        if query.lower() == "/session":
            console.print(f"[cyan]Session:[/cyan] {session_id}")
            continue

        if query.lower() == "/workspace":
            console.print(f"[cyan]Workspace:[/cyan] {get_settings().AGENT_WORKSPACE_PATH.resolve()}")
            continue

        if query.lower().startswith("/upload"):
            source_value = query[len("/upload"):].strip()
            if not source_value:
                console.print("[yellow]Cách dùng: /upload <đường-dẫn-file>[/yellow]")
            else:
                _upload_file(source_value, session_id)
            continue

        try:
            state = ask_agent(query, session_id)
        except (RuntimeError, OSError) as exc:
            _render_error(exc)
            continue
        _render_answer(state.get("answer", ""))


if __name__ == "__main__":
    raise SystemExit(main())
