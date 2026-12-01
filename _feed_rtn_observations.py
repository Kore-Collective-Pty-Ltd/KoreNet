"""Feed bank-side credit observations into each member agent node.

Last leg of rail finality: the rail-events dispatch only gets the instruction
to the bank's agent (class INSTRUCTION — not evidence). The RTN callback
fires when the bank-side node observes the posted credit. This posts one
CREDIT ledger entry per bank to its agent's /api/v1/bank/ledger-event
endpoint; the agent forwards the statement to the ingestor and emits
CREDIT_EVIDENCE -> POST /api/settlement/callback/rtn -> transfer Completed.
"""
import json
import subprocess
import struct
import sys

import pyodbc

REPO = r"C:\Code\KoreNetFinal\KoreNet"

def db_conn():
    tok = json.loads(subprocess.run(
        ["az", "account", "get-access-token", "--resource", "https://database.windows.net"],
        shell=True, capture_output=True, text=True).stdout)["accessToken"]
    tb = tok.encode("utf-16-le")
    packed = struct.pack("<i", len(tb)) + tb
    return pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=korenet-sql-san-prod.database.windows.net;DATABASE=KoreNetProd;",
        attrs_before={1256: packed})

def post_entry(pod, ns, entry):
    body = json.dumps(entry)
    code = (
        "import urllib.request,json,sys;"
        f"e=json.loads(sys.argv[1]);"
        "req=urllib.request.Request('http://localhost:8080/api/v1/bank/ledger-event',"
        "data=json.dumps(e).encode(),headers={'Content-Type':'application/json'},method='POST');"
        "r=urllib.request.urlopen(req,timeout=60);print(r.status, r.read().decode()[:300])"
    )
    r = subprocess.run(
        ["kubectl", "exec", "-n", ns, pod, "--", "python3", "-c", code, body],
        capture_output=True, text=True, timeout=90)
    return r.returncode, (r.stdout + r.stderr).strip()

def main():
    slug_map = json.load(open(f"{REPO}/_agent_slug_map.json"))
    for k, v in json.load(open(f"{REPO}/_agent_slug_map_default.json")).items():
        slug_map.setdefault(k, v)
    cn = db_conn()
    cur = cn.cursor()
    cur.execute("""
        SELECT t.TransferId, t.Amount, t.Currency, t.Uetr, t.ProviderReference,
               t.DestinationDetails, r.AccountIdentifier
        FROM fabric.TreasuryTransfers t
        LEFT JOIN fabric.TreasuryRecipients r ON r.RecipientCode = t.ToRecipientCode
        WHERE t.TransferId LIKE 'USETLE-%' AND t.MovementStatus = 'DISPATCHED'
    """)
    transfers = cur.fetchall()

    # pod inventory per namespace
    pods = {}
    for ns in ("korenet", "default"):
        out = subprocess.run(
            ["kubectl", "get", "pods", "-n", ns, "-o", "json"],
            capture_output=True).stdout
        for item in json.loads(out)["items"]:
            pods[item["metadata"]["name"]] = ns

    # deployment -> running pod
    dep_to_pod = {}
    for name in pods:
        base = name.rsplit("-", 2)[0]
        dep_to_pod.setdefault(base, name)

    retry_only = set(open(f"{REPO}/_rtn_retry.txt").read().split()) if "--retry" in sys.argv else None

    results = {"ok": [], "fail": []}
    for (tid, amount, ccy, uetr, instr_id, dest, acct) in transfers:
        if retry_only is not None and tid not in retry_only:
            continue
        bic = json.loads(dest).get("bic") if dest else None
        # resolve slug via node table (same as republish)
        cur.execute("SELECT node_id FROM railsync.bank_agent_node WHERE bank_swift=? AND node_id LIKE 'bankface.%'", bic)
        row = cur.fetchone()
        slug = row[0].split(".")[1] if row else None
        agent = slug_map.get(slug) or (slug_map.get("zerobank") if slug == "bankzero" else None)
        if not agent:
            results["fail"].append((tid, "no agent"))
            continue
        pod = dep_to_pod.get(agent["deploy"])
        if not pod:
            results["fail"].append((tid, f"no pod for {agent['deploy']}"))
            continue
        entry = {
            "direction": "CREDIT",
            "amount": str(amount),
            "currency": ccy,
            "account": acct,
            "uetr": uetr,
            "reference": instr_id,
            # ResolveTransferAsync only does a PK lookup on TransferId — the
            # RTN envelope's instructionId must carry it
            "transferId": tid,
            # The finality projection resolves the payment_finalities row by
            # KoreId first; kore_id = 'KORE-US-' + TransferId for this family
            "koreId": f"KORE-US-{tid}",
            # endToEndId wins accountServicerReference; fresh suffix keeps the
            # credit entry out of every prior entry dedup key
            "endToEndId": f"{instr_id}-LEDGERR4",
            "externalReference": f"LEDGERR4-{instr_id}",
            "narrative": f"USETLE treasury hydration post {tid}",
            "valueDate": "2026-11-28",
        }
        try:
            rc, out = post_entry(pod, pods[pod], entry)
            if rc == 0 and out.startswith("200"):
                results["ok"].append(tid)
            else:
                results["fail"].append((tid, out[:160]))
        except Exception as e:
            results["fail"].append((tid, f"{type(e).__name__}: {e}"))
        print(f"{tid}: {'OK' if tid in results['ok'] else 'FAIL'}", flush=True)

    print(f"\n{len(results['ok'])} posted, {len(results['fail'])} failed")
    for f in results["fail"][:15]:
        print("  ", f)

if __name__ == "__main__":
    main()
