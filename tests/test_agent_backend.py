from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from deepagents.backends import CompositeBackend, LocalShellBackend

from websearchagent.agent import _context_hub_sources, _create_backend
from websearchagent.backend import WorkspaceShellBackend


def _settings(
	tmp_path: Path,
	context_hub_agent: str = "",
) -> SimpleNamespace:
	return SimpleNamespace(
		AGENT_WORKSPACE_PATH=tmp_path,
		CONTEXT_HUB_AGENT=context_hub_agent,
	)


def test_backend_remains_local_without_context_hub(tmp_path: Path) -> None:
	backend = _create_backend(_settings(tmp_path))
	assert isinstance(backend, WorkspaceShellBackend)
	assert backend.virtual_mode is True


def test_workspace_backend_resolves_virtual_path_under_workspace(tmp_path: Path) -> None:
	backend = WorkspaceShellBackend(root_dir=tmp_path, virtual_mode=True)

	assert backend._resolve_path("/hello.txt") == tmp_path / "hello.txt"
	assert backend._resolve_path("hello.txt") == tmp_path / "hello.txt"


def test_workspace_backend_accepts_physical_workspace_path(tmp_path: Path) -> None:
	backend = WorkspaceShellBackend(root_dir=tmp_path, virtual_mode=True)
	physical_path = tmp_path / "nested" / "result.json"

	assert backend._resolve_path(str(physical_path)) == physical_path


def test_context_hub_is_mounted_at_myagent(tmp_path: Path) -> None:
	context_backend = object()
	with patch("websearchagent.agent.ContextHubBackend", return_value=context_backend) as factory:
		backend = _create_backend(_settings(tmp_path, "owner/my-agent"))

	assert isinstance(backend, CompositeBackend)
	assert isinstance(backend.default, WorkspaceShellBackend)
	assert backend.default.virtual_mode is True
	assert backend.routes == {"/.myagent/": context_backend}
	factory.assert_called_once_with("owner/my-agent")


def test_context_hub_config_is_loaded_as_memory_and_skills(tmp_path: Path) -> None:
	memory, skills = _context_hub_sources(_settings(tmp_path, "owner/my-agent"))

	assert memory == ["/AGENTS.md", "/.myagent/AGENTS.md"]
	assert skills == ["/.myagent/skills/"]


def test_context_hub_sources_are_disabled_without_repo(tmp_path: Path) -> None:
	assert _context_hub_sources(_settings(tmp_path)) == (["/AGENTS.md"], None)
