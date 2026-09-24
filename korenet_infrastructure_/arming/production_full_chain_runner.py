"""
korenet_infrastructure.arming.production_full_chain_runner

Shim — delegates to the canonical sovereign runner.
"""
from korenet_infrastructure.sovereign.real_rails_master_runner import *  # noqa: F401, F403
from korenet_infrastructure.sovereign import real_rails_master_runner as _mod

# Allow `from korenet_infrastructure.arming.production_full_chain_runner import X`
import sys as _sys
_sys.modules[__name__] = _mod
