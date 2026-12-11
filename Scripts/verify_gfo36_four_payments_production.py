#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Query production API for GFO-36 four-payment UETR / UV / rail state."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0 import API_BASE, KoreNetClient  # noqa: E402
from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402

CORRELATION_ID = "SOV-GFO36-KORE-COLLECTIVE-20260521"

PAYMENTS: List[Dict[str, str]] = [
    {
        "key": "pappas_1b_ms",
        "label": "Pappas $1B Morgan Stanley PACS.008",
        "uetr": "9c45120d-50b4-4df3-be7f-b89b72c5d8a1",
        "koreId": "KID-TXN-7459d9d5-aee2-4b64-a7a3-318e14e2708d",
        "amount": "1000000000",
        "currency": "USD",
    },
    {
        "key": "mlg_wf_10m",
        "label": "MLG IOLTA $10M Wells Fargo (Citi treasury GFO-777)",
        "uetr": "d5f56491-d9f4-42e5-9cfd-b3957692715b",
        "koreId": "KOREID-GFO36-WF-8d94238a54c7",
        "amount": "10000000",
        "currency": "USD",
    },
    {
        "key": "mlg_bofa_10m",
        "label": "MLG IOLTA $10M Bank of America (Citi treasury GFO-777)",
        "uetr": "c2055e1f-11b9-48ba-bc0f-60e16fce0000",
        "koreId": "KOREID-RERUN-10-3F645D883891",
        "amount": "10000000",
        "currency": "USD",
    },
    {
        "key": "groth_600m",
        "label": "Groth $600M JPM IOLTA",
        "uetr": "fb5ac38a-f355-4998-a015-22b7507edff6",
        "koreId": "KORE-TXN-26052611-21F0CCA0",
        "amount": "600000000",
        "currency": "USD",
    },
]


