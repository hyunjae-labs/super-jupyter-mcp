from __future__ import annotations

import ast
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import nbformat
import networkx as nx


@dataclass(slots=True)
class CellMetadata:
    cell_index: int
    cell_id: str
    cell_type: str
    static_defines: set[str] = field(default_factory=set)
    static_uses: set[str] = field(default_factory=set)
    runtime_defines: set[str] = field(default_factory=set)
    runtime_uses: set[str] = field(default_factory=set)

    @property
    def defines(self) -> set[str]:
        return self.static_defines | self.runtime_defines

    @property
    def uses(self) -> set[str]:
        return self.static_uses | self.runtime_uses


class NotebookGraph:
    """Maintains a dependency graph between notebook cells."""

    def __init__(self) -> None:
        self._graph: nx.DiGraph = nx.DiGraph()
        self._by_notebook: dict[Path, list[CellMetadata]] = {}

    def update_from_notebook(self, path: Path, notebook: nbformat.NotebookNode) -> None:
        """Rebuild the static dependency graph for a single notebook."""
        path = path.resolve()
        cells_meta: list[CellMetadata] = []
        existing = self._by_notebook.get(path, [])
        for idx, cell in enumerate(notebook.cells):
            cell_id = cell.get("id") or f"cell-{idx}"
            static_defines, static_uses = self._extract_symbols(cell)
            meta = CellMetadata(
                cell_index=idx,
                cell_id=cell_id,
                cell_type=cell.get("cell_type", "code"),
                static_defines=static_defines,
                static_uses=static_uses,
            )
            old_meta = next((m for m in existing if m.cell_id == cell_id), None)
            if old_meta:
                meta.runtime_defines = set(old_meta.runtime_defines)
                meta.runtime_uses = set(old_meta.runtime_uses)
            cells_meta.append(meta)

        self._by_notebook[path] = cells_meta
        self._rebuild_graph(path)

    def update_runtime(
        self,
        path: Path,
        cell_id: str,
        defines: Sequence[str],
        uses: Sequence[str] | None = None,
    ) -> None:
        """Update runtime dependency information for a specific cell."""
        path = path.resolve()
        meta = self._locate_metadata(path, cell_id)
        meta.runtime_defines = set(defines)
        if uses is not None:
            meta.runtime_uses = set(uses)
        self._rebuild_graph(path)

    def downstream_cells(self, path: Path, cell_id: str) -> list[CellMetadata]:
        node = (path.resolve(), cell_id)
        if not self._graph.has_node(node):
            return []
        result: list[CellMetadata] = []
        for successor in self._graph.successors(node):
            data = self._graph.nodes[successor]
            meta = data.get("cell")
            if isinstance(meta, CellMetadata):
                result.append(meta)
        return result

    def get_cell_metadata(self, path: Path, cell_id: str) -> CellMetadata:
        return self._locate_metadata(path.resolve(), cell_id)

    def _locate_metadata(self, path: Path, cell_id: str) -> CellMetadata:
        try:
            return next(m for m in self._by_notebook[path] if m.cell_id == cell_id)
        except (KeyError, StopIteration) as exc:
            raise KeyError(f"Cell {cell_id} not tracked for notebook {path}") from exc

    def _rebuild_graph(self, path: Path) -> None:
        existing_nodes = [node for node in self._graph.nodes if node[0] == path]
        self._graph.remove_nodes_from(existing_nodes)

        for meta in self._by_notebook.get(path, []):
            node_key = (path, meta.cell_id)
            self._graph.add_node(node_key, path=path, cell=meta)

        for upstream in self._by_notebook.get(path, []):
            for downstream in self._by_notebook.get(path, []):
                if upstream is downstream:
                    continue
                if downstream.uses & upstream.defines:
                    self._graph.add_edge((path, upstream.cell_id), (path, downstream.cell_id))

    @staticmethod
    def _extract_symbols(cell: nbformat.NotebookNode) -> tuple[set[str], set[str]]:
        if cell.get("cell_type") != "code":
            return set(), set()
        source = cell.get("source", "")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return set(), set()

        defines: set[str] = set()
        uses: set[str] = set()

        def _collect_store_names(target: ast.AST) -> set[str]:
            names: set[str] = set()
            for node in ast.walk(target):
                if isinstance(node, ast.Name):
                    names.add(node.id)
            return names

        class SymbolVisitor(ast.NodeVisitor):
            def visit_FunctionDef(self, node: ast.FunctionDef) -> None:  # noqa: N802
                defines.add(node.name)
                self.generic_visit(node)

            visit_AsyncFunctionDef = visit_FunctionDef  # noqa: N802

            def visit_ClassDef(self, node: ast.ClassDef) -> None:
                defines.add(node.name)
                self.generic_visit(node)

            def visit_Assign(self, node: ast.Assign) -> None:
                for target in node.targets:
                    defines.update(_collect_store_names(target))
                self.generic_visit(node)

            def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
                defines.update(_collect_store_names(node.target))
                self.generic_visit(node)

            def visit_AugAssign(self, node: ast.AugAssign) -> None:
                defines.update(_collect_store_names(node.target))
                self.generic_visit(node)

            def visit_For(self, node: ast.For) -> None:
                defines.update(_collect_store_names(node.target))
                self.generic_visit(node)

            def visit_Name(self, node: ast.Name) -> None:
                if isinstance(node.ctx, ast.Load):
                    uses.add(node.id)
                self.generic_visit(node)

            def visit_Attribute(self, node: ast.Attribute) -> None:
                if isinstance(node.ctx, ast.Load):
                    uses.add(node.attr)
                self.generic_visit(node)

        SymbolVisitor().visit(tree)
        return defines, uses
