from __future__ import annotations

import argparse
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from mcp.server.fastmcp.server import FastMCP

from .config import SotaNotebookSettings, load_settings
from .graph import NotebookGraph
from .kernel import KernelController
from .tools import register_notebook_tools
from .workspace import NotebookWorkspace

log = logging.getLogger(__name__)


def create_server(settings: SotaNotebookSettings | None = None) -> FastMCP:
    settings = settings or load_settings()
    workspace = NotebookWorkspace(settings.workspace)
    kernel = KernelController(settings.kernel)
    graph = NotebookGraph()

    @asynccontextmanager
    async def lifespan(_: FastMCP) -> AsyncIterator[None]:
        log.info("Starting SOTA Notebook MCP server")
        try:
            yield
        finally:
            await kernel.stop()
            log.info("SOTA Notebook MCP server shut down")

    server = FastMCP(lifespan=lifespan, instructions=_default_instructions(workspace))
    register_notebook_tools(server, workspace, kernel, graph)
    return server


def _default_instructions(workspace: NotebookWorkspace) -> str:
    return (
        "You are interacting with SOTA Notebook MCP. "
        "All notebook paths are resolved relative to the workspace root "
        f"({workspace.root}). Ensure you validate downstream dependencies before editing or executing cells."
    )


async def _run_stdio(settings: SotaNotebookSettings) -> None:
    server = create_server(settings)
    await server.run_stdio_async()


async def _run_http(settings: SotaNotebookSettings, host: str, port: int) -> None:
    server = create_server(settings)
    await server.run_streamable_http_async(host=host, port=port)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the SOTA Notebook MCP server")
    parser.add_argument("--mode", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)

    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO))
    settings = load_settings()

    if args.mode == "stdio":
        asyncio.run(_run_stdio(settings))
    else:
        asyncio.run(_run_http(settings, args.host, args.port))


if __name__ == "__main__":
    main()
