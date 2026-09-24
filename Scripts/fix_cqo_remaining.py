import subprocess, json

JOBS = [
    (
        "default", "cqo-dashboard-sync",
        'curl --connect-timeout 10 --max-time 30 -f -s '
        '-X POST http://cqo.korenet.svc.cluster.local:8080/api/portal/dashboard/sync '
        '-H "Content-Type: application/json" '
        '-H "X-KoreID: CRON-DASHBOARD-SYNC-$(date +%Y%m%d%H%M%S)" '
        "-d '{\"parallelConcurrency\": 20, \"syncAllDashboards\": true}'\n"
    ),
    (
        "default", "cqo-priority-sync",
        'curl --connect-timeout 10 --max-time 30 -f -s '
        '-X POST http://cqo.korenet.svc.cluster.local:8080/api/priority/sync '
        '-H "Content-Type: application/json" '
        '-H "X-KoreID: CRON-PRIORITY-SYNC-$(date +%Y%m%d%H%M%S)"\n'
    ),
]

for ns, name, new_cmd in JOBS:
    r = subprocess.run(["kubectl", "get", "cronjob", name, "-n", ns, "-o", "json"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"{ns}/{name}: NOT FOUND")
        continue
    d = json.loads(r.stdout)
    d["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["command"][2] = new_cmd
    d.pop("status", None)
    d.get("metadata", {}).pop("managedFields", None)
    r2 = subprocess.run(["kubectl", "apply", "-f", "-"],
                        input=json.dumps(d), capture_output=True, text=True)
    out = (r2.stdout + r2.stderr).strip()[:120]
    print(f"{ns}/{name}: {out}")
