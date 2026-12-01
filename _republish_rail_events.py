"""Republish the 76 dispatched USETLE instructions onto rail-events.

Root cause of the dead bus leg: ServiceBusEventPublisher.ResolveDestination()
normalises 'rail-events' to the default queue ('korenet-events') because the
topic is absent from the ServiceBusTopics whitelist. The original publishes
succeeded (transfers went DISPATCHED) but the envelopes landed on the wrong
entity and were consumed/dropped there.

This script re-mints the exact envelope PublishInstructionAsync builds and
sends it directly to the rail-events topic so the bank agent nodes (which
consume <bank>-ledger-sync subscriptions) complete the chain: forward to
inward-confirmation-ingestor, then emit RTN evidence.
"""
import base64
import json
import subprocess
import struct
import sys
from datetime import datetime, timezone

import pyodbc
from azure.servicebus import ServiceBusClient, ServiceBusMessage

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

def read_metadata(raw, key):
    try:
        return (json.loads(raw) or {}).get(key) if raw else None
    except Exception:
        return None

def main():
    slug_map = json.load(open(f"{REPO}/_agent_slug_map.json"))
    slug_map.update(json.load(open(f"{REPO}/_agent_slug_map_default.json")))
    cn = db_conn()
    cur = cn.cursor()

    cur.execute("""
        SELECT t.TransferId, t.Amount, t.Currency, t.FromVaultId, t.ToRecipientCode,
               t.Uetr, t.ProviderReference, t.Metadata, t.DestinationDetails,
               r.Name, r.AccountIdentifier
        FROM fabric.TreasuryTransfers t
        LEFT JOIN fabric.TreasuryRecipients r ON r.RecipientCode = t.ToRecipientCode
        WHERE t.TransferId LIKE 'USETLE-%' AND t.MovementStatus = 'DISPATCHED'
    """)
    transfers = cur.fetchall()
    print(f"{len(transfers)} dispatched transfers")

    # bank_agent_node rows: BIC -> bank_id (our bankface.<slug> registrations)
    cur.execute("SELECT node_id, bank_id, bank_swift FROM railsync.bank_agent_node")
    bic_to_node = {}
    for node_id, bank_id, swift in cur.fetchall():
        if node_id and node_id.startswith("bankface."):
            bic_to_node.setdefault(swift, (node_id, bank_id))

    conn = base64.b64decode(open(f"{REPO}/_sb_conn_b64.txt").read().strip()).decode()

    envelopes = []
    skipped = []
    for (tid, amount, ccy, vault, recip_code, uetr, instr_id,
         meta, dest, recip_name, recip_acct) in transfers:
        bic = read_metadata(dest, "bic")
        node = bic_to_node.get(bic)
        if not node:
            skipped.append((tid, f"no agent node for BIC {bic}"))
            continue
        node_id, bank_id = node
        slug = node_id.split(".")[1]
        # bankzero member (ZERBZAJJ) is served by the zerobank deploy (ZERMZAJJ)
        agent = slug_map.get(slug) or (slug_map.get("zerobank") if slug == "bankzero" else None)
        if not agent or not agent.get("key"):
            skipped.append((tid, f"no agent deploy for slug {slug}"))
            continue
        env = {
            "messageType": "PAYMENT_INSTRUCTION",
            "eventType": "INSTRUCTION_DISPATCHED",
            "sourceSystem": "UNIVERSAL_SETTLEMENT",
            # pod scope guard key — must equal KORENET_BANK_KEY
            "bankId": agent["key"],
            "bankSlug": slug,
            "bankBic": bic,
            "nodeId": node_id,
            "instructionId": instr_id,
            "endToEndId": instr_id,
            "transferId": tid,
            "uetr": uetr,
            "koreId": read_metadata(meta, "koreId"),
            "amount": str(amount),
            "currency": ccy,
            "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "account": recip_acct,
            "direction": "CREDIT",
            "debtor": {"account": vault, "vault": vault},
            "creditor": {"name": recip_name, "account": recip_acct, "bic": bic},
            "correlationId": tid,
            "causationId": f"usetle-dispatch:{tid}",
            "dispatchedAt": datetime.now(timezone.utc).isoformat(),
        }
        envelopes.append(env)

    print(f"{len(envelopes)} envelopes, {len(skipped)} skipped")
    for s in skipped[:10]:
        print("  SKIP", s)

    if "--send" not in sys.argv:
        print(json.dumps(envelopes[0], indent=1)[:1200])
        print("dry-run; pass --send to publish")
        return

    sent = 0
    with ServiceBusClient.from_connection_string(conn) as client:
        with client.get_topic_sender("rail-events") as sender:
            for env in envelopes:
                msg = ServiceBusMessage(
                    json.dumps(env).encode(),
                    subject="rail-events",
                    content_type="application/json",
                    message_id=f"ID-{env['transferId']}-republish",
                    correlation_id=env["correlationId"],
                )
                msg.application_properties = {
                    "correlationId": env["correlationId"],
                    "causationId": env["causationId"],
                    "schemaVersion": "1.0",
                }
                sender.send_messages(msg)
                sent += 1
    print(f"published {sent} to rail-events")

if __name__ == "__main__":
    main()
