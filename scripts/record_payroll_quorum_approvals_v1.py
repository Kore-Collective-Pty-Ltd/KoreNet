#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Record sealed CEO/CFO quorum approvals for emergency payroll."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.payroll_quorum_approval import (  # noqa: E402
    load_dotenv,
    record_payroll_quorum_approvals,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="record-payroll-quorum-approvals-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--linked-epr-runbook", default="")
    args = parser.parse_args()

    load_dotenv()
    if not os.environ.get("LICK_HMAC_KEY"):
        try:
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure
            import base64

            os.environ["LICK_HMAC_KEY"] = base64.b64encode(fetch_lick_hmac_key_from_azure()).decode("ascii")
        except Exception as exc:
            print(json.dumps({"error": "lick_key_unavailable", "detail": str(exc)}), file=sys.stderr)
            return 1

    report = record_payroll_quorum_approvals(
        correlation_id=args.correlation_id,
        linked_epr_runbook=args.linked_epr_runbook,
    )
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
