"""Fleet image convergence driver — owner-directed 2026-12-19.

Policy:
  korenet-api  -> pinned digest of 77.7.7/20261216-unified-golive (owner choice)
  all others   -> newest ACR digest per repo (owner choice)
  pace         -> canary first, then waves (owner choice)

Usage: python scripts/fleet_converge_driver.py inventory|canary|wave <n>|status
"""
import json, re, subprocess, sys, collections, concurrent.futures, pathlib

CACHE = pathlib.Path("scripts/_acr_digest_cache.json")
STATE = pathlib.Path("scripts/_converge_driver_state.json")
API_TARGET_DIGEST = "sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a"

def sh(args, timeout=90):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)

def inventory():
    r = sh(["kubectl", "get", "deploy", "-A", "--request-timeout=30s", "-o", "json"], 120)
    deps = json.loads(r.stdout)["items"]
    fams = collections.defaultdict(list)
    for d in deps:
        ns, nm = d["metadata"]["namespace"], d["metadata"]["name"]
        for c in d["spec"]["template"]["spec"]["containers"]:
            img = c["image"]
            m = re.match(r"(.+\.azurecr\.io/[^:@]+)(?::([^@]+))?(?:@(sha256:[a-f0-9]+))?", img)
            if m:
                fams[m.group(1)].append({"ns": ns, "dep": nm, "cont": c["name"], "img": img, "digest": m.group(3)})
    return fams

def newest_digest(repo):
    name = repo.split(".azurecr.io/", 1)[-1]
    r = sh(["az.cmd", "acr", "manifest", "list-metadata", "--registry", "korenetsacr",
            "--name", name, "--orderby", "time_desc", "--top", "1", "-o", "json"], 90)
    try:
        m = json.loads(r.stdout)
        return m[0]["digest"] if m else None
    except Exception:
        return None

def resolve_all(repos, workers=8):
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    missing = [r for r in repos if r not in cache]
    print(f"resolving {len(missing)} digests ({len(cache)} cached)")
    def one(repo):
        return repo, newest_digest(repo)
    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        for repo, dg in ex.map(one, missing):
            cache[repo] = dg
    CACHE.write_text(json.dumps(cache, indent=1))
    return cache

def target_for(repo, cache):
    if repo.endswith("/korenet-api"):
        return API_TARGET_DIGEST
    return cache.get(repo)

def plan(fams, cache):
    items = []
    for repo, members in fams.items():
        tg = target_for(repo, cache)
        if not tg:
            continue
        target_img = f"{repo}@{tg}"
        for m in members:
            if m["img"] != target_img:
                items.append({**m, "target": target_img, "family": repo.split("/")[-1]})
    return items

def apply_items(items, label):
    ok = fail = 0
    for it in items:
        r = sh(["kubectl", "set", "image", f"deployment/{it['dep']}",
                f"{it['cont']}={it['target']}", "-n", it["ns"], "--request-timeout=30s"], 60)
        if r.returncode == 0:
            ok += 1
        else:
            fail += 1
            print(f"  FAIL {it['ns']}/{it['dep']}: {r.stderr.strip()[:100]}")
    print(f"{label}: patched {ok}, failed {fail}")
    return ok, fail

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "inventory"
    fams = inventory()
    print(f"{len(fams)} repos, {sum(len(v) for v in fams.values())} containers")
    if mode == "inventory":
        skew = {r.split('/')[-1]: len({m['img'] for m in v}) for r, v in fams.items() if len({m['img'] for m in v}) > 1}
        print(f"{len(skew)} skewed families")
        return
    cache = resolve_all(list(fams.keys()))
    items = plan(fams, cache)
    print(f"{len(items)} container references off-target")
    byfam = collections.Counter(i["family"] for i in items)
    if mode == "plan":
        for f, n in byfam.most_common(20):
            print(f"  {f}: {n}")
        return
    if mode == "canary":
        # smallest genuinely-divergent non-critical family
        cand = sorted(((f, n) for f, n in byfam.items() if f not in ("korenet-api", "korechain-validators")), key=lambda x: x[1])
        print("canary candidates:", cand[:5])
        fam = cand[0][0] if len(sys.argv) < 3 else sys.argv[2]
        sel = [i for i in items if i["family"] == fam]
        print(f"canary: {fam} — {len(sel)} containers")
        apply_items(sel, "canary")
        return
    if mode == "wave":
        wave = sys.argv[2] if len(sys.argv) > 2 else "small"
        if wave == "api":
            sel = [i for i in items if i["family"] == "korenet-api"]
        elif wave == "validators":
            sel = [i for i in items if i["family"] == "korechain-validators"]
        else:
            sel = [i for i in items if i["family"] not in ("korenet-api", "korechain-validators")]
        print(f"wave {wave}: {len(sel)} containers")
        apply_items(sel, wave)
        return

if __name__ == "__main__":
    main()
