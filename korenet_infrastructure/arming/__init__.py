"""
korenet_infrastructure.arming — compatibility shim package.

The production sovereign orchestration lives at:
  korenet_infrastructure.sovereign.real_rails_master_runner
  korenet_infrastructure.sovereign.gbcc_fully_armed_orchestrator

This package re-exports those modules under the legacy arming.* path
so that any external tooling referencing the old module paths continues
to work without modification.
"""

import importlib

__all__ = [
    "real_rails_master_runner",
    "gbcc_fully_armed_orchestrator",
]

_COMPAT_MODULES = {
    "real_rails_master_runner": "korenet_infrastructure.sovereign.real_rails_master_runner",
    "gbcc_fully_armed_orchestrator": "korenet_infrastructure.sovereign.gbcc_fully_armed_orchestrator",
}


def __getattr__(name: str):
    if name in _COMPAT_MODULES:
        module = importlib.import_module(_COMPAT_MODULES[name])
        globals()[name] = module
        return module
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
