"""SOTA Notebook MCP package."""

__all__ = [
    "create_server",
    "__version__",
]

__version__ = "0.1.0"

from .server import create_server  # noqa: E402
