from __future__ import annotations

import json
from pathlib import Path
from collections.abc import Iterable

import nbformat

from .config import WorkspaceConfig


class NotebookWorkspace:
    """Utility class to resolve, validate and mutate notebooks within the workspace."""

    def __init__(self, config: WorkspaceConfig) -> None:
        self._config = config

    @property
    def root(self) -> Path:
        return self._config.root

    def resolve(self, relative_path: str) -> Path:
        path = (self._config.root / relative_path).resolve()
        if not self._config.is_allowed(path):
            raise PermissionError(f"Path {path} is outside of allowed workspace scope")
        return path

    def iter_notebooks(self) -> Iterable[Path]:
        for path in self._config.root.rglob("*.ipynb"):
            if self._config.is_allowed(path):
                yield path

    def read(self, relative_path: str) -> nbformat.NotebookNode:
        notebook_path = self.resolve(relative_path)
        with notebook_path.open("r", encoding="utf-8") as handle:
            return nbformat.read(handle, as_version=4)

    def write(self, relative_path: str, notebook: nbformat.NotebookNode) -> None:
        notebook_path = self.resolve(relative_path)
        with notebook_path.open("w", encoding="utf-8") as handle:
            nbformat.write(notebook, handle)

    def ensure_exists(self, relative_path: str) -> None:
        notebook_path = self.resolve(relative_path)
        if notebook_path.exists():
            return
        notebook_path.parent.mkdir(parents=True, exist_ok=True)
        nb = nbformat.v4.new_notebook()
        with notebook_path.open("w", encoding="utf-8") as handle:
            nbformat.write(nb, handle)

    def to_json(self, notebook: nbformat.NotebookNode) -> str:
        return json.dumps(notebook, ensure_ascii=False, indent=2)
