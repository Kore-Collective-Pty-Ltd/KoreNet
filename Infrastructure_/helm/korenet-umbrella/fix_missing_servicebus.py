"""
Scan all sub-chart deployment templates and identify those missing SERVICEBUS env vars.
If --fix, inject the env vars into missing templates.
"""
import os, re, sys

CHARTS_DIR = r"C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
FIX = "--fix" in sys.argv

# Pattern to inject — uses secretKeyRef from korenet-secrets
INJECT_BLOCK = """\
          - name: SERVICEBUS_CONNECTION_STRING
            valueFrom:
              secretKeyRef:
                name: korenet-secrets
                key: azure-servicebus-connection-string
          - name: AZURE_SERVICEBUS_CONNECTION_STRING
            valueFrom:
              secretKeyRef:
                name: korenet-secrets
                key: azure-servicebus-connection-string
"""

missing = []
already = []
skipped = []

for chart in sorted(os.listdir(CHARTS_DIR)):
    tpl_dir = os.path.join(CHARTS_DIR, chart, "templates")
    deploy_yaml = os.path.join(tpl_dir, "deployment.yaml")
    if not os.path.isfile(deploy_yaml):
        skipped.append(chart)
        continue
    with open(deploy_yaml, "r", encoding="utf-8") as f:
        content = f.read()
    if "SERVICEBUS_CONNECTION_STRING" in content:
        already.append(chart)
        continue
    missing.append(chart)
    if FIX:
        # Find where to inject - right before the first "envFrom:" or just before volumeMounts or resources
        # Strategy: inject after the last env item (before envFrom or volumeMounts or resources:)
        # We look for the pattern: "        envFrom:" or "        volumeMounts:" or "        resources:"
        # and insert the block right before the first one found
        
        # Find insertion point: first of envFrom:, volumeMounts:, resources: at 8-space indent
        for anchor in [r'(\n        envFrom:)', r'(\n        volumeMounts:)', r'(\n        resources:)']:
            m = re.search(anchor, content)
            if m:
                insert_pos = m.start(1)
                content = content[:insert_pos] + "\n" + INJECT_BLOCK.rstrip() + content[insert_pos:]
                break
        else:
            # Fallback: append before the last line
            print(f"  WARNING: no anchor found for {chart}, skipping auto-fix")
            continue
        
        with open(deploy_yaml, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print(f"  [FIXED] {chart}")

print(f"\n{'='*60}")
print(f"Charts with SERVICEBUS: {len(already)}")
print(f"Charts MISSING SERVICEBUS: {len(missing)}")
print(f"Charts without deployment.yaml: {len(skipped)}")
print(f"\nMissing list:")
for c in missing:
    print(f"  - {c}")
