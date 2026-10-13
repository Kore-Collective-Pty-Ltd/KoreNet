"""autonomy_latch_transition.py — governed latch state transition.

Reads kore_control.autonomy_latch inside a transaction, applies the move
through AutonomyLatch.transition_to (the module's own permitted-move set —
no raw state write bypasses the state machine), and persists the result.

Usage:
    python Scripts/autonomy_latch_transition.py --to DISARMED --by <actor> --reason "<why>"
    python Scripts/autonomy_latch_transition.py --to ARMED    --by <actor> --reason "<why>"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import korenet_cluster_keys as keys
import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

from korenet_infrastructure.gates.autonomy_latch import (
    LatchState,
    read_latch,
)


def connect():
    kv = {}
    for part in keys.cluster_secrets().get("postgres-connection-string", "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            kv[k.strip().lower()] = v.strip()
    return _sql_connect(
        host=kv.get("host"),
        dbname=kv.get("database", "korenet_fabric"),
        user=kv.get("user id") or kv.get("username"),
        password=kv.get("password"),
        sslmode="require",
        connect_timeout=15,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--to", required=True, choices=[s.value for s in LatchState])
    ap.add_argument("--by", required=True)
    ap.add_argument("--reason", required=True)
    args = ap.parse_args()

    target = LatchState(args.to)
    conn = connect()
    try:
        cur = conn.cursor()
        latch = read_latch(cur)
        nxt = latch.transition_to(target, changed_by=args.by, reason=args.reason)
        cur.execute(
            """UPDATE kore_control.autonomy_latch
               SET state = ?, changed_at_utc = ?, changed_by = ?, reason = ?
               WHERE id = 1""",
            (nxt.state.value, nxt.changed_at_utc, nxt.changed_by, nxt.reason),
        )
        if cur.rowcount != 1:
            conn.rollback()
            print(f"FAIL: latch row update affected {cur.rowcount} rows — rolled back")
            return 1
        conn.commit()
        print(f"{latch.state.value} -> {nxt.state.value}  by={nxt.changed_by}  reason={nxt.reason}")
        return 0
    except Exception as exc:
        conn.rollback()
        print(f"FAIL: {exc}")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
