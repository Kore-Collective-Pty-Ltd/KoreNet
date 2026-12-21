"""
Second-pass script: inject AzureServiceBus__ConnectionString (double underscore)
into all deployment templates still missing it, by anchoring on the existing
AZURE_SERVICEBUS_CONNECTION_STRING block and detecting its indent dynamically.

This handles both indent styles:
  Style A (8-space container level, env vars at 10-space):
      '          - name: AZURE_SERVICEBUS_CONNECTION_STRING'
  Style B (10-space container level, env vars at 12-space):
      '            - name: AZURE_SERVICEBUS_CONNECTION_STRING'

Usage:
  python fix_aspnetcore_servicebus_key_pass2.py          # dry-run (no changes)
  python fix_aspnetcore_servicebus_key_pass2.py --fix    # apply changes
"""
import os, re, sys

CHARTS_DIR = r"C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
FIX = "--fix" in sys.argv

TARGET_KEY   = "AzureServiceBus__ConnectionString"
TRIGGER_KEY  = "AZURE_SERVICEBUS_CONNECTION_STRING"

# Matches the full AZURE_SERVICEBUS_CONNECTION_STRING list-item block.
# Group 1 = leading spaces before '- name:' (used to determine indent level).
# Group 2 = last 'key:' line including trailing newline (end of the block).
BLOCK_RE = re.compile(
    r'([ \t]+)- name: AZURE_SERVICEBUS_CONNECTION_STRING\n'
    r'[ \t]+valueFrom:\n'
    r'[ \t]+secretKeyRef:\n'
    r'[ \t]+name: [^\n]+\n'
    r'([ \t]+key: [^\n]+\n)'
)

def build_inject(indent: str) -> str:
    """Build AzureServiceBus__ConnectionString YAML list item at the given indent level."""
    # YAML list item: indent + '- name: ...'
    # sub-keys: indent + '  valueFrom:' etc.
    return (
        f"{indent}- name: {TARGET_KEY}\n"
        f"{indent}  valueFrom:\n"
        f"{indent}    secretKeyRef:\n"
        f"{indent}      name: korenet-secrets\n"
        f"{indent}      key: azure-servicebus-connection-string\n"
    )

already   = []
patched   = []
no_trigger= []
no_match  = []
no_env    = []
skipped   = []

for chart in sorted(os.listdir(CHARTS_DIR)):
    tpl_dir     = os.path.join(CHARTS_DIR, chart, "templates")
    deploy_yaml = os.path.join(tpl_dir, "deployment.yaml")

    if not os.path.isfile(deploy_yaml):
        skipped.append(chart)
        continue

    with open(deploy_yaml, "r", encoding="utf-8") as f:
        content = f.read()

    # Already fixed — nothing to do
    if TARGET_KEY in content:
        already.append(chart)
        continue

    # No env section at all — not a .NET service we need to patch
    if "env:" not in content and "envFrom:" not in content:
        no_env.append(chart)
        continue

    # No AZURE_SERVICEBUS_CONNECTION_STRING — can't use this anchor
    if TRIGGER_KEY not in content:
        no_trigger.append(chart)
        continue

    m = BLOCK_RE.search(content)
    if not m:
        no_match.append(chart)
        print(f"  WARNING: pattern not matched for '{chart}' — manual check needed")
        continue

    indent     = m.group(1)   # spaces before '- name: AZURE_...'
    block_end  = m.end()      # position right after the last 'key: ...\n' line
    inject_str = build_inject(indent)

    if FIX:
        new_content = content[:block_end] + inject_str + content[block_end:]
        with open(deploy_yaml, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_content)
        patched.append(chart)
        print(f"  [FIXED] {chart}  (indent={len(indent)}sp)")
    else:
        patched.append(chart)  # count as "would patch"
        print(f"  [DRY-RUN] {chart}  (indent={len(indent)}sp, inject after line ending with '...connection-string')")

print(f"\n{'='*60}")
print(f"Already have {TARGET_KEY}: {len(already)}")
print(f"Would/did patch:                               {len(patched)}")
print(f"Skipped (no deployment.yaml):                  {len(skipped)}")
print(f"Skipped (no env section):                      {len(no_env)}")
print(f"Skipped (no {TRIGGER_KEY}):  {len(no_trigger)}")
print(f"Pattern not matched (ERROR — check manually):  {len(no_match)}")

if no_match:
    print("\nCharts with pattern-not-matched:")
    for c in no_match:
        print(f"  - {c}")

if no_trigger:
    print(f"\nCharts with env but no {TRIGGER_KEY}:")
    for c in no_trigger:
        print(f"  - {c}")

if not FIX and patched:
    print(f"\nRun with --fix to apply patches.")
elif FIX:
    print(f"\nActually patched: {len(patched)} templates.")
