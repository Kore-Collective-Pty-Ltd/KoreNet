"""
korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator

Shim — delegates to the canonical GBCC orchestrator.
"""
from korenet_infrastructure.sovereign.gbcc_fully_armed_orchestrator import *  # noqa: F401, F403
from korenet_infrastructure.sovereign import gbcc_fully_armed_orchestrator as _mod

import sys as _sys
_sys.modules[__name__] = _mod
