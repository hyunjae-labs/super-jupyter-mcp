from pathlib import Path

import nbformat

from super_jupyter_mcp.graph import NotebookGraph


def test_graph_static_and_runtime_dependencies(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    nb.cells = [
        nbformat.v4.new_code_cell(source="x = 1"),
        nbformat.v4.new_code_cell(source="y = x + 2"),
    ]
    path = tmp_path / "example.ipynb"
    nbformat.write(nb, path.open("w", encoding="utf-8"))

    graph = NotebookGraph()
    graph.update_from_notebook(path, nb)

    downstream = graph.downstream_cells(path, nb.cells[0]["id"])
    assert len(downstream) == 1
    assert downstream[0].cell_index == 1

    graph.update_runtime(path, nb.cells[0]["id"], ["x"], [])
    downstream_after = graph.downstream_cells(path, nb.cells[0]["id"])
    assert len(downstream_after) == 1
