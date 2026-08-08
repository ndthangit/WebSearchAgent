from __future__ import annotations

from uuid import uuid4

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from .agent import ask_agent


console = Console()


def _render_answer(answer: str) -> None:
    console.print(Panel(answer, title="WebSearchAgent", border_style="cyan"))


def main() -> None:
    session_id = str(uuid4())
    console.print(
        Panel(
            "LangGraph WebSearchAgent\nNhập truy vấn để tìm web. Gõ /exit để thoát.",
            border_style="green",
        )
    )

    while True:
        query = Prompt.ask("[bold cyan]Bạn[/bold cyan]").strip()

        if query.lower() in {"/exit", "/quit", "exit", "quit"}:
            console.print("Tạm biệt.")
            return

        if query.lower() == "/clear":
            console.clear()
            continue

        if query.lower() in {"/help", "help"}:
            help_table = Table(title="Lệnh hỗ trợ", show_header=True, header_style="bold magenta")
            help_table.add_column("Lệnh")
            help_table.add_column("Mô tả")
            help_table.add_row("/exit", "Thoát chương trình")
            help_table.add_row("/clear", "Xóa màn hình")
            help_table.add_row("/help", "Hiển thị trợ giúp")
            console.print(help_table)
            continue

        state = ask_agent(query, session_id)
        _render_answer(state.get("answer", ""))
