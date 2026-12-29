"""Compatibility entry point for the shared K-ALEF evaluation contract."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services/kalef"))

from essl_evaluation import *  # noqa: E402,F403
from essl_evaluation import (  # noqa: E402,F401
    _decimal,
    _fields,
    _format,
    _hash,
    _identifier,
    _unique_keys,
    main,
)

if __name__ == "__main__":
    main()
