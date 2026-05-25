"""Embedded-runtime helpers — start the FastAPI app on a free port,
publish ``.stepproof/runtime.url``, and clean up on exit.

Lifted out of ``stepproof_mcp.server`` when the MCP package was retired in
favor of the CLI as the single client surface. The cc-adapter PreToolUse
hook discovers the daemon via the published ``runtime.url`` regardless of
which entrypoint started it.
"""

from __future__ import annotations

import asyncio
import atexit
import signal
import socket
from contextlib import closing
from typing import Any

from stepproof_state import clear_runtime_url, write_runtime_url


def pick_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


_embedded_task: asyncio.Task | None = None
_embedded_url: str | None = None
_cleanup_installed = False


def install_cleanup() -> None:
    """Register atexit + SIGTERM/SIGINT handlers once per process so
    ``runtime.url`` does not survive the owning process."""
    global _cleanup_installed
    if _cleanup_installed:
        return
    _cleanup_installed = True

    def _on_exit() -> None:
        try:
            clear_runtime_url()
        except Exception:
            pass

    atexit.register(_on_exit)

    def _on_signal(signum: int, _frame: Any) -> None:
        try:
            clear_runtime_url()
        finally:
            raise SystemExit(128 + signum)

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass


async def start_embedded_runtime() -> str:
    """Start the runtime in-process on a free port; return its base URL.

    Publishes ``.stepproof/runtime.url`` once uvicorn has bound its port,
    and installs cleanup so the file is removed on process exit.
    """
    global _embedded_task, _embedded_url
    if _embedded_url is not None:
        return _embedded_url

    import uvicorn

    from stepproof_runtime.api import app

    port = pick_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)

    _embedded_task = asyncio.create_task(server.serve())
    for _ in range(100):
        await asyncio.sleep(0.05)
        if server.started:
            break
    _embedded_url = f"http://127.0.0.1:{port}"

    install_cleanup()
    try:
        write_runtime_url(_embedded_url)
    except Exception:
        pass

    return _embedded_url


def publish_running_url(url: str) -> None:
    """Publish a URL for an already-running runtime (e.g. uvicorn started by
    ``stepproof runtime``) and install cleanup so the file is removed on
    exit."""
    install_cleanup()
    try:
        write_runtime_url(url.rstrip("/"))
    except Exception:
        pass
