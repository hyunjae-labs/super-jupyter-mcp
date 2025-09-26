from __future__ import annotations

from pathlib import Path

import nbformat

from super_jupyter_mcp.config import WorkspaceConfig
from super_jupyter_mcp.workspace import NotebookWorkspace


def test_workspace_allows_notebook(tmp_path: Path) -> None:
    notebook_path = tmp_path / "example.ipynb"
    nb = nbformat.v4.new_notebook()
    nbformat.write(nb, notebook_path.open("w", encoding="utf-8"))

    config = WorkspaceConfig(root=tmp_path, allow=("*.ipynb", "**/*.ipynb"), ignore=())
    workspace = NotebookWorkspace(config)

    loaded = workspace.read("example.ipynb")
    assert loaded["nbformat"] == 4
