import sys, uuid
sys.path.insert(0, "/app")
from azure.servicebus import ServiceBusClient
from azure.identity import DefaultAzureCredential
import os

ns = os.environ.get("SERVICE_BUS_NAMESPACE_FQDN", "korenet-servicebus-premium.servicebus.windows.net")
client = ServiceBusClient(ns, DefaultAzureCredential())
receiver = client.get_subscription_receiver(topic_name="ledger-events", subscription_name="smbc-ledger-sync", max_wait_time=10)
deadlettered = 0
with receiver:
    for _ in range(30):
        msgs = receiver.receive_messages(max_message_count=10, max_wait_time=8)
        if not msgs:
            break
        for m in msgs:
            try:
                body = m.body
                if isinstance(body, (bytes, bytearray)):
                    body = body.decode()
                import json as j
                if not isinstance(body, str):
                    body = "".join(body) if not isinstance(body, str) else body
                data = j.loads(str(body)) if isinstance(body, str) else None
            except Exception:
                data = None
            corr = (data or {}).get("correlationId", "") if data else ""
            try:
                uuid.UUID(str(corr))
                is_guid = True
            except Exception:
                is_guid = False
            if not is_guid:
                receiver.dead_letter_message(m, reason="poison-envelope-non-guid-correlation", error_description="replayed with corrected GUID envelope")
                deadlettered += 1
                print("deadlettered:", corr)
            else:
                receiver.abandon_message(m)
                print("left for processing:", corr)
print("done, deadlettered", deadlettered)
