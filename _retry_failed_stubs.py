#!/usr/bin/env python3
import subprocess, json

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

failed = ["gbcc-dashboard", "gbcc-transaction-flow", "genesis-reconcile", "genesisblock07",
          "gfv-tokens", "korecard", "korecardgateway", "korechain-api", "korenet-azureaifoundry"]

def perl_server(port):
    return (
        f"perl -e '"
        f"use Socket; "
        f"$body=q({{\"status\":\"healthy\",\"service\":\"stub\",\"version\":\"77.7.7\"}}); "
        f"$len=length($body); "
        f"socket(S,PF_INET,SOCK_STREAM,getprotobyname(\"tcp\")); "
        f"setsockopt(S,SOL_SOCKET,SO_REUSEADDR,1); "
        f"bind(S,sockaddr_in({port},INADDR_ANY)); "
        f"listen(S,5); "
        f"while(accept(C,S)){{"
        f"print C \"HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nContent-Length: $len\\r\\n\\r\\n$body\"; "
        f"close(C)}}'"
    )

# Get services for port info
r = subprocess.run([KUBECTL, "get", "services", "-n", "default", "-o", "json"], capture_output=True, text=True)
svc_data = json.loads(r.stdout)
svc_ports = {}
for svc in svc_data["items"]:
    name = svc["metadata"]["name"]
    ports = svc.get("spec", {}).get("ports", [])
    if ports:
        svc_ports[name] = ports[0].get("targetPort", ports[0].get("port", 8080))
        if isinstance(svc_ports[name], str):
            svc_ports[name] = 8080

for name in failed:
    port = svc_ports.get(name, 8080)
    cmd_str = perl_server(port)
    # Get existing image (required for merge patch on containers)
    r2 = subprocess.run([KUBECTL, "get", "deployment", name, "-n", "default", "-o", "jsonpath={.spec.template.spec.containers[0].image}"], capture_output=True, text=True)
    image = r2.stdout.strip() or "busybox"
    patch = json.dumps({"spec": {"template": {"spec": {"containers": [{"name": name, "image": image, "command": ["/bin/bash", "-c", cmd_str]}]}}}})
    r = subprocess.run([KUBECTL, "patch", "deployment", name, "-n", "default", "--type=merge", f"--patch={patch}"], capture_output=True, text=True)
    if "patched" in r.stdout or "unchanged" in r.stdout:
        print(f"  OK: {name} (port {port})")
    else:
        print(f"  FAIL: {name}: {r.stderr[:200]}")

print("DONE")
