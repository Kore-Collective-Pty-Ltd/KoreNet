#!/usr/bin/env python3
import yaml, sys

f = "charts/korenet-umbrella/values.hydrated.yaml"
with open(f) as fh:
    v = yaml.safe_load(fh)

errors = []

svc = v.get("global", {}).get("services", {}).get("chartedImages", {})
cluster_policy = v.get("global", {}).get("workloadPolicy", {})

for name, s in svc.items():
    img = str(s.get("image", ""))
    if "<acr>" in img or img.endswith(":latest"):
        errors.append(f"invalid image: {name}")

    weight = s.get("workloadWeight", "medium")
    if weight == "heavy" and not cluster_policy.get("allowHeavy", True):
        errors.append(f"heavy workload blocked on this cluster class: {name}")

    for sec in s.get("secrets", []):
        if sec not in v.get("global", {}).get("secretsCatalog", {}):
            errors.append(f"missing secret mapping: {sec} for {name}")

if errors:
    print("STRICT POLICY FAILURES:")
    for e in errors:
        print("-", e)
    sys.exit(1)

print("STRICT POLICY PASSED")
