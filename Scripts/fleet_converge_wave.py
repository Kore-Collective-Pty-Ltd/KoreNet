"""Wave executor — arch-aware convergence, owner policy 2026-12-19.

Target resolution per repo: newest amd64/linux digest in ACR (top-10 scan);
fallback to majority running digest when newest is wrong-arch or unresolvable.
korenet-api pinned to 77.7.7 digest regardless.
GitOps-managed deployments (korenet-akskoreneet-* / kip-system) are SKIPPED
and reported for the git/helm pass.
"""
import json, re, subprocess, sys, collections, concurrent.futures, pathlib, time

CACHE = pathlib.Path("scripts/_acr_digest_cache.json")
ARCHCACHE = pathlib.Path("scripts/_acr_arch_cache.json")
API_TARGET = "sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a"
GITOPS_NS = {"kip-system"}
GITOPS_PREFIX = ("korenet-akskoreneet",)

def sh(args, timeout=90):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)

def inventory():
    r = sh(["kubectl", "get", "deploy", "-A", "--request-timeout=30s", "-o", "json"], 120)
    fams = collections.defaultdict(list)
    for d in json.loads(r.stdout)["items"]:
        ns, nm = d["metadata"]["namespace"], d["metadata"]["name"]
        gitops = ns in GITOPS_NS or any(nm.startswith(p) for p in GITOPS_PREFIX)
        for c in d["spec"]["template"]["spec"]["containers"]:
            m = re.match(r"(korenetsacr\.azurecr\.io/[^:@]+)(?::([^@]+))?(?:@(sha256:[a-f0-9]+))?", c["image"])
            if m:
                fams[m.group(1)].append({"ns": ns, "dep": nm, "cont": c["name"], "img": c["image"], "digest": m.group(3), "gitops": gitops})
    return fams

def arch_resolve(repo):
    name = repo.split(".azurecr.io/", 1)[-1]
    r = sh(["az.cmd", "acr", "manifest", "list-metadata", "--registry", "korenetsacr",
            "--name", name, "--orderby", "time_desc", "--top", "10", "-o", "json"], 90)
    try:
        ms = json.loads(r.stdout)
    except Exception:
        return None, "unparseable"
    for m in ms:
        if m.get("architecture") == "amd64" and m.get("os") == "linux":
            wrong = len(ms) > 0 and ms[0]["digest"] != m["digest"]
            return m["digest"], ("newest-amd64" + (" (skipped wrong-arch newer)" if wrong else ""))
    return None, "no amd64/linux manifest in top 10"

def majority_digest(members):
    cnt = collections.Counter(m["digest"] for m in members if m["digest"])
    return cnt.most_common(1)[0][0] if cnt else None

def main():
    fams = inventory()
    cache = json.loads(CACHE.read_text())
    archcache = json.loads(ARCHCACHE.read_text()) if ARCHCACHE.exists() else {}
    # determine candidate repos needing arch resolution: any family with an off-newest member
    todo = []
    for repo, members in fams.items():
        if repo.endswith("/korenet-api"):
            continue
        newest = cache.get(repo)
        if not newest:
            continue
        if any(m["img"] != f"{repo}@{newest}" for m in members):
            todo.append(repo)
    missing = [r for r in todo if r not in archcache]
    print(f"{len(todo)} repos with drift vs cached-newest; resolving arch for {len(missing)}")
    def one(repo):
        return repo, arch_resolve(repo)
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for repo, res in ex.map(one, missing):
            archcache[repo] = res
    ARCHCACHE.write_text(json.dumps(archcache, indent=1))

    plan, gitops_deferred, unresolved = [], [], []
    for repo, members in fams.items():
        if repo.endswith("/korenet-api"):
            target, why = API_TARGET, "owner-pin-77.7.7"
        else:
            dg, why = archcache.get(repo, (None, ""))
            if not dg:
                dg = majority_digest(members)
                why = "majority-fallback"
            target = dg
        if not target:
            unresolved.append(repo)
            continue
        timg = f"{repo}@{target}"
        for m in members:
            if m["img"] == timg:
                continue
            item = {**m, "target": timg, "family": repo.split("/")[-1], "why": why}
            (gitops_deferred if m["gitops"] else plan).append(item)
    print(f"plan: {len(plan)} patchable, {len(gitops_deferred)} gitops-deferred, {len(unresolved)} unresolved")
    pathlib.Path("scripts/_converge_plan.json").write_text(json.dumps({"plan": plan, "gitops": gitops_deferred, "unresolved": unresolved}, indent=1))
    if len(sys.argv) < 2 or sys.argv[1] == "plan":
        byfam = collections.Counter(i["family"] for i in plan)
        for f, n in byfam.most_common(10):
            print(f"  {f}: {n}")
        return
    wave = sys.argv[1]
    if wave == "small":
        sel = [i for i in plan if i["family"] not in ("korenet-api", "bank-agent-node")]
    elif wave == "bankagents":
        sel = [i for i in plan if i["family"] == "bank-agent-node"]
    elif wave == "api":
        sel = [i for i in plan if i["family"] == "korenet-api"]
    else:
        sel = plan
    print(f"executing wave {wave}: {len(sel)} containers")
    ok = fail = 0
    for it in sel:
        r = sh(["kubectl", "set", "image", f"deployment/{it['dep']}", f"{it['cont']}={it['target']}", "-n", it["ns"], "--request-timeout=30s"], 60)
        if r.returncode == 0:
            ok += 1
        else:
            fail += 1
            print(f"  FAIL {it['ns']}/{it['dep']}: {r.stderr.strip()[:90]}")
        time.sleep(0.03)
    print(f"wave {wave}: patched {ok}, failed {fail}")

if __name__ == "__main__":
    main()
