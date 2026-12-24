import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public.settlement_transactions -> [fabric].[settlement_transactions].
# Connection from KORENET_SQL_CONNECTION_STRING (no cluster secret read).
D = "(uetr IS NULL OR LTRIM(RTRIM(uetr))='') AND (bank_name IS NULL OR LTRIM(RTRIM(bank_name))='')"
UETR = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I
)
with connect(timeout=30) as c, c.cursor() as cur:
    cur.execute(
        f"SELECT id,payment_id,currency,amount,metadata FROM [fabric].[settlement_transactions] WHERE {D}"
    )
    rows = cur.fetchall()
recov = []
norec = []
for rid, pid, ccy, amt, meta in rows:
    m = meta or ""
    u = UETR.search(m)
    rec = None
    try:
        j = json.loads(m) if m.strip().startswith("{") else {}
        rec = j.get("to_recipient") or j.get("recipient") or j.get("beneficiary")
    except Exception:
        pass
    (recov if (u and rec) else norec).append(
        (pid, ccy, amt, u.group(0) if u else None, rec)
    )
print(f"cohort D rows: {len(rows)}")
print(f"  RECOVERABLE (uetr + recipient in metadata): {len(recov)}")
print(f"  not recoverable                          : {len(norec)}")
print()
from collections import Counter

print("=== recoverable, by prefix+currency ===")
cc = Counter((p.split("-")[0] if p else "?", c) for p, c, a, u, r in recov)
for (p, c), n in cc.most_common():
    print(f"   {p:8} {c:4} {n}")
print()
print("=== recoverable value by currency ===")
tot = {}
for p, c, a, u, r in recov:
    tot[c] = tot.get(c, 0) + a
for c, v in sorted(tot.items(), key=lambda kv: -kv[1]):
    print(f"   {c} {v:>22,}")
print()
print("=== named beneficiaries (distinct) ===")
for r in sorted({x[4] for x in recov if x[4]})[:20]:
    print(f"   {r}")
print()
print("=== NOT recoverable, by prefix+currency (with value) ===")
nn = {}
for p, c, a, u, r in norec:
    k = ((p.split("-")[0] if p else "?"), c)
    nn[k] = (nn.get(k, (0, 0))[0] + 1, nn.get(k, (0, 0))[1] + a)
for (p, c), (n, v) in sorted(nn.items(), key=lambda kv: -kv[1][1]):
    print(f"   {p:8} {c:4} n={n:3} sum={v:>26,}")
