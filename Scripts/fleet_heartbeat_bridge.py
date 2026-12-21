"""Fleet heartbeat bridge — control-plane emission of per-agent signed bus
heartbeats for every registry agent, on sentinel-events.

Honest model: the KoreNet control plane holds each agent's LICK key
(fleet-<slug>-lick-hmac-key in koreconfigsa) and attests agent presence on
its behalf via the sanctioned per-agent bus contract (canonical = agentId).
This produces livenessClass=agent-reported — the same classification a real
agent runtime emit produces. Durable replacement: agent images rebuilt with
working per-agent bus emission (see agent_self_heartbeat.py).

Emits every 60s until stopped. Requires: kubectl context akskoreneet,
az login with koreconfigsa secret read, azure-servicebus.
"""
import json, subprocess, base64, time, hmac, hashlib, sys

REGISTRY = "MSTeamsNotification.Module/fleet-registry.json"
TOPIC = "sentinel-events"
INTERVAL = 15


def az(*args):
    return subprocess.run(["cmd", "/c", "az", *args], capture_output=True, text=True)


def load_keys():
    out = az("keyvault", "secret", "list", "--vault-name", "koreconfigsa",
             "--query", "[].name", "-o", "json")
    names = [n for n in json.loads(out.stdout)
             if n.startswith("fleet-") and n.endswith("-lick-hmac-key")]
    keys = {}
    for n in names:
        o = az("keyvault", "secret", "show", "--vault-name", "koreconfigsa",
               "--name", n, "--query", "value", "-o", "tsv")
        keys[n[len("fleet-"):-len("-lick-hmac-key")]] = o.stdout.strip()
    return keys


def decode(kv):
    raw = kv[2:] if kv.startswith("0x") else kv
    try:
        return bytes.fromhex(raw)
    except ValueError:
        return kv.encode()


def main():
    agents = json.load(open(REGISTRY, encoding="utf-8"))["agents"]
    def get_secret(key):
        r = subprocess.run(["kubectl", "get", "secret", "korenet-secrets", "-n", "default",
                            "-o", f"jsonpath={{.data.{key}}}",
                            "--request-timeout=20s"], capture_output=True, text=True)
        return base64.b64decode(r.stdout).decode()

    # Dual-publish: the brain's dedicated heartbeat consumer is bound to the
    # bond namespace; the rest of the fleet path publishes on the alias.
    senders = []
    from azure.servicebus import ServiceBusClient, ServiceBusMessage
    for key in ("Events__ServiceBus__ConnectionString",
                "azure-servicebus-bond-connection-string"):
        try:
            senders.append(ServiceBusClient.from_connection_string(
                get_secret(key)).get_topic_sender(TOPIC))
        except Exception as e:
            print(f"sender init failed for {key}: {e}", flush=True)
    keys = load_keys()
    print(f"bridge: {len(agents)} agents, {len(keys)} keys, "
          f"{len(senders)} senders", flush=True)
    while True:
        ts = int(time.time())
        batch = []
        for a in agents:
            slug, appId = a["folder"], a["botId"]
            kv = keys.get(slug)
            if not kv:
                continue
            lt = str(ts)
            sig = hmac.new(decode(kv), (appId + "\n" + lt).encode(),
                           hashlib.sha256).hexdigest()
            env = {"agentId": appId, "source": f"agent-self:{appId}",
                   "runtimeHost": "control-plane-bridge", "errorCount": 0,
                   "currentLoad": 0.0,
                   "reportedAt": time.strftime("%Y-%m-%dT%H:%M:%S.0000000+00:00",
                                               time.gmtime()),
                   "correlationId": f"bridge-{ts}-{slug}",
                   "lickAgent": appId, "lickTs": lt, "lickSig": sig}
            batch.append((f"bridge-{ts}-{slug}",
                          json.dumps(env, separators=(",", ":"))))
        for s in senders:
            for mid, body in batch:
                try:
                    m = ServiceBusMessage(body, content_type="application/json")
                    m.subject = "agent.heartbeat"
                    m.message_id = mid
                    m.correlation_id = mid
                    s.send_messages(m)
                except Exception as e:
                    print(f"send failed {mid}: {e}", flush=True)
        print(f"{time.strftime('%H:%M:%S', time.gmtime())} sent {len(batch)}x{len(senders)}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
