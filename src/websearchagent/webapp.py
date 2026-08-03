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

from .agent import SearchResult, ask_agent
from .config.config import repo_root


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatSource(BaseModel):
    title: str
    url: str
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource] = Field(default_factory=list)
    error: str | None = None


def _dist_dir() -> Path:
    return repo_root() / "src" / "web" / "dist"


def _serialize_sources(results: object) -> list[ChatSource]:
    items: list[ChatSource] = []
    for result in results or []:
        if isinstance(result, SearchResult):
            items.append(ChatSource(**asdict(result)))
            continue

        if isinstance(result, dict):
            items.append(
                ChatSource(
                    title=str(result.get("title", "")),
                    url=str(result.get("url", "")),
                    snippet=str(result.get("snippet", "")),
                )
            )

    return items


def create_app() -> FastAPI:
    app = FastAPI(title="WebSearchAgent Web", version="0.1.0")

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

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest) -> ChatResponse:
        query = request.message.strip()
        if not query:
            raise HTTPException(status_code=400, detail="Message must not be empty")

        try:
            state = ask_agent(query)
        except Exception as exc:  # pragma: no cover - converted to HTTP response
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        answer = str(state.get("answer", "")).strip()
        if not answer:
            answer = "Mình chưa tạo được câu trả lời cho truy vấn này."

        error = state.get("error")
        sources = _serialize_sources(state.get("results", []))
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
                "<h1>WebSearchAgent</h1><p>Build the frontend with <code>npm run build</code> in src/web first.</p>",
                status_code=200,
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