import json, subprocess, base64, sys

NS = sys.argv[1] if len(sys.argv) > 1 else "default"
DEPS = sys.argv[2:]  # one or more deployment names


def kx(args, inp=None):
    return subprocess.run(["kubectl", *args], input=inp, capture_output=True, text=True)


def deinline(dep_name):
    secret = f"{dep_name}-db-connstrings"
    dep = json.loads(kx(["get", "deploy", dep_name, "-n", NS, "-o", "json"]).stdout)
    spec = dep["spec"]["template"]["spec"]
    secret_data = {}
    ops = []
    for listname in ("containers", "initContainers"):
        for ci, c in enumerate(spec.get(listname, [])):
            for ei, e in enumerate(c.get("env", [])):
                v = e.get("value") or ""
                if "korenetprog.postgres" in v and "Password=" in v:
                    key = e["name"]
                    secret_data[key] = base64.b64encode(v.encode()).decode()
                    ops.append(
                        {
                            "op": "replace",
                            "path": f"/spec/template/spec/{listname}/{ci}/env/{ei}",
                            "value": {
                                "name": e["name"],
                                "valueFrom": {"secretKeyRef": {"name": secret, "key": key}},
                            },
                        }
                    )
    print(f"[{NS}/{dep_name}] target keys: {len(secret_data)} | patch ops: {len(ops)}", flush=True)
    if not secret_data:
        print(f"[{NS}/{dep_name}] Nothing to do (already de-inlined).", flush=True)
        return True
    man = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"name": secret, "namespace": NS},
        "type": "Opaque",
        "data": secret_data,
    }
    r = kx(["apply", "-f", "-"], inp=json.dumps(man))
    print(f"[{NS}/{dep_name}] Secret:", (r.stdout + r.stderr).strip(), flush=True)
    r = kx(["patch", "deploy", dep_name, "-n", NS, "--type=json", "-p", json.dumps(ops)])
    print(f"[{NS}/{dep_name}] Patch rc={r.returncode}:", (r.stdout + r.stderr).strip(), flush=True)
    return r.returncode == 0


ok = True
for d in DEPS:
    ok = deinline(d) and ok
raise SystemExit(0 if ok else 1)
