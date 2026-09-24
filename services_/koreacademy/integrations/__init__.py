"""KoreAcademy sovereign-stack integration adapters.

Each module in this package is a thin, fail-open adapter that bridges the
KoreAcademy portal to one sovereign-stack surface (KorePassport, OneKore,
KoreHQ, QU.E.S.T., symbolic credential anchoring, AI/ML model registry).

Design contract for every adapter:
  * No hard dependency on the remote surface being reachable. Construct
    cheaply, degrade gracefully, never raise on import.
  * Every outbound call carries a correlationId.
  * Never store, log, or transmit secrets or PII.
  * Configuration is read from environment variables only.

The orchestrator wires these adapters into ``app.py``; individual adapters
must not import or mutate ``app.py``, ``courses.py``, or ``curriculum.py``.
"""

from __future__ import annotations

__all__: list[str] = []
