from __future__ import annotations

from pathlib import Path
from collections.abc import Awaitable, Callable

import nbformat
import pytest

from super_jupyter_mcp.config import KernelRuntimeConfig, WorkspaceConfig
from super_jupyter_mcp.graph import NotebookGraph
from super_jupyter_mcp.kernel import KernelController
from super_jupyter_mcp.tools import register_notebook_tools
from super_jupyter_mcp.workspace import NotebookWorkspace


class _StubMCP:
    def __init__(self) -> None:
        self.tools: Dict[str, Callable[..., Awaitable]] = {}

    def tool(self) -> Callable[[Callable[..., Awaitable]], Callable[..., Awaitable]]:
        def decorator(fn: Callable[..., Awaitable]) -> Callable[..., Awaitable]:
            self.tools[fn.__name__] = fn
            return fn

        return decorator


@pytest.mark.asyncio
async def test_execute_cell_updates_outputs_and_graph(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    nb.cells.append(nbformat.v4.new_code_cell(source="result = 2 + 3\nresult"))
    notebook_path = tmp_path / "sample.ipynb"
    nbformat.write(nb, notebook_path.open("w", encoding="utf-8"))

    workspace = NotebookWorkspace(
        WorkspaceConfig(root=tmp_path, allow=("*.ipynb", "**/*.ipynb"), ignore=())
    )
    kernel = KernelController(KernelRuntimeConfig())
    graph = NotebookGraph()
    mcp = _StubMCP()
    register_notebook_tools(mcp, workspace, kernel, graph)

    try:
        outputs = await mcp.tools["execute_cell"]("sample.ipynb", 0)
        assert outputs, "Kernel execution should produce outputs"
        refreshed = workspace.read("sample.ipynb")
        executed_cell = refreshed.cells[0]
        assert executed_cell["outputs"], "Notebook cell outputs should be persisted"
        cell_id = executed_cell.get("id")
        meta = graph.get_cell_metadata(notebook_path, cell_id)
        assert "result" in meta.defines
    finally:
        await kernel.stop()


@pytest.mark.asyncio
async def test_cell_crud_and_search(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    nb.cells.append(nbformat.v4.new_markdown_cell(source="# Title"))
    nbformat.write(nb, (tmp_path / "workflow.ipynb").open("w", encoding="utf-8"))

    workspace = NotebookWorkspace(
        WorkspaceConfig(root=tmp_path, allow=("*.ipynb", "**/*.ipynb"), ignore=())
    )
    kernel = KernelController(KernelRuntimeConfig())
    graph = NotebookGraph()
    mcp = _StubMCP()
    register_notebook_tools(mcp, workspace, kernel, graph)

    await mcp.tools["insert_cell"]("workflow.ipynb", 1, "x = 10", "code")
    await mcp.tools["duplicate_cell"]("workflow.ipynb", 1, times=1)
    await mcp.tools["change_cell_type"]("workflow.ipynb", 0, "markdown")
    search_results = await mcp.tools["search_cells"]("workflow.ipynb", "x")

    assert len(search_results) == 2
    outline = await mcp.tools["notebook_outline"]("workflow.ipynb")
    assert len(outline) == 3

    await kernel.stop()
