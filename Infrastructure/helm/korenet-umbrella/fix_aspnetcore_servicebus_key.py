"""
Add AzureServiceBus__ConnectionString (double underscore) to all deployment templates
that are missing it. ASP.NET Core maps double-underscore env vars to colon-separated
config keys: AzureServiceBus__ConnectionString -> AzureServiceBus:ConnectionString

The deployed 77.7.7 image's IConfiguration overload checks configuration["AzureServiceBus:ConnectionString"]
first, which requires this double-underscore env var convention. Without it the old code
falls through to null and throws InvalidOperationException.

Usage:
  python fix_aspnetcore_servicebus_key.py            # dry-run (no changes)
  python fix_aspnetcore_servicebus_key.py --fix      # apply changes
"""
import os, re, sys

CHARTS_DIR = r"C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
FIX = "--fix" in sys.argv

INJECT_BLOCK = """\
          - name: AzureServiceBus__ConnectionString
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
    if "AzureServiceBus__ConnectionString" in content:
        already.append(chart)
        continue
    # Only patch charts that have an env section (i.e. .NET services)
    if "env:" not in content and "envFrom:" not in content:
        skipped.append(chart)
        continue
    missing.append(chart)
    if FIX:
        # Inject right before the first envFrom:, volumeMounts:, or resources: at 8-space indent
        injected = False
        for anchor in [
            r'(\n        envFrom:)',
            r'(\n        volumeMounts:)',
            r'(\n        resources:)',
            r'(\n        livenessProbe:)',
            r'(\n        readinessProbe:)',
        ]:
            m = re.search(anchor, content)
            if m:
                insert_pos = m.start(1)
                content = content[:insert_pos] + "\n" + INJECT_BLOCK.rstrip() + content[insert_pos:]
                injected = True
                break
        if not injected:
            print(f"  WARNING: no anchor found for {chart}, skipping")
            continue
        with open(deploy_yaml, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print(f"  [FIXED] {chart}")

print(f"\n{'='*60}")
print(f"Already have AzureServiceBus__ConnectionString: {len(already)}")
print(f"Missing (need patch):                          {len(missing)}")
print(f"Skipped (no deployment.yaml or no env section):{len(skipped)}")
if not FIX and missing:
    print(f"\nRun with --fix to apply. First 20 missing:")
    for c in missing[:20]:
        print(f"  - {c}")
elif FIX:
    print(f"\nPatched {len(missing)} templates.")
