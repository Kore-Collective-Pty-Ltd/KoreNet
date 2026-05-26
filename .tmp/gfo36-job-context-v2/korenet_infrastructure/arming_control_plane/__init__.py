"""KoreNet Arming Control Plane.

In-cluster control plane that exposes the arming/state surface required by
:class:`korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator.SentinelGbccArmingOrchestrator`.

Public API:
- ``PUT  /sentinel/arm``      Arm Sentinel with LIVE-mode tier policy.
- ``GET  /sentinel/state``    Current Sentinel state.
- ``PUT  /gbcc/arm``          Arm GBCC with AGGRESSIVE bank-policy matrix.
- ``GET  /gbcc/state``        Current GBCC state.
- ``GET  /governance/state``  Composite governance state (sentinel/gbcc/kors/global).

All requests require an ``Authorization: Bearer <ARMING_BEARER_TOKEN>`` header
plus an ``X-LICK-Signature`` HMAC-SHA256 of the canonical request body, signed
with ``LICK_HMAC_KEY``.  All state transitions are persisted to Azure
PostgreSQL with LICK-signed evidence.
"""

from .app import create_app

__all__ = ["create_app"]
