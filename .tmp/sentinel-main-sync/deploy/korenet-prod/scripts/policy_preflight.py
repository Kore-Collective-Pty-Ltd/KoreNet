#!/usr/bin/env python3
import yaml, sys

values_file = "charts/korenet-umbrella/values.hydrated.yaml"

with open(values_file) as f:
    values = yaml.safe_load(f)

errors = []

services = values.get("global", {}).get("services", {}).get("chartedImages", {})
for name, svc in services.items():
    img = str(svc.get("image", ""))
    if "<acr>" in img or img.endswith(":latest"):
        errors.append(f"Invalid image for {name}")

    for sec in svc.get("secrets", []):
        if sec not in values.get("global", {}).get("secretsCatalog", {}):
            errors.append(f"Missing secret {sec} for {name}")

if errors:
    print("POLICY VIOLATIONS:")
    for e in errors:
        print("-", e)
    sys.exit(1)

print("Policy preflight passed")
