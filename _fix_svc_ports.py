import subprocess, json, os, tempfile

kubectl = os.path.join(os.environ["USERPROFILE"], ".kube", "kubectl.exe")

def patch_svc(name, patch):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(patch, f)
        tmp = f.name
    r = subprocess.run(
        [kubectl, "patch", "svc", name, "-n", "default", "--type=merge", "--patch-file", tmp],
        capture_output=True, text=True
    )
    os.unlink(tmp)
    out = (r.stdout + r.stderr).strip().splitlines()
    print(f"  {name}: {out[-1] if out else 'no output'}")

# bitcoin-node: rpc port should target 8332, p2p port should target 8333
# Need to preserve the existing port structure and fix targetPorts
patch_svc("bitcoin-node", {
    "spec": {
        "ports": [
            {"name": "rpc",  "port": 8332, "targetPort": 8332, "protocol": "TCP"},
            {"name": "p2p",  "port": 8333, "targetPort": 8333, "protocol": "TCP"},
        ]
    }
})

# controlcenter-frontend: svc http:80->80 but container is 8080, fix targetPort to 8080
patch_svc("controlcenter-frontend", {
    "spec": {
        "ports": [
            {"name": "http", "port": 80, "targetPort": 8080, "protocol": "TCP"},
        ]
    }
})

# korenet-koreorchestrator: http:80->8080 but container port is 80, fix targetPort to 80
patch_svc("korenet-koreorchestrator", {
    "spec": {
        "ports": [
            {"name": "http",  "port": 80,    "targetPort": 80,    "protocol": "TCP"},
            {"name": "grpc",  "port": 50051, "targetPort": 50051, "protocol": "TCP"},
        ]
    }
})

print("\nDone.")
