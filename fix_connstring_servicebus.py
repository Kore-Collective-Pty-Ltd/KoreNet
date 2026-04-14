#!/usr/bin/env python3
"""
Add ConnectionStrings__ServiceBus secretKeyRef to all chart deployment templates
that don't already have it.  Inserts it right after the existing
AZURE_SERVICEBUS_CONNECTION_STRING block.
"""

import os
import re
import sys

CHARTS_DIR = r"C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts"
TARGET_VAR  = "ConnectionStrings__ServiceBus"

# The block we'll insert immediately after the AZURE_SERVICEBUS_CONNECTION_STRING block
INSERT_TEMPLATE = """\
        - name: ConnectionStrings__ServiceBus
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: ConnectionStrings__ServiceBus
"""

patched = []
skipped_already = []
skipped_no_anchor = []

for root, dirs, files in os.walk(CHARTS_DIR):
    for fname in files:
        if fname != "deployment.yaml":
            continue
        path = os.path.join(root, fname)
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        # Skip if already patched
        if TARGET_VAR in content:
            skipped_already.append(path)
            continue

        # We need an anchor: the end of the AZURE_SERVICEBUS_CONNECTION_STRING block.
        # Pattern: lines up to and including 'key: azure-servicebus-connection-string'
        # that belong to the AZURE_SERVICEBUS_CONNECTION_STRING secretKeyRef.
        # We insert INSERT_TEMPLATE immediately after that line.
        #
        # Pattern to match:
        #   <indent>- name: AZURE_SERVICEBUS_CONNECTION_STRING\n
        #   <indent>  valueFrom:\n
        #   <indent>    secretKeyRef:\n
        #   <indent>      name: korenet-secrets\n
        #   <indent>      key: azure-servicebus-connection-string\n
        #
        # We capture the whole block and append the new block right after.

        pattern = re.compile(
            r"([ \t]*- name: AZURE_SERVICEBUS_CONNECTION_STRING\n"
            r"[ \t]*valueFrom:\n"
            r"[ \t]*secretKeyRef:\n"
            r"[ \t]*name: korenet-secrets\n"
            r"[ \t]*key: azure-servicebus-connection-string\n)"
        )

        m = pattern.search(content)
        if not m:
            skipped_no_anchor.append(path)
            continue

        # Get the indentation from the anchor block
        # The '- name:' line indentation
        anchor_line = m.group(1).splitlines()[0]
        indent = len(anchor_line) - len(anchor_line.lstrip())
        indent_str = " " * indent

        # Build the insert block with the correct indentation
        insert_block = (
            f"{indent_str}- name: ConnectionStrings__ServiceBus\n"
            f"{indent_str}  valueFrom:\n"
            f"{indent_str}    secretKeyRef:\n"
            f"{indent_str}      name: korenet-secrets\n"
            f"{indent_str}      key: ConnectionStrings__ServiceBus\n"
        )

        new_content = content[:m.end()] + insert_block + content[m.end():]

        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_content)

        patched.append(path)

print(f"\n=== Results ===")
print(f"Patched:             {len(patched)}")
print(f"Skipped (no anchor): {len(skipped_no_anchor)}")
print(f"Skipped (already):   {len(skipped_already)}")

if skipped_no_anchor:
    print("\nFiles WITHOUT anchor (AZURE_SERVICEBUS_CONNECTION_STRING block):")
    for p in skipped_no_anchor:
        print(f"  {p}")

if patched:
    print(f"\nFirst 5 patched files:")
    for p in patched[:5]:
        print(f"  {p}")
