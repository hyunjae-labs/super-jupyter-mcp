from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import SettingsConfigDict


class KernelRuntimeConfig(BaseModel):
    """Configuration values controlling how the Jupyter kernel is accessed."""

    runtime_url: str = Field(
        default="http://127.0.0.1:8888",
        description="Base URL of the Jupyter server used for runtime execution",
    )
    runtime_token: str = Field(
        default="",
        description="Authentication token for the runtime server (empty if not required)",
    )
    kernel_id: str | None = Field(
        default=None,
        description=(
            "Optional pre-existing kernel id to attach to. "
                    "If omitted a fresh kernel is started"
        ),
    )
    startup_timeout: float = Field(default=30.0, ge=1.0)
    execution_timeout: float = Field(default=300.0, ge=1.0)


class WorkspaceConfig(BaseModel):
    """Defines what parts of the filesystem the server is allowed to operate on."""

    root: Path = Field(default_factory=lambda: Path.cwd())
    allow: tuple[str, ...] = Field(default_factory=lambda: ("*.ipynb", "**/*.ipynb"))
    ignore: tuple[str, ...] = Field(default_factory=lambda: ("**/.ipynb_checkpoints/**",))

    @field_validator("root", mode="before")
    @classmethod
    def _expand_root(cls, value: Path | str) -> Path:
        path = Path(value).expanduser().resolve()
        if not path.exists():
            raise ValueError(f"Workspace root {path} does not exist")
        return path

    def is_allowed(self, candidate: Path) -> bool:
        from fnmatch import fnmatch

        candidate = candidate.resolve()
        if not str(candidate).startswith(str(self.root)):
            return False

        rel = candidate.relative_to(self.root)
        rel_str = rel.as_posix()
        if any(fnmatch(rel_str, pattern) for pattern in self.ignore):
            return False
        if any(fnmatch(rel_str, pattern) for pattern in self.allow):
            return True
        return False


class StreamingConfig(BaseModel):
    enable_streaming_http: bool = True
    enable_sse: bool = True
    enable_stdio: bool = True


class GraphConfig(BaseModel):
    enable_runtime_tracing: bool = True
    max_notebooks_cached: int = 12


class SotaNotebookSettings(BaseModel):
    workspace: WorkspaceConfig = Field(default_factory=WorkspaceConfig)
    kernel: KernelRuntimeConfig = Field(default_factory=KernelRuntimeConfig)
    streaming: StreamingConfig = Field(default_factory=StreamingConfig)
    graph: GraphConfig = Field(default_factory=GraphConfig)

    model_config = SettingsConfigDict(frozen=True)


def _to_tuple(value: str | Iterable[str]) -> tuple[str, ...]:
    if isinstance(value, str):
        return tuple(s.strip() for s in value.split(",") if s.strip())
    return tuple(value)


def load_settings() -> SotaNotebookSettings:
    """Load configuration from environment variables with safe defaults."""

    workspace_root = Path(os.getenv("SOTA_MCP_WORKSPACE", Path.cwd()))
    allow = _to_tuple(os.getenv("SOTA_MCP_ALLOW", "*.ipynb,**/*.ipynb"))
    ignore = _to_tuple(
        os.getenv(
            "SOTA_MCP_IGNORE",
            "**/.ipynb_checkpoints/**,**/__pycache__/**,**/.git/**,**/.ruff_cache/**",
        )
    )

    settings = SotaNotebookSettings(
        workspace=WorkspaceConfig(root=workspace_root, allow=allow, ignore=ignore),
        kernel=KernelRuntimeConfig(
            runtime_url=os.getenv("SOTA_MCP_RUNTIME_URL", "http://127.0.0.1:8888"),
            runtime_token=os.getenv("SOTA_MCP_RUNTIME_TOKEN", ""),
            kernel_id=os.getenv("SOTA_MCP_RUNTIME_KERNEL_ID"),
            startup_timeout=float(os.getenv("SOTA_MCP_KERNEL_STARTUP_TIMEOUT", "30")),
            execution_timeout=float(os.getenv("SOTA_MCP_EXECUTION_TIMEOUT", "300")),
        ),
        streaming=StreamingConfig(
            enable_streaming_http=os.getenv("SOTA_MCP_ENABLE_STREAMING_HTTP", "1") == "1",
            enable_sse=os.getenv("SOTA_MCP_ENABLE_SSE", "1") == "1",
            enable_stdio=os.getenv("SOTA_MCP_ENABLE_STDIO", "1") == "1",
        ),
        graph=GraphConfig(
            enable_runtime_tracing=os.getenv("SOTA_MCP_ENABLE_TRACE", "1") == "1",
            max_notebooks_cached=int(os.getenv("SOTA_MCP_GRAPH_CACHE", "12")),
        ),
    )
    return settings
