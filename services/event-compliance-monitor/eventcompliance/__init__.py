"""Event Compliance Monitor (KoreNet enhancement #88).

Continuously verifies that required compliance events actually occurred for each
regulated workflow instance (keyed by correlationId) and fans out PASS / control-gap
signals to the compliance error bus. Read-only over event streams; shadow-mode; no
financial or state execution.
"""

from .engine import ComplianceEngine, ReconcileResult
from .models import (
    ControlCheck,
    ExpectationRule,
    ObservedEvent,
    Verdict,
)
from .rules import default_rules

__all__ = [
    "ControlCheck",
    "ObservedEvent",
    "ExpectationRule",
    "Verdict",
    "ComplianceEngine",
    "ReconcileResult",
    "default_rules",
]

VERSION = "1.0.0"
