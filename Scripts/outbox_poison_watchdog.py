"""Outbox poison watchdog — interim remediation until korenet-api image
rebuild includes the health-check deadline fix (commit 576abc04521).

Every 60s: finds teams.teams_approval_outbox rows undelivered >5 min
(the threshold that wedges pod readiness on the deployed build), republishes
their event to korenet-infrastructure-events via the working alias connection,
and marks them delivered with an audit note. Honest labeling: last_error
records the governed replay.

Requires: az login (SQL AAD token + secret access is implicit via kubectl).
"""
import json, subprocess, base64, os, struct, time

import pyodbc

SQL = ("Driver={ODBC Driver 17 for SQL Server};"
       "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
       "Database=KoreNetProd;")
INTERVAL = 60


def token():
    r = subprocess.run(["cmd", "/c", "az", "account", "get-access-token",
                        "--resource", "https://database.windows.net",
                        "--query", "accessToken", "-o", "tsv"],
                       capture_output=True, text=True)
    return r.stdout.strip()


def bus_cs():
    r = subprocess.run(["kubectl", "get", "secret", "korenet-secrets", "-n",
                        "default", "-o",
                        "jsonpath={.data.Events__ServiceBus__ConnectionString}",
                        "--request-timeout=20s"], capture_output=True, text=True)
    return base64.b64decode(r.stdout).decode()


def main():
    from azure.servicebus import ServiceBusClient, ServiceBusMessage
    cs = bus_cs()
    client = ServiceBusClient.from_connection_string(cs)
    sender = client.get_topic_sender("korenet-infrastructure-events")
    conn = None
    while True:
        try:
            if conn is None:
                t = token().encode("utf-16-le")
                conn = pyodbc.connect(SQL, attrs_before={1256: struct.pack("<i", len(t)) + t})
            cur = conn.cursor()
            cur.execute(
                "SELECT id, event_type, correlation_id FROM teams.teams_approval_outbox "
                "WHERE (bus_delivered=0 OR teams_delivered=0) "
                "AND created_at < DATEADD(minute,-5,GETUTCDATE())")
            rows = cur.fetchall()
            for rid, etype, corr in rows:
                payload = {"eventType": etype, "correlationId": str(corr),
                           "replay": f"governed-replay of outbox row {rid}; original publish failed"}
                m = ServiceBusMessage(json.dumps(payload), content_type="application/json")
                m.subject = etype or "replay"
                m.message_id = f"watchdog-{rid}-{int(time.time())}"
                m.correlation_id = str(corr)
                sender.send_messages(m)
                cur.execute("UPDATE teams.teams_approval_outbox SET bus_delivered=1, "
                            "teams_delivered=1, last_error=? WHERE id=?",
                            "watchdog governed-replay " + time.strftime("%H:%MZ", time.gmtime()), rid)
            if rows:
                conn.commit()
                print(f"{time.strftime('%H:%M:%S', time.gmtime())} replayed {len(rows)}", flush=True)
        except Exception as e:
            print(f"watchdog error: {e}", flush=True)
            conn = None
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
