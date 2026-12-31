import json
import subprocess
import sys
import time

CTX = "akskoreneet-admin"
REGISTRY = "korenetsacr.azurecr.io"
TAG = "20261127-wave27"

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
SKIP_NS_PREFIXES = ("bank-", "edge-node")


def k(*args):
    return subprocess.run(["kubectl", "--context", CTX] + list(args), capture_output=True, text=True)


def image_repo(image):
    base = image.split("@", 1)[0]
    if "/" in base:
        tail = base.split("/", 1)[1]
    else:
        tail = base
    # strip tag only when the colon is in the final path segment
    if ":" in tail.rsplit("/", 1)[-1]:
        tail = ":".join(tail.split(":")[:-1])
    return tail.lower()


def targets():
    r = k("get", "deploy", "-A", "-o", "json")
    if r.returncode:
        raise SystemExit(r.stderr)
    out = []
    for d in json.loads(r.stdout)["items"]:
        ns = d["metadata"]["namespace"]
        name = d["metadata"]["name"]
        if ns.startswith(SKIP_NS_PREFIXES):
            continue
        for idx, c in enumerate(d["spec"]["template"]["spec"]["containers"]):
            repo = image_repo(c["image"])
            module = REPO_TO_MODULE.get(repo)
            if module:
                out.append({
                    "module": module,
                    "ns": ns,
                    "name": name,
                    "container_index": idx,
                    "container": c["name"],
                    "image": c["image"],
                    "ready": d["status"].get("readyReplicas", 0),
                    "replicas": d["spec"].get("replicas", 1),
                })
    return sorted(out, key=lambda x: (x["module"], x["ns"], x["name"]))


def desired(module):
    return f"{REGISTRY}/{module}:{TAG}"


def patch_target(t):
    img = desired(t["module"])
    if t["image"].split("@", 1)[0].endswith(":" + TAG):
        return True, "already desired tag"
    args = ["set", "image", f"deploy/{t['name']}", f"{t['container']}={img}", "-n", t["ns"]]
    r = k(*args)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def rollout_status(t, timeout="180s"):
    r = k("rollout", "status", f"deploy/{t['name']}", "-n", t["ns"], "--timeout", timeout)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "list"
    ts = targets()
    if mode == "list":
        print(f"{len(ts)} standalone module container targets")
        for t in ts:
            print(f"{t['module']:10} {t['ns']}/{t['name']} container={t['container']} ready={t['ready']}/{t['replicas']} image={t['image']}")
        return

    only = set(sys.argv[2:]) if len(sys.argv) > 2 else set(REPOS)
    ts = [t for t in ts if t["module"] in only]
    if mode == "patch":
        for t in ts:
            ok, msg = patch_target(t)
            print(f"{t['module']} {t['ns']}/{t['name']} container={t['container']} {'patched' if ok else 'PATCH FAILED'} :: {msg}")
        return
    if mode == "rollout":
        failures = 0
        for t in ts:
            ok, msg = rollout_status(t)
            print(f"{t['module']} {t['ns']}/{t['name']} {'ROLLOUT OK' if ok else 'ROLLOUT INCOMPLETE'} :: {msg}")
            failures += 0 if ok else 1
        raise SystemExit(1 if failures else 0)
    if mode == "deploy":
        for t in ts:
            ok, msg = patch_target(t)
            print(f"{t['module']} {t['ns']}/{t['name']} container={t['container']} {'patched' if ok else 'PATCH FAILED'} :: {msg}")
            if ok:
                time.sleep(2)
                ok2, msg2 = rollout_status(t)
                print(f"{t['module']} {t['ns']}/{t['name']} {'ROLLOUT OK' if ok2 else 'ROLLOUT INCOMPLETE'} :: {msg2}")
        return
    raise SystemExit("usage: list|patch|rollout|deploy [module...]")


if __name__ == "__main__":
    main()