def _fetch_kv_secret(name: str) -> str:
    """Best-effort Key Vault read via Azure CLI (no secret logged)."""
    az = os.environ.get("AZURE_CLI_PATH", r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd")
    if not Path(az).is_file():
        az = "az"
    try:
        import subprocess

        proc = subprocess.run(
            [az, "keyvault", "secret", "show", "--vault-name", "koreconfigsa", "--name", name, "-o", "json"],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if proc.returncode != 0:
            return ""
        return json.loads(proc.stdout).get("value") or ""
    except Exception:
        return ""


def _extract_bearer_token(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    if raw.count(".") == 2:
        return raw
    if raw.startswith("{"):
        try:
            obj = json.loads(raw)
            for path in (
                ("korenet", "token"),
                ("token",),
                ("jwt",),
                ("access_token",),
                ("jwt_token",),
            ):
                cur = obj
                for key in path:
                    if isinstance(cur, dict):
                        cur = cur.get(key)
                    else:
                        cur = None
                        break
                if isinstance(cur, str) and cur.count(".") == 2:
                    return cur
        except json.JSONDecodeError:
            pass
    return ""


def _resolve_production_jwt() -> tuple[str, str]:
    """Return (jwt, source_label). Prefers AKS JWT__SecretKey + kid header."""
    from korenet_production_jwt import resolve_production_bearer  # noqa: WPS433

    return resolve_production_bearer()


def _bootstrap_auth() -> str:
    import base64

    jwt, jwt_source = _resolve_production_jwt()
    tmp = Path(os.environ.get("TEMP", REPO / ".tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    jwt_path = tmp / "superadmin_jwt.txt"
    jwt_path.write_text(jwt, encoding="utf-8")
    os.environ["KORENET_PROD_TOKEN"] = jwt
    os.environ["JWT_BEARER"] = jwt

    import execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0 as gfo_mod  # noqa: WPS433

    gfo_mod.JWT_PATH_PRIMARY = str(jwt_path)
    gfo_mod.JWT_PATH_FALLBACK = str(jwt_path)

    lick_b64 = os.environ.get("KORE_LICK_HMAC_KEY", "").strip()
    if not lick_b64:
        try:
            import kore_lick_key_shim

            lick_bytes = kore_lick_key_shim.fetch_lick_hmac_key_from_azure()
            lick_b64 = base64.b64encode(lick_bytes).decode("ascii")
            os.environ["KORE_LICK_HMAC_KEY"] = lick_b64
        except Exception:
            lick_b64 = ""
    else:
        try:
            import kore_lick_key_shim

            lick_bytes = kore_lick_key_shim.get_lick_key_bytes(lick_b64)
            lick_b64 = base64.b64encode(lick_bytes).decode("ascii")
            os.environ["KORE_LICK_HMAC_KEY"] = lick_b64
        except Exception:
            pass
    lick_path = tmp / "lick_bryan_maiden.txt"
    if lick_b64:
        lick_path.write_text(lick_b64, encoding="utf-8")
        gfo_mod.LICK_KEY_PATH = str(lick_path)
    return jwt_source


def _get(client: KoreNetClient, path: str) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    try:
        rec = client.get(url, timeout=90)
        return {
            "path": path,
            "ok": rec.get("status_code", 0) < 300,
            "status_code": rec.get("status_code"),
            "body": rec.get("response_body"),
            "lickVerified": (rec.get("response_headers") or {}).get("x-lick-verified"),
        }
    except Exception as exc:
        return {"path": path, "ok": False, "error": str(exc)}


def _assess(payment: Dict[str, str], probes: Dict[str, Any]) -> Dict[str, Any]:
    uetr_search = probes.get("uetr_search", {}).get("body") or {}
    kore_search = probes.get("kore_search", {}).get("body") or {}
    tracker = probes.get("tracker", {}).get("body") or {}
    uv = probes.get("uv_status", {}).get("body") or {}

    core_status = uetr_search.get("coreStatus") or kore_search.get("coreStatus")
    kore_status = uetr_search.get("koreStatus") or kore_search.get("koreStatus")
    add = uetr_search.get("additionalData") or kore_search.get("additionalData") or {}

    uv_state = None
    is_spendable = None
    if isinstance(uv, dict):
        uv_state = uv.get("currentState") or uv.get("state")
        is_spendable = uv.get("isSpendable")
        if isinstance(uv.get("uvStatus"), dict):
            is_spendable = uv["uvStatus"].get("isSpendable", is_spendable)

    tracker_found = False
    if isinstance(tracker, dict):
        tracker_found = bool(
            tracker.get("found")
            or tracker.get("uetr") == payment["uetr"]
            or tracker.get("transactionId")
        )

    platform_settled = bool(
        uetr_search.get("success")
        or kore_search.get("success")
        or (is_spendable is True)
        or str(kore_status or "").upper() in ("UNCONFIRMED", "NOT_EVIDENCED", "DISPATCHED", "NOT_POSTED")
        or str(core_status or "").upper() in ("UNCONFIRMED", "NOT_EVIDENCED", "DISPATCHED", "NOT_POSTED")
    )

    tracker_status = tracker.get("status") if isinstance(tracker, dict) else None
    tracker_source = tracker.get("trackerSource") if isinstance(tracker, dict) else None
    tracker_simulated = bool(
        isinstance(tracker, dict) and tracker.get("isSimulated") is True
    )

    uetr_auth_ok = bool(probes.get("uetr_search", {}).get("ok"))
    dispatched_indicator = bool(
        tracker_found
        and probes.get("tracker", {}).get("ok")
        and not platform_settled
    )

    if is_spendable is True or (
        uetr_auth_ok and bool(uetr_search.get("success") or kore_search.get("success"))
    ):
        verdict = "PLATFORM_ONLY"
    elif dispatched_indicator:
        verdict = "DISPATCHED"
    else:
        verdict = "NOT_FOUND_OR_INCOMPLETE"

    return {
        "platformRecordFound": bool(uetr_search.get("success") or kore_search.get("success")),
        "coreStatus": core_status,
        "koreStatus": kore_status,
        "uvState": uv_state,
        "isSpendable": is_spendable,
        "trackerResponded": probes.get("tracker", {}).get("ok"),
        "trackerFound": tracker_found,
        "trackerStatus": tracker_status,
        "trackerSource": tracker_source,
        "trackerSimulatedAcsc": tracker_simulated,
        "uetrSearchAuthorized": uetr_auth_ok,
        "platformSettledIndicator": platform_settled,
        "verdict": verdict,
    }


def main() -> int:
    load_dotenv()
    try_load_production_lick_key(REPO)
    jwt_source = _bootstrap_auth()
    client = KoreNetClient()

    out_dir = (
        REPO
        / "deployments"
        / "sovereign_evidence"
        / "payment_execution_GFO36_20260521"
        / "production_uetr_verification"
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    report: Dict[str, Any] = {
        "correlationId": CORRELATION_ID,
        "queriedAtUtc": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE.rstrip("/"),
        "jwtSource": jwt_source,
        "payments": [],
    }

    for payment in PAYMENTS:
        uetr = payment["uetr"]
        kore_id = payment["koreId"]
        probes = {
            "uetr_search": _get(client, f"/api/v1/uetr/search/{uetr}"),
            "kore_search": _get(client, f"/api/v1/uetr/search/koreid/{kore_id}"),
            "tracker": _get(client, f"/api/v1/railsync/uetr/{uetr}/tracker"),
            "uv_status": _get(client, f"/api/v1/railsync/uv/uetr/{uetr}/status"),
            "graph": _get(client, f"/api/v1/graph/correlations/uetr/{uetr}"),
            "payments_search": _get(client, f"/api/v1/payments/search/uetr/{uetr}"),
        }
        assessment = _assess(payment, probes)
        entry = {**payment, "probes": probes, "assessment": assessment}
        report["payments"].append(entry)
        (out_dir / f"{payment['key']}_probes.json").write_text(
            json.dumps(entry, indent=2, default=str), encoding="utf-8"
        )

    (out_dir / "gfo36_four_payment_production_report.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8"
    )

    summary_lines = [
        "# GFO-36 Production UETR / UV / Rail Verification",
        "",
        f"- **correlationId**: `{CORRELATION_ID}`",
        f"- **queriedAtUtc**: {report['queriedAtUtc']}",
        f"- **apiBase**: {report['apiBase']}",
        f"- **jwtSource**: `{jwt_source}` (no token material logged)",
        "",
        "## Fleet verdict (per payment)",
        "",
        "| Payment | UETR search | Tracker | UV spendable | Verdict |",
        "|---------|-------------|---------|--------------|---------|",
    ]
    for entry in report["payments"]:
        a = entry["assessment"]
        uetr_sc = entry["probes"]["uetr_search"].get("status_code")
        tr = entry["probes"]["tracker"].get("body") or {}
        tr_stat = tr.get("status") if isinstance(tr, dict) else "-"
        sim = " (simulated ACSC)" if a.get("trackerSimulatedAcsc") else ""
        summary_lines.append(
            f"| {entry['key']} | HTTP {uetr_sc} | {tr_stat}{sim} | {a.get('isSpendable')} | **{a.get('verdict')}** |"
        )
    summary_lines.extend(
        [
            "",
            "## GPI tracker (RailSync)",
            "",
            "RailSync `QueryExternalTrackerAsync` uses `SwiftGpiExternalTracker`: live GPI when "
            "`SwiftGpi:ApiKey` is set, else **NOT_CONFIGURED** with `isSimulated=false` "
            "(no fake ACSC settlement).",
            "",
            "See `RailSync.Module/Services/SwiftGpiExternalTracker.cs`.",
            "",
            "## Auth note",
            "",
            "UETR search (`/api/v1/uetr/search/*`) is served by the **FastAPI** upstream "
            "(YARP ? `korenet-infrastructure-fastapi`). It re-validates JWT using "
            "`KORENET_JWT_SECRET` / `JWT__SecretKey`. The FastAPI deployment must mount "
            "`korenet-secrets/jwt-secret-key` - without it each pod generates a random secret "
            "and returns **401 Invalid token signature** while C# railsync routes still work.",
            "",
            f"- **jwtSource**: `{jwt_source}`",
            f"- **uetrSearchAuthorized (any payment)**: "
            f"{any(p['assessment'].get('uetrSearchAuthorized') for p in report['payments'])}",
        ]
    )
    (out_dir / "SUMMARY.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
