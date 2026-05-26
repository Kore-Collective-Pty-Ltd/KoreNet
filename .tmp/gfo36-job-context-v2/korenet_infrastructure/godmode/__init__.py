"""Godmode Autonomous Master Supervisor (PR-12).

Public surface re-exports the supervisor, authority assertion helpers, and
typed errors so downstream launchers only need to import from
``korenet_infrastructure.godmode``.
"""

from .godmode_supervisor import (
    GodmodeAuthority,
    GodmodeConfigError,
    GodmodeSupervisor,
    GodmodeSupervisorError,
    PerpetualDaemonSpec,
    SupervisorReport,
    assert_sovereign_authority,
    resolve_lick_hmac_key,
)

__all__ = [
    "GodmodeAuthority",
    "GodmodeConfigError",
    "GodmodeSupervisor",
    "GodmodeSupervisorError",
    "PerpetualDaemonSpec",
    "SupervisorReport",
    "assert_sovereign_authority",
    "resolve_lick_hmac_key",
]
