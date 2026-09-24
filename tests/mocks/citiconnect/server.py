"""Uvicorn launcher for the mock CitiConnect FastAPI app.

NOT FOR PRODUCTION. See README.md.

Starts the app on 127.0.0.1 on a random free port with full mTLS
enforcement (``ssl_cert_reqs=CERT_REQUIRED``, ``ssl_ca_certs=<our_ca>``).
The server runs in a daemon thread; the launcher exposes a stop hook so
the test fixture can cleanly tear it down.
"""

from __future__ import annotations

import socket
import ssl
import threading
import time
from dataclasses import dataclass
from typing import Optional

import uvicorn

from .app import create_app
from .certs import MockCertBundle


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@dataclass
class MockServerHandle:
    """Handle to a running mock CitiConnect server."""

    host: str
    port: int
    bundle: MockCertBundle
    _server: uvicorn.Server
    _thread: threading.Thread

    @property
    def base_url(self) -> str:
        return f"https://{self.host}:{self.port}"

    def stop(self, timeout: float = 5.0) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=timeout)


def start_mock_server(
    bundle: MockCertBundle,
    host: str = "127.0.0.1",
    port: Optional[int] = None,
    startup_timeout: float = 10.0,
) -> MockServerHandle:
    """Boot the mock CitiConnect over mTLS in a background thread."""

    if port is None:
        port = _free_port()

    app = create_app()
    config = uvicorn.Config(
        app=app,
        host=host,
        port=port,
        log_level="warning",
        ssl_keyfile=str(bundle.server_key),
        ssl_certfile=str(bundle.server_cert),
        ssl_ca_certs=str(bundle.ca_cert),
        ssl_cert_reqs=ssl.CERT_REQUIRED,
    )
    server = uvicorn.Server(config)

    def _run() -> None:
        server.run()

    thread = threading.Thread(target=_run, name="mock-citiconnect", daemon=True)
    thread.start()

    deadline = time.monotonic() + startup_timeout
    while time.monotonic() < deadline:
        if server.started:
            break
        time.sleep(0.05)
    else:
        server.should_exit = True
        thread.join(timeout=2.0)
        raise RuntimeError(
            "mock-citiconnect failed to start within "
            f"{startup_timeout:.1f}s on {host}:{port}"
        )

    return MockServerHandle(
        host=host,
        port=port,
        bundle=bundle,
        _server=server,
        _thread=thread,
    )
