from __future__ import annotations

from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

import nbformat
from nbformat.v4 import new_output
from mcp.server.fastmcp.server import FastMCP

from ..graph import NotebookGraph
from ..kernel import KernelController
from ..workspace import NotebookWorkspace


def register_notebook_tools(
    mcp: FastMCP,
    workspace: NotebookWorkspace,
    kernel: KernelController,
    graph: NotebookGraph,
) -> None:
    """Attach notebook-manipulation tools to the MCP server instance."""

    def _resolve(path: str) -> Path:
        return workspace.resolve(path)

    def _load_notebook(path: str) -> tuple[Path, nbformat.NotebookNode]:
        resolved = _resolve(path)
        nb = workspace.read(path)
        graph.update_from_notebook(resolved, nb)
        return resolved, nb

    def _write_notebook(path: str, notebook: nbformat.NotebookNode) -> None:
        workspace.write(path, notebook)
        graph.update_from_notebook(_resolve(path), notebook)

    def _new_cell_id(cell_type: str) -> str:
        if cell_type == "markdown":
            return nbformat.v4.new_markdown_cell()["id"]
        if cell_type == "raw":
            return nbformat.v4.new_raw_cell()["id"]
        return nbformat.v4.new_code_cell()["id"]

    def _ensure_cell_index(nb: nbformat.NotebookNode, index: int) -> int:
        return max(0, min(index, len(nb.cells)))

    @mcp.tool()
    async def list_notebooks() -> list[str]:
        return [
            str(path.relative_to(workspace.root).as_posix())
            for path in workspace.iter_notebooks()
        ]

    @mcp.tool()
    async def create_notebook(path: str) -> str:
        resolved = _resolve(path)
        if resolved.exists():
            raise FileExistsError(f"Notebook already exists: {resolved}")
        workspace.ensure_exists(path)
        _load_notebook(path)
        return "Notebook created"

    @mcp.tool()
    async def read_notebook(path: str) -> str:
        _, nb = _load_notebook(path)
        return workspace.to_json(nb)

    @mcp.tool()
    async def summarize_notebook(path: str, max_cells: int = 20) -> dict[str, Any]:
        resolved, nb = _load_notebook(path)
        cell_types = Counter(cell.get("cell_type", "unknown") for cell in nb.cells)
        head = [
            {
                "cell_index": idx,
                "cell_type": cell.get("cell_type", "code"),
                "first_line": (cell.get("source", "").splitlines() or [""])[0][:120],
            }
            for idx, cell in enumerate(nb.cells[:max_cells])
        ]
        return {
            "path": str(resolved),
            "total_cells": len(nb.cells),
            "cell_types": dict(cell_types),
            "head": head,
        }

    @mcp.tool()
    async def read_cell(path: str, cell_index: int) -> str:
        _, nb = _load_notebook(path)
        try:
            cell = nb.cells[cell_index]
        except IndexError as exc:
            raise ValueError(f"Cell index {cell_index} is out of range") from exc
        return nbformat.writes(nbformat.from_dict(deepcopy(cell)))

    @mcp.tool()
    async def insert_cell(path: str, cell_index: int, source: str, cell_type: str = "code") -> str:
        _, nb = _load_notebook(path)
        factory = nbformat.v4.new_markdown_cell if cell_type == "markdown" else (
            nbformat.v4.new_raw_cell if cell_type == "raw" else nbformat.v4.new_code_cell
        )
        cell = factory(source=source)
        nb.cells.insert(_ensure_cell_index(nb, cell_index), cell)
        _write_notebook(path, nb)
        return "Cell inserted"

    @mcp.tool()
    async def write_cell(path: str, cell_index: int, source: str) -> str:
        _, nb = _load_notebook(path)
        if cell_index >= len(nb.cells):
            nb.cells.append(nbformat.v4.new_code_cell(source=source))
        else:
            nb.cells[cell_index]["source"] = source
        _write_notebook(path, nb)
        return "Cell written"

    @mcp.tool()
    async def delete_cell(path: str, cell_index: int) -> str:
        _, nb = _load_notebook(path)
        try:
            nb.cells.pop(cell_index)
        except IndexError as exc:
            raise ValueError(f"Cell index {cell_index} is out of range") from exc
        _write_notebook(path, nb)
        return "Cell deleted"

    @mcp.tool()
    async def move_cell(path: str, from_index: int, to_index: int) -> str:
        _, nb = _load_notebook(path)
        try:
            cell = nb.cells.pop(from_index)
        except IndexError as exc:
            raise ValueError(f"Cell index {from_index} is out of range") from exc
        nb.cells.insert(_ensure_cell_index(nb, to_index), cell)
        _write_notebook(path, nb)
        return "Cell moved"

    @mcp.tool()
    async def duplicate_cell(path: str, cell_index: int, times: int = 1) -> str:
        if times < 1:
            raise ValueError("times must be >= 1")
        _, nb = _load_notebook(path)
        try:
            template = deepcopy(nb.cells[cell_index])
        except IndexError as exc:
            raise ValueError(f"Cell index {cell_index} is out of range") from exc
        insertion_index = cell_index + 1
        cell_type = template.get("cell_type", "code")
        for _ in range(times):
            clone = deepcopy(template)
            clone["id"] = _new_cell_id(cell_type)
            nb.cells.insert(insertion_index, clone)
            insertion_index += 1
        _write_notebook(path, nb)
        return "Cell duplicated"

    @mcp.tool()
    async def change_cell_type(path: str, cell_index: int, cell_type: str) -> str:
        if cell_type not in {"code", "markdown", "raw"}:
            raise ValueError("cell_type must be one of code/markdown/raw")
        _, nb = _load_notebook(path)
        try:
            cell = nb.cells[cell_index]
        except IndexError as exc:
            raise ValueError(f"Cell index {cell_index} is out of range") from exc
        source = cell.get("source", "")
        new_cell = (
            nbformat.v4.new_markdown_cell(source=source)
            if cell_type == "markdown"
            else nbformat.v4.new_raw_cell(source=source)
            if cell_type == "raw"
            else nbformat.v4.new_code_cell(source=source)
        )
        new_cell["id"] = cell.get("id") or _new_cell_id(cell_type)
        nb.cells[cell_index] = new_cell
        _write_notebook(path, nb)
        return "Cell type updated"

    @mcp.tool()
    async def clear_cell_output(path: str, cell_index: int) -> str:
        _, nb = _load_notebook(path)
        try:
            cell = nb.cells[cell_index]
        except IndexError as exc:
            raise ValueError(f"Cell index {cell_index} is out of range") from exc
        if cell.get("cell_type") == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
        _write_notebook(path, nb)
        return "Cell output cleared"

    @mcp.tool()
    async def clear_notebook_outputs(path: str) -> str:
        _, nb = _load_notebook(path)
        for cell in nb.cells:
            if cell.get("cell_type") == "code":
                cell["outputs"] = []
                cell["execution_count"] = None
        _write_notebook(path, nb)
        return "Notebook outputs cleared"

    @mcp.tool()
    async def search_cells(path: str, query: str) -> list[dict[str, Any]]:
        _, nb = _load_notebook(path)
        query_lower = query.lower()
        results: list[dict[str, Any]] = []
        for idx, cell in enumerate(nb.cells):
            source = cell.get("source", "")
            if query_lower in source.lower():
                preview = source.splitlines()[0][:160] if source else ""
                results.append(
                    {
                        "cell_index": idx,
                        "cell_id": cell.get("id"),
                        "preview": preview,
                    }
                )
        return results

    @mcp.tool()
    async def notebook_outline(path: str) -> list[dict[str, Any]]:
        _, nb = _load_notebook(path)
        return [
            {
                "cell_index": idx,
                "cell_id": cell.get("id"),
                "cell_type": cell.get("cell_type", "code"),
                "line_count": len(cell.get("source", "").splitlines()),
            }
            for idx, cell in enumerate(nb.cells)
        ]

    @mcp.tool()
    async def execute_cell(path: str, cell_index: int) -> list[dict[str, Any]]:
        resolved, nb = _load_notebook(path)
        try:
            cell = nb.cells[cell_index]
        except IndexError as exc:
            raise ValueError(f"Cell index {cell_index} is out of range") from exc
        if cell.get("cell_type") != "code":
            raise ValueError("Only code cells can be executed")

        cell_id = cell.get("id") or f"cell-{cell_index}"

        async with kernel.ensure_started():
            outputs, telemetry = await kernel.execute(cell.get("source", ""))

        cell_outputs = []
        execution_count = None
        for item in outputs:
            msg_type = item.get("type")
            content = item.get("content", {})
            if msg_type == "stream":
                cell_outputs.append(
                    new_output(
                        output_type="stream",
                        name=content.get("name", "stdout"),
                        text=content.get("text", ""),
                    )
                )
            elif msg_type == "execute_result":
                execution_count = content.get("execution_count", execution_count)
                cell_outputs.append(
                    new_output(
                        output_type="execute_result",
                        execution_count=content.get("execution_count"),
                        data=content.get("data", {}),
                        metadata=content.get("metadata", {}),
                    )
                )
            elif msg_type == "display_data":
                cell_outputs.append(
                    new_output(
                        output_type="display_data",
                        data=content.get("data", {}),
                        metadata=content.get("metadata", {}),
                    )
                )
            elif msg_type == "error":
                cell_outputs.append(
                    new_output(
                        output_type="error",
                        ename=content.get("ename", ""),
                        evalue=content.get("evalue", ""),
                        traceback=content.get("traceback", []),
                    )
                )

        cell["outputs"] = cell_outputs
        cell["execution_count"] = execution_count
        _write_notebook(path, nb)

        runtime_defines = telemetry.get("defined", ())
        runtime_uses = telemetry.get("uses", ())
        graph.update_runtime(resolved, cell_id, runtime_defines, runtime_uses)
        graph.update_from_notebook(resolved, nb)
        return outputs

    @mcp.tool()
    async def downstream_cells(path: str, cell_id: str) -> list[dict[str, Any]]:
        resolved, nb = _load_notebook(path)
        downstream = graph.downstream_cells(resolved, cell_id)
        return [
            {
                "cell_id": meta.cell_id,
                "cell_index": meta.cell_index,
                "defines": sorted(meta.defines),
                "uses": sorted(meta.uses),
            }
            for meta in downstream
        ]

    @mcp.tool()
    async def get_cell_graph_info(path: str, cell_id: str) -> dict[str, Any]:
        resolved, nb = _load_notebook(path)
        meta = graph.get_cell_metadata(resolved, cell_id)
        return {
            "cell_id": meta.cell_id,
            "cell_index": meta.cell_index,
            "defines": sorted(meta.defines),
            "uses": sorted(meta.uses),
        }

    @mcp.tool()
    async def restart_kernel() -> str:
        await kernel.restart()
        return "Kernel restarted"
