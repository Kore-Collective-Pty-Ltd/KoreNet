"""Mirror the container layout for local tests: the Dockerfile copies
``shared/koreone_release_assurance.py`` next to ``worker.py`` in ``/app``."""

import sys
from pathlib import Path

_SHARED = str(Path(__file__).resolve().parent.parent / "shared")
if _SHARED not in sys.path:
    sys.path.append(_SHARED)
