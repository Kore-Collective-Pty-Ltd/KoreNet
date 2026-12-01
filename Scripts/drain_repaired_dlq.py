# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# Completes DLQ originals of the repaired broadcast set on
# korenet-bond-servicebus/ledger-events/*-ledger-sync.
# Runs inside mcp-eventbus pod (SERVICEBUS_CONNECTION_STRING = BOND ns).
# Only completes messages whose messageId is in the known repaired set.
import json, os, sys
from azure.servicebus import ServiceBusClient

KNOWN_IDS = set(json.load(open(sys.argv[1])))  # original messageIds
SUBS = json.load(open(sys.argv[2]))            # subscription names

cs = os.environ["SERVICEBUS_CONNECTION_STRING"]
client = ServiceBusClient.from_connection_string(cs)
done = skipped = 0
with client:
    for sub in SUBS:
        rx = client.get_subscription_receiver(
            "ledger-events", sub, sub_queue="deadletter")
        with rx:
            while True:
                msgs = rx.receive_messages(max_message_count=20,
                                           max_wait_time=5)
                if not msgs:
                    break
                for m in msgs:
                    if m.message_id in KNOWN_IDS:
                        rx.complete_message(m)
                        done += 1
                    else:
                        rx.abandon_message(m)
                        skipped += 1
        print(sub, "done")
print("COMPLETED", done, "SKIPPED(unknown)", skipped)
