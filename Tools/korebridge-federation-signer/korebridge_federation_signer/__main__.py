"""Entrypoint: uvicorn host for the federation signer service."""
from __future__ import annotations

import logging

import uvicorn

from .config import ConfigError, SignerConfig
from .app import create_app


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    log = logging.getLogger("korebridge.federation.signer")
    try:
        cfg = SignerConfig.from_env()
        app = create_app(cfg)
    except ConfigError as exc:
        log.error("federation signer refusing to start (fail-closed): %s", exc)
        return 2

    log.info(
        "federation signer starting mode=%s threshold=%s auth=%s",
        cfg.mode, cfg.threshold, "on" if cfg.require_auth else "off",
    )
    uvicorn.run(app, host=cfg.host, port=cfg.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
