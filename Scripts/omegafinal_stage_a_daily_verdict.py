#!/usr/bin/env python3
"""Stage A daily verdict producer — omegafinal vault shadow scan.

Runs the full structural compare between public."Vaults" (source) and
omegafinal.vault_pair rows where korenetVaultRef='public.Vaults'
(mirror), then appends a dated verdict entry to
<KORENET_SOVEREIGN_EVIDENCE_DIR>/omegafinal-stage-a-daily-verdicts.json —
the evidence file the Stage D demote handler's stage-a-window gate reads
(>=7 consecutive UTC days verdict=MATCH, zero STRUCTURAL_DRIFT).

Compare is structural only — vault_id + currency. Balance is excluded per
the cutover spec (source balance is live; openingBalance is a snapshot).

Read-only against both stores. Mirror reads go through the authorized
internal endpoint (no SQL driver needed for that leg); the source is read
with pyodbc over KORENET_SQL_CONNECTION_STRING (SELECT only).

Runs as a daily CronJob in korenet-copilot (executor image has python +
pyodbc). Same-day re-runs overwrite that day's entry (idempotent).
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

EVIDENCE_DIR = Path(
    os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR") or "/var/lib/runbook-executor/evidence"
)
VERDICTS_FILE = EVIDENCE_DIR / "omegafinal-stage-a-daily-verdicts.json"
READ_URL = os.getenv(
    "OMEGAFINAL_READ_URL",
    "http://korenet-akskoreneet-korenet-api.korenet:8080/internal/omegafinal/read",
)


# Error text that marks a permanent refusal — never retried. Anything else
# from the mirror leg (read_failed, timeouts, upstream 5xx) is treated as
# transient and retried, matching the source-read posture.
_PERMANENT_MARKERS = (
    "401", "403", "unauthorized", "forbidden", "permission",
    "authentication", "denied", "not authorized", "invalid agent",
    "invalid query", "not whitelisted", "not permitted", "bad request",
)


def _permanent_read_error(msg: str) -> bool:
    low = msg.lower()
    return any(marker in low for marker in _PERMANENT_MARKERS)


def omegafinal_read(query: str, parameters: dict, correlation_id: str):
    """POST the whitelisted internal read with retry/backoff.

    5 attempts, exponential backoff capped at 45s (same schedule as the
    source fabric read in the deployed variant). HTTP 4xx (except 408/429)
    and permanent refusal text raise immediately; transient failures
    retry. Raises the last error after the final attempt — fail-closed.
    """
    body = json.dumps(
        {
            "query": query,
            "parameters": parameters,
            "correlationId": correlation_id,
            "agentId": "omegafinal-stage-a-daily-verdict",
        }
    ).encode("utf-8")
    last_exc = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(
                READ_URL, data=body, headers={"Content-Type": "application/json"}, method="POST"
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                doc = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # 4xx (except 408/429) is a permanent refusal — do not retry.
            if 400 <= exc.code < 500 and exc.code not in (408, 429):
                raise
            last_exc = exc
        except Exception as exc:
            # URLError, socket timeouts, DNS, JSON decode — transient.
            if _permanent_read_error(str(exc)):
                raise
            last_exc = exc
        else:
            if doc.get("success"):
                return doc.get("resultSets")
            err = str(doc.get("error") or "unknown")
            exc = RuntimeError(f"omegafinal read refused: {err}")
            if _permanent_read_error(err):
                raise exc
            last_exc = exc
        if attempt == 4:
            break
        time.sleep(min(45, 5 * (2 ** attempt)))
    raise last_exc


def main() -> int:
    correlation_id = f"STAGEA-{uuid.uuid4().hex[:12].upper()}"
    today = datetime.now(timezone.utc).date().isoformat()

    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    pg = _sql_connect(_sql_connstr("KORENET_SQL_CONNECTION_STRING"))
    cur = pg.cursor()
    cur.execute('SELECT "Id", "Currency" FROM dbo."Vaults"')
    source = {str(r[0]): r[1] for r in cur.fetchall()}
    pg.close()

    rows = omegafinal_read(
        "vault_pair_index", {"korenetVaultRef": '"public"."Vaults"'}, correlation_id
    )
    mirror = {
        str(r["vaultPairId"]): r.get("currency")
        for r in (rows or [])
        if r.get("vaultPairId")
    }

    missing = [k for k in source if k not in mirror]
    ccy_drift = [
        k
        for k, ccy in source.items()
        if k in mirror
        and mirror[k]
        and ccy
        and str(mirror[k]).upper() != str(ccy).upper()
    ]
    drift = len(missing) + len(ccy_drift)
    verdict = "MATCH" if drift == 0 else "STRUCTURAL_DRIFT"

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    doc = {
        "schema": "omegafinal.stage-a.daily-verdicts/v1",
        "source": 'public."Vaults"',
        "mirror": "omegafinal.vault_pair korenetVaultRef=public.Vaults",
        "dailyVerdicts": [],
    }
    if VERDICTS_FILE.is_file():
        try:
            doc.update(json.loads(VERDICTS_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass  # corrupt file restarts the window — never fake continuity

    entry = {
        "date": today,
        "verdict": verdict,
        "drift": drift,
        "structuralDrift": drift,
        "sourceRows": len(source),
        "mirrorRows": len(mirror),
        "missingCount": len(missing),
        "currencyDrift": len(ccy_drift),
        "correlationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    entries = [e for e in doc["dailyVerdicts"] if e.get("date") != today]
    entries.append(entry)
    entries.sort(key=lambda e: e["date"])
    doc["dailyVerdicts"] = entries
    VERDICTS_FILE.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "eventType": "omegafinal.stage-a.daily-verdict",
                "correlationId": correlation_id,
                "date": today,
                "verdict": verdict,
                "drift": drift,
                "sourceRows": len(source),
                "mirrorRows": len(mirror),
                "verdictsFile": str(VERDICTS_FILE),
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return 0 if verdict == "MATCH" else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(
            json.dumps(
                {
                    "eventType": "omegafinal.stage-a.daily-verdict",
                    "date": datetime.now(timezone.utc).date().isoformat(),
                    "verdict": "ERROR",
                    "error": str(exc)[:300],
                },
                sort_keys=True,
            ),
            flush=True,
        )
        sys.exit(2)
