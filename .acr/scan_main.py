import yaml
from collections import Counter

docs = list(yaml.safe_load_all(open(".acr/_main_rendered.yaml", encoding="utf-8")))
affected = []
keycount = Counter()
for d in docs:
    if not isinstance(d, dict):
        continue
    kind = d.get("kind")
    if kind not in ("Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob"):
        continue
    name = d.get("metadata", {}).get("name", "?")
    try:
        if kind == "CronJob":
            spec = d["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        else:
            spec = d["spec"]["template"]["spec"]
    except Exception:
        continue
    for c in spec.get("containers", []):
        cnt = Counter(e["name"] for e in c.get("env", []) if isinstance(e, dict) and "name" in e)
        dups = {k: v for k, v in cnt.items() if v > 1}
        if dups:
            affected.append((name, c.get("name"), dups))
            for k in dups:
                keycount[k] += 1

print("rendered objects with duplicate env:", len(affected))
print("most common duplicated keys:", keycount.most_common(12))
print("--- affected ---")
for n, c, dd in affected:
    print(f"  {n} / {c} -> {dd}")
