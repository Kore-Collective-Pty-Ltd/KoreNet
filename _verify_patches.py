import glob, os

SERVICES_DIR = "services"
issues = []
ok = []
for f in sorted(glob.glob(os.path.join(SERVICES_DIR, "*/app.py"))):
    parts = f.replace("\\", "/").split("/")
    svc = parts[1]
    c = open(f, encoding="utf-8").read()
    checks = {
        "CSP": "Content-Security-Policy" in c,
        "Permissions-Policy": "Permissions-Policy" in c,
        "X-Request-ID": "X-Request-ID" in c,
        "before_request": "_before_req" in c,
        "logging": "logging.basicConfig" in c,
        "uuid": "import uuid" in c,
    }
    bad = [k for k, v in checks.items() if not v]
    if bad:
        issues.append(f"{svc}: MISSING {bad}")
    else:
        ok.append(svc)

print(f"OK: {len(ok)}/31")
if issues:
    for i in issues:
        print("ISSUE:", i)
else:
    print("All 31 services pass all checks!")
