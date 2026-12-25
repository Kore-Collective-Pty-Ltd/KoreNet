#!/usr/bin/env python3
"""Scale default-namespace deployments to 1 when their service has ingress but zero endpoints."""
import json
import subprocess

ing = json.loads(
    subprocess.check_output(
        ["kubectl", "get", "ingress", "-n", "default", "-o", "json"], text=True
    )
)
eps = {
    i["metadata"]["name"]: sum(
        len(s.get("addresses", [])) for s in i.get("subsets", []) or []
    )
    for i in json.loads(
        subprocess.check_output(
            ["kubectl", "get", "endpoints", "-n", "default", "-o", "json"], text=True
        )
    )["items"]
}
deploys = {
    i["metadata"]["name"]: i
    for i in json.loads(
        subprocess.check_output(
            ["kubectl", "get", "deploy", "-n", "default", "-o", "json"], text=True
        )
    )["items"]
}

needed = set()
for item in ing["items"]:
    for rule in item.get("spec", {}).get("rules", []) or []:
        for path in (rule.get("http", {}) or {}).get("paths", []) or []:
            sname = path.get("backend", {}).get("service", {}).get("name")
            if sname:
                needed.add(sname)

scaled = []
for svc in sorted(needed):
    if eps.get(svc, 0) > 0:
        continue
    dep_name = svc if svc in deploys else None
    if not dep_name:
        for name, d in deploys.items():
            labels = d["spec"]["template"]["metadata"].get("labels", {})
            if labels.get("app") == svc or name == svc:
                dep_name = name
                break
    if not dep_name:
        continue
    replicas = deploys[dep_name]["spec"].get("replicas", 1)
    if replicas == 0:
        subprocess.run(
            [
                "kubectl",
                "scale",
                "deployment",
                dep_name,
                "-n",
                "default",
                "--replicas=1",
            ],
            check=True,
        )
        scaled.append(dep_name)
        print(f"scaled {dep_name}")

print(f"TOTAL_SCALED={len(scaled)}")
