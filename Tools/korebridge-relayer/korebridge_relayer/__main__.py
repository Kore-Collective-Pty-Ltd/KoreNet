"""Entrypoint: python -m korebridge_relayer"""
from __future__ import annotations

import logging
import sys

from .config import ConfigError, RelayerConfig
from .relayer import KoreBridgeRelayer


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
    )
    try:
        cfg = RelayerConfig.from_env()
    except ConfigError as exc:
        logging.getLogger("korebridge").error("configuration error (fail-closed): %s", exc)
        return 2

    KoreBridgeRelayer(cfg).run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
