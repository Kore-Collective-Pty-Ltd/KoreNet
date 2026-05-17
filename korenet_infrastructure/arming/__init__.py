"""
korenet_infrastructure.arming — compatibility shim package.

The production sovereign orchestration lives at:
  korenet_infrastructure.sovereign.real_rails_master_runner
  korenet_infrastructure.sovereign.gbcc_fully_armed_orchestrator

This package re-exports those modules under the legacy arming.* path
so that any external tooling referencing the old module paths continues
to work without modification.
"""
from korenet_infrastructure.sovereign import real_rails_master_runner  # noqa: F401
from korenet_infrastructure.sovereign import gbcc_fully_armed_orchestrator  # noqa: F401

__all__ = [
    "real_rails_master_runner",
    "gbcc_fully_armed_orchestrator",
]
