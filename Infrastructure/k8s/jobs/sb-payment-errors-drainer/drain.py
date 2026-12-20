# drain.py — sb-payment-errors-drainer
#
# Drains every subscription on the DRAIN_TOPIC (default
# korenet-payment-errors) using RECEIVE_AND_DELETE. Mounted into the
# runbook-executor image at /scripts/drain.py via the
# sb-drainer-script ConfigMap (see sb-drainer-script.yaml in this dir,
# generated from this file).
#
# Resilience: namespace korenet-servicebus-premium (Standard SKU) sits at ~80-95%
# of the 1000-connection cap, so management-plane calls can return HTTP
# 503 / Service Bus error 50009 ("wait N seconds"). All Service Bus calls
# go through with_retry(), which honours Retry-After and backs off
# exponentially on throttling. The SDK pipelines also get explicit retry
# totals/backoff so transient transport errors are absorbed natively.

import os
import time

from azure.servicebus import ServiceBusClient, ServiceBusReceiveMode
from azure.servicebus.management import ServiceBusAdministrationClient

cs = os.environ.get("SERVICEBUS_CONNECTION_STRING") or os.environ.get("SERVICE_BUS_CONNECTION_STRING")
TOPIC = os.environ.get("DRAIN_TOPIC", "korenet-payment-errors")
MAX_PER_SUB = int(os.environ.get("DRAIN_MAX_PER_SUB", "30000"))
MAX_ATTEMPTS = int(os.environ.get("DRAIN_MAX_ATTEMPTS", "5"))
RETRY_BASE = float(os.environ.get("DRAIN_RETRY_BASE", "2.0"))
RETRY_MAX = float(os.environ.get("DRAIN_RETRY_MAX", "60.0"))

# SDK-native retry: applied to both pipelines. The management client is a
# REST client (azure-core RetryPolicy); the data-plane client uses AMQP
# transport retry kwargs. 50009 is additionally handled below because the
# service asks for a specific wait that may exceed default backoff.
CLIENT_RETRY_KW = dict(
    retry_total=10,
    retry_backoff_factor=2.0,
    retry_backoff_max=60.0,
)

admin = ServiceBusAdministrationClient.from_connection_string(cs, **CLIENT_RETRY_KW)
sb = ServiceBusClient.from_connection_string(cs, **CLIENT_RETRY_KW)


def _is_throttled(exc):
    s = str(exc)
    return "50009" in s or "throttl" in s.lower()


def _retry_after(exc, default):
    try:
        resp = getattr(exc, "response", None)
        if resp is not None:
            headers = getattr(resp, "headers", None)
            if headers is not None:
                v = headers.get("Retry-After") or headers.get("retry-after")
                if v:
                    return max(float(v), 0.0)
    except Exception:
        pass
    return default


def with_retry(fn, label):
    delay = RETRY_BASE
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return fn()
        except Exception as exc:
            if attempt == MAX_ATTEMPTS or not _is_throttled(exc):
                raise
            wait = min(max(_retry_after(exc, delay), RETRY_BASE), RETRY_MAX)
            print(
                f"{label}: throttled (50009) attempt {attempt}/{MAX_ATTEMPTS}"
                f" - sleeping {wait:.0f}s",
                flush=True,
            )
            time.sleep(wait)
            delay = min(delay * 2, RETRY_MAX)


total = 0
subs = with_retry(lambda: list(admin.list_subscriptions(TOPIC)), "list_subscriptions")
for sub in subs:
    drained = 0
    rx = with_retry(
        lambda s=sub: sb.get_subscription_receiver(
            TOPIC,
            s.name,
            receive_mode=ServiceBusReceiveMode.RECEIVE_AND_DELETE,
            max_wait_time=5,
        ),
        f"{sub.name} receiver",
    )
    with rx:
        while drained < MAX_PER_SUB:
            msgs = with_retry(
                lambda: rx.receive_messages(max_message_count=500, max_wait_time=3),
                f"{sub.name} receive",
            )
            if not msgs:
                break
            drained += len(msgs)
    p = with_retry(
        lambda s=sub: admin.get_subscription_runtime_properties(TOPIC, s.name),
        f"{sub.name} runtime_properties",
    )
    print(f"{sub.name}: drained={drained} remaining={p.active_message_count}")
    total += drained
print("TOTAL_DRAINED:", total)
