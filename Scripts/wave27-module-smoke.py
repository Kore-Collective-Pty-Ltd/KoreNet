import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

CTX = "akskoreneet-admin"
TAG = "20261127-wave27"
REGISTRY = "korenetsacr.azurecr.io"

# Same exact-repository classification as wave27-module-rollout.py.
REPOS = {
    "paylocksx": {"paylocksx", "korenet/paylocksx"},
    "onofframp": {"onofframp", "korenet/onofframp"},
    "stablecoin": {"stablecoin", "korenet/stablecoin", "korenet-stablecoin"},
    "koretunnel": {"koretunnel", "korenet/koretunnel"},
    "globalmesh": {"globalmesh", "korenet/globalmesh"},
    "treasury": {"treasury", "korenet/treasury"},
    "omniview": {"omniview", "korenet/omniview"},
}
REPO_TO_MODULE = {repo: module for module, repos in REPOS.items() for repo in repos}


def k(*args):
    return subprocess.run(["kubectl", "--context", CTX] + list(args), capture_output=True, text=True)


def image_repo(image):
    base = image.split("@", 1)[0]
    tail = base.split("/", 1)[1] if "/" in base else base
    if ":" in tail.rsplit("/", 1)[-1]:
        tail = ":".join(tail.split(":")[:-1])
    return tail.lower()


def targets():
    r = k("get", "deploy", "-A", "-o", "json")
    items = json.loads(r.stdout)["items"]
    out = []
    for d in items:
        ns = d["metadata"]["namespace"]
        name = d["metadata"]["name"]
        if ns.startswith(("bank-", "edge-node")):
            continue
        for c in d["spec"]["template"]["spec"]["containers"]:
            module = REPO_TO_MODULE.get(image_repo(c["image"]))
            if module:
                out.append((module, ns, name, c["name"], c["image"]))
    return sorted(out)


def probe_http(ns, name, port):
    proc = subprocess.Popen(
        ["kubectl", "--context", CTX, "port-forward", f"deploy/{name}", f"{port}:8080", "-n", ns],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.time() + 18
        last = "no response"
        while time.time() < deadline:
            if proc.poll() is not None:
                return False, f"port-forward exited: {(proc.stdout.read() if proc.stdout else '')[-180:]}"
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as resp:
                    body = resp.read(240).decode("utf-8", "replace").replace("\n", " ")
                    return resp.status == 200, f"HTTP {resp.status} {body[:180]}"
            except urllib.error.HTTPError as e:
                body = e.read(160).decode("utf-8", "replace").replace("\n", " ")
                return False, f"HTTP {e.code} {body[:140]}"
            except Exception as e:
                last = type(e).__name__ + ": " + str(e)[:100]
                time.sleep(0.5)
        return False, last
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()


def log_evidence(ns, name, container):
    r = k("logs", f"deploy/{name}", "-c", container, "-n", ns, "--tail", "80")
    txt = (r.stdout + r.stderr).strip()
    lines = [x for x in txt.splitlines() if x.strip()]
    interesting = [x for x in lines if any(w in x.lower() for w in ("starting", "started", "error", "fatal", "exception", "running"))]
    tail = interesting[-3:] if interesting else lines[-3:]
    return " | ".join(x[-160:] for x in tail) or "no log output"


def main():
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else set(REPOS)
    port = 18100
    failures = 0
    for module, ns, name, container, image in targets():
        if module not in only:
            continue
        port += 1
        desired = f"{REGISTRY}/{module}:{TAG}"
        if image != desired:
            print(f"SKIP {module} {ns}/{name}: image is {image}")
            continue
        if module == "omniview":
            evidence = log_evidence(ns, name, container)
            bad = any(w in evidence.lower() for w in ("fatal", "unhandled exception"))
            print(f"{'FAIL' if bad else 'OK  '} {module:10} {ns}/{name}: worker-log evidence :: {evidence}")
            failures += 1 if bad else 0
        else:
            ok, evidence = probe_http(ns, name, port)
            print(f"{'OK  ' if ok else 'FAIL'} {module:10} {ns}/{name}: /health :: {evidence}")
            failures += 0 if ok else 1
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
