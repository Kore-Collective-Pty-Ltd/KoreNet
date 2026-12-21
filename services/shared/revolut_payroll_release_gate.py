"""Revolut Business payroll release gate (RB-REVOLUT-PAYROLL-001): evaluation only.

Reads ``config/payroll/revolut-payroll-release-gate.v1.json`` and decides
``REVOLUT_PAYROLL_GO`` / ``REVOLUT_PAYROLL_NO_GO``. The evaluation itself lives in
``payroll_release_gate``; it never contacts Revolut, never submits a payment and
never moves funds.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import payroll_release_gate as _core
from benjii_eventbus import EventBus
from payroll_release_gate import VAULT_ROLES, GateConfigError, GateResult  # noqa: F401

PROFILE = _core.REVOLUT
GO = PROFILE.go
NO_GO = PROFILE.no_go
SOURCE = PROFILE.source
DEFAULT_CONFIG_PATH = PROFILE.default_config_path
EXPECTED_TEST_IDS = PROFILE.expected_test_ids


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    return _core.load_config(path, PROFILE)


def evaluate(
    cfg: Mapping[str, Any], *, correlation_id: Optional[str] = None
) -> GateResult:
    return _core.evaluate(cfg, correlation_id=correlation_id, profile=PROFILE)


def evaluate_and_publish(
    cfg: Mapping[str, Any], bus: EventBus, *, correlation_id: Optional[str] = None
) -> GateResult:
    return _core.evaluate_and_publish(
        cfg, bus, correlation_id=correlation_id, profile=PROFILE
    )


def main(argv: Optional[List[str]] = None) -> int:
    return _core.main(argv, PROFILE)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
