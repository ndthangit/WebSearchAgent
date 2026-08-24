from __future__ import annotations

from pathlib import Path

from deepagents.backends import LocalShellBackend


class WorkspaceShellBackend(LocalShellBackend):
	"""Keep agent file operations inside the workspace with intuitive paths.

	Deep Agents presents workspace paths as virtual absolute paths (for example
	``/hello.txt``), while some container tasks provide the physical workspace
	prefix explicitly (for example ``/app/re.json``). Accept both forms without
	doubling the workspace prefix.
	"""

	def _resolve_path(self, key: str) -> Path:
		path = Path(key)
		if path.is_absolute():
			resolved = path.resolve()
			try:
				relative = resolved.relative_to(self.cwd)
			except ValueError:
				pass
			else:
				# Delegate the security and symlink checks to the upstream virtual
				# resolver after removing the already-present physical prefix.
				return super()._resolve_path(relative.as_posix())
		return super()._resolve_path(key)
