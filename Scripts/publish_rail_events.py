# Publishes repaired bank-bound events to rail-events on the namespace
# reachable via EDGE_INSTRUCTION_BUS_URL (korenet-servicebus-premium) — the live
# bank-agent delivery channel. Runs inside a *-agent-node pod.
import json
import os
import sys

from azure.servicebus import ServiceBusClient, ServiceBusMessage

cs = os.environ["EDGE_INSTRUCTION_BUS_URL"]
events = json.load(open(sys.argv[1]))
client = ServiceBusClient.from_connection_string(cs)
with client:
    sender = client.get_topic_sender("rail-events")
    with sender:
        for e in events:
            msg = ServiceBusMessage(
                json.dumps(e),
                message_id=e["replayId"],  # new execution-attempt id
                subject=e["eventType"],
                correlation_id=e.get("correlationId"),
            )
            msg.application_properties = {
                "eventType": e["eventType"],
                "qgmAnchorId": e["qgmAnchorId"],
                "replayRunId": e["replayRunId"],
                "originalEventId": e["eventId"],
            }
            # Broker-side per-bank SQL filters on <bank>-ledger-sync match this
            # property; same normalisation the bank-agent node applies to the
            # body's bankId before comparing it with its own key.
            bank_id = str(e.get("bankId") or "").strip().upper()
            if bank_id:
                msg.application_properties["bankId"] = bank_id
            sender.send_messages(msg)
            print("sent", e["replayId"][:8], e["eventType"], e["qgmAnchorId"][:20])
print("PUBLISHED", len(events))
