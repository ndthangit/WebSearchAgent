from __future__ import annotations

import shlex
from pathlib import Path

from harbor.agents.installed.base import BaseInstalledAgent, with_prompt_template
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext


class WebSearchHarborAgent(BaseInstalledAgent):
    _PACKAGE_NAME = "websearchagent"

    @staticmethod
    def name() -> str:
        return "websearchagent"

    def version(self) -> str | None:
        return "0.1.0"

    async def install(self, environment: BaseEnvironment) -> None:
        project_root = Path(__file__).resolve().parents[1]
        wheels = sorted((project_root / "dist").glob(f"{self._PACKAGE_NAME}-*.whl"))
        if not wheels:
            raise FileNotFoundError(
                f"Wheel {self._PACKAGE_NAME}-*.whl not found in "
                f"{project_root / 'dist'}"
            )

        wheel = wheels[-1]
        remote_wheel = f"/installed-agent/{wheel.name}"
        await environment.upload_file(wheel, remote_wheel)

        await self.exec_as_root(
            environment,
            command=(
                "if command -v apt-get >/dev/null 2>&1; then "
                "apt-get update && apt-get install -y curl; "
                "elif command -v apk >/dev/null 2>&1; then "
                "apk add --no-cache curl bash python3; "
                "elif command -v dnf >/dev/null 2>&1; then "
                "dnf install -y curl; "
                "elif command -v yum >/dev/null 2>&1; then "
                "yum install -y curl; "
                "fi"
            ),
            env={"DEBIAN_FRONTEND": "noninteractive"},
        )

        await self.exec_as_agent(
            environment,
            command=(
                "if ! command -v uv >/dev/null 2>&1; then "
                "curl -LsSf https://astral.sh/uv/install.sh | sh; "
                "fi && "
                'export PATH="$HOME/.local/bin:$PATH" && '
                f"uv tool install --force {shlex.quote(remote_wheel)} && "
                "websearchagent --help"
            ),
        )

    @with_prompt_template
    async def run(
        self,
        instruction: str,
        environment: BaseEnvironment,
        context: AgentContext,
    ) -> None:
        await self.exec_as_agent(
            environment,
            command=(
                'export PATH="$HOME/.local/bin:$PATH" && '
                "mkdir -p /logs/artifacts && "
                "export LLM_TRACE_PATH=/logs/artifacts/llm-calls.jsonl && "
                f"websearchagent run --prompt {shlex.quote(instruction)} --plain "
                "2>&1 | tee /logs/artifacts/websearchagent.log; "
                "AGENT_EXIT=${PIPESTATUS[0]}; "
                "mkdir -p /logs/artifacts/app; "
                "cp -a /app/. /logs/artifacts/app/; "
                'exit "$AGENT_EXIT"'
            ),
        )

    def populate_context_post_run(self, context: AgentContext) -> None:
        return None
