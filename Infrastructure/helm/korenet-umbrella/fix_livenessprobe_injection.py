"""
Fix AzureServiceBus__ConnectionString injected inside livenessProbe block.
Moves the entry to BEFORE livenessProbe at the correct container-child indent.
"""
import re
import sys

# Matches the misplaced block: livenessProbe + toYaml line + wrongly-injected env entry
WRONG_RE = re.compile(
    r'([ \t]+)(livenessProbe:\n'
    r'[ \t]+\{\{- toYaml \.Values\.livenessProbe[^\n]*\}\}\n)'
    r'([ \t]+- name: AzureServiceBus__ConnectionString\n'
    r'[ \t]+valueFrom:\n'
    r'[ \t]+secretKeyRef:\n'
    r'[ \t]+name: korenet-secrets\n'
    r'[ \t]+key: azure-servicebus-connection-string\n)'
)

CHARTS = [
    "charts/globalmesh/templates/deployment.yaml",
    "charts/hummingbird/templates/deployment.yaml",
    "charts/inspectorgadget/templates/deployment.yaml",
    "charts/korecard/templates/deployment.yaml",
    "charts/korechain-api/templates/deployment.yaml",
    "charts/korechain-listener/templates/deployment.yaml",
    "charts/korenation/templates/deployment.yaml",
    "charts/korevault-credit-reconciliation/templates/deployment.yaml",
    "charts/korevault-ledger/templates/deployment.yaml",
    "charts/licksovereign/templates/deployment.yaml",
    "charts/one-korenet/templates/deployment.yaml",
    "charts/quantum-handshake/templates/deployment.yaml",
    "charts/reconciliation-cron/templates/deployment.yaml",
    "charts/watchdog/templates/deployment.yaml",
]

dry_run = "--fix" not in sys.argv
fixed = 0

for path in CHARTS:
    with open(path, "r", encoding="utf-8") as f:
        original = f.read()

    m = WRONG_RE.search(original)
    if not m:
        print(f"[SKIP]  {path} — pattern not found")
        continue

    container_indent = m.group(1)   # indent of livenessProbe: line (e.g. 8 spaces)
    inner_indent = container_indent + "  "  # env var entries are container_indent + 2

    # Build corrected entry at container_indent level
    correct_entry = (
        f"{container_indent}- name: AzureServiceBus__ConnectionString\n"
        f"{inner_indent}valueFrom:\n"
        f"{inner_indent}  secretKeyRef:\n"
        f"{inner_indent}    name: korenet-secrets\n"
        f"{inner_indent}    key: azure-servicebus-connection-string\n"
    )

    # New block: correct entry BEFORE livenessProbe, liveness restored without injected entry
    replacement = correct_entry + m.group(1) + m.group(2)
    patched = WRONG_RE.sub(replacement, original)

    if patched == original:
        print(f"[NOCHANGE] {path}")
        continue

    action = "FIX" if not dry_run else "DRY"
    print(f"[{action}]  {path}")
    if not dry_run:
        with open(path, "w", encoding="utf-8") as f:
            f.write(patched)
        fixed += 1

if dry_run:
    print("\nDry-run complete. Re-run with --fix to apply.")
else:
    print(f"\nFixed: {fixed} files.")
