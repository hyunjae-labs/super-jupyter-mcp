from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

os.environ.setdefault("JUPYTER_PLATFORM_DIRS", "1")

if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from jupyter_client import AsyncKernelClient, AsyncKernelManager

from .config import KernelRuntimeConfig

log = logging.getLogger(__name__)

_PRE_CAPTURE_CODE = "__sota_prev__ = set(globals().keys())"
_POST_CAPTURE_CODE = "\n".join(
    [
        "import json",
        "__sota_new__ = set(globals().keys()) - __sota_prev__",
        "print(\"__SOTA_STATE__\" + json.dumps({\"defined\": sorted(__sota_new__)}))",
    ]
)


class KernelController:
    """Handles lifecycle and execution coordination for a single notebook kernel."""

    _STATE_PREFIX = "__SOTA_STATE__"

    def __init__(self, config: KernelRuntimeConfig) -> None:
        self._config = config
        self._manager = AsyncKernelManager(kernel_name="python3")
        self._client: AsyncKernelClient | None = None

    async def start(self) -> None:
        if self._client is not None:
            return
        log.info("Starting Jupyter kernel via AsyncKernelManager")
        await self._manager.start_kernel()
        self._client = self._manager.client()
        self._client.start_channels()
        log.info("Kernel started: %s", self._manager.kernel_id)

    async def stop(self) -> None:
        if self._client is None:
            return
        log.info("Stopping kernel %s", self._manager.kernel_id)
        self._client.stop_channels()
        await self._manager.shutdown_kernel(now=True)
        self._client = None

    async def restart(self) -> None:
        if self._client is None:
            await self.start()
            return
        log.info("Restarting kernel %s", self._manager.kernel_id)
        self._client.stop_channels()
        await self._manager.restart_kernel(now=True)
        self._client = self._manager.client()
        self._client.start_channels()
        log.info("Kernel restarted: %s", self._manager.kernel_id)

    async def execute(self, code: str, timeout: float | None = None) -> tuple[list[dict], dict[str, Sequence[str]]]:
        if self._client is None:
            raise RuntimeError("Kernel not started")
        timeout = timeout or self._config.execution_timeout

        await self._exec_and_collect(_PRE_CAPTURE_CODE, timeout, capture_outputs=False, store_history=False)
        outputs, telemetry = await self._exec_and_collect(code, timeout)
        _, telemetry_post = await self._exec_and_collect(
            _POST_CAPTURE_CODE,
            timeout,
            capture_outputs=False,
            store_history=False,
        )
        if telemetry_post:
            telemetry.update(telemetry_post)
        return outputs, telemetry

    async def interrupt(self) -> None:
        if self._client is not None:
            log.warning("Interrupting kernel %s", self._manager.kernel_id)
            await self._manager.interrupt_kernel()

    @asynccontextmanager
    async def ensure_started(self) -> AsyncIterator[None]:
        await self.start()
        try:
            yield
        finally:
            pass

    async def _exec_and_collect(
        self,
        code: str,
        timeout: float,
        *,
        capture_outputs: bool = True,
        store_history: bool = True,
    ) -> tuple[list[dict], dict[str, Sequence[str]]]:
        assert self._client is not None
        self._client.execute(
            code,
            allow_stdin=False,
            store_history=store_history,
            stop_on_error=True,
        )
        outputs: list[dict] = []
        telemetry: dict[str, Sequence[str]] = {}
        try:
            while True:
                msg = await asyncio.wait_for(self._client.get_iopub_msg(), timeout=timeout)
                msg_type = msg.get("header", {}).get("msg_type")
                content = msg.get("content", {})
                log.debug("Kernel message %s: %s", msg_type, content)

                if msg_type == "status" and content.get("execution_state") == "idle":
                    break

                if msg_type == "stream" and isinstance(text := content.get("text"), str):
                    if text.startswith(self._STATE_PREFIX):
                        telemetry = self._parse_state_payload(text)
                        continue

                if capture_outputs and msg_type in {"stream", "execute_result", "display_data", "error"}:
                    outputs.append({"type": msg_type, "content": content})
        except TimeoutError as exc:  # noqa: UP041
            await self.interrupt()
            raise TimeoutError("Kernel execution timed out") from exc

        return outputs, telemetry

    def _parse_state_payload(self, text: str) -> dict[str, Sequence[str]]:
        payload = text[len(self._STATE_PREFIX) :].strip()
        try:
            data = json.loads(payload)
            if not isinstance(data, dict):
                raise ValueError("Telemetry payload must be a JSON object")
            return {key: tuple(map(str, value)) for key, value in data.items()}
        except json.JSONDecodeError as exc:
            log.error("Failed to parse telemetry payload: %s", exc)
            return {}
