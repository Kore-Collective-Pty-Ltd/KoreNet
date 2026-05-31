"""
inject_redis_secret.py
Injects Events__Redis__ConnectionString secret ref into every deployment.yaml
that does NOT already contain it. Uses the HMAC_KEY block as the insertion anchor.
"""
import pathlib
import re

CHART_DIR = pathlib.Path(__file__).parent / "Infrastructure" / "helm" / "KoreNet-umbrella" / "charts"
SKIP_KEY   = "Events__Redis__ConnectionString"
ANCHOR_KEY = "UNIVERSAL_LICK_HMAC_KEY"

def build_redis_block(indent: int) -> str:
    p1 = " " * indent
    p2 = " " * (indent + 2)
    p3 = " " * (indent + 4)
    p4 = " " * (indent + 6)
    lines = [
        f"{p1}- name: Events__Redis__ConnectionString",
        f"{p2}valueFrom:",
        f"{p3}secretKeyRef:",
        f"{p4}name: korenet-secrets",
        f"{p4}key: redis-connection-string",
    ]
    return "\n".join(lines)

stats = {"injected": 0, "skip_already": 0, "skip_no_anchor": 0}
unhandled = []

for dep in sorted(CHART_DIR.rglob("templates/deployment.yaml")):
    text = dep.read_text(encoding="utf-8")

    if SKIP_KEY in text:
        stats["skip_already"] += 1
        continue

    if ANCHOR_KEY not in text:
        stats["skip_no_anchor"] += 1
        unhandled.append(str(dep))
        continue

    lines = text.splitlines(keepends=True)
    new_lines = []
    i = 0
    inserted = False
    while i < len(lines):
        line = lines[i]
        new_lines.append(line)
        # Find the "key: UNIVERSAL_LICK_HMAC_KEY" line and insert Redis block after it
        if ANCHOR_KEY in line and not inserted:
            # Determine indent from the preceding "- name: HMAC_KEY" line
            # Walk back to find it
            indent = 12  # default
            for j in range(len(new_lines) - 2, max(len(new_lines) - 10, -1), -1):
                m = re.match(r'^( +)- name: HMAC_KEY', new_lines[j])
                if m:
                    indent = len(m.group(1))
                    break
            redis_block = build_redis_block(indent)
            new_lines.append(redis_block + "\n")
            inserted = True
        i += 1

    if inserted:
        dep.write_text("".join(new_lines), encoding="utf-8")
        stats["injected"] += 1
    else:
        stats["skip_no_anchor"] += 1
        unhandled.append(str(dep))

print("=== Redis Injection SUMMARY ===")
for k, v in sorted(stats.items()):
    print(f"  {k}: {v}")
print(f"  TOTAL files: {sum(stats.values())}")
if unhandled:
    print(f"\n⚠  NO_ANCHOR / UNHANDLED ({len(unhandled)}):")
    for u in unhandled:
        print(f"    {u}")
