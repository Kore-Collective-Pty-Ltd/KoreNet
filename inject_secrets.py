#!/usr/bin/env python3
"""
Inject ServiceBus + required secret env vars into all 271 Helm deployment.yaml charts.
Inserts a block of secretKeyRef env entries immediately after the ASPNETCORE_URLS line.
"""

import os
import pathlib

CHART_DIR = pathlib.Path(__file__).parent / "Infrastructure" / "helm" / "KoreNet-umbrella" / "charts"

ANCHOR = '              value: "http://+:8080"'

SECRET_BLOCK = """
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
            - name: JWT__SecretKey
              valueFrom:
                secretKeyRef:
                  name: korenet-secrets
                  key: jwt-secret
            - name: DATABASE_CONNECTION_STRING
              valueFrom:
                secretKeyRef:
                  name: korenet-secrets
                  key: database-connection-string
            - name: ENCRYPTION_KEY
              valueFrom:
                secretKeyRef:
                  name: korenet-secrets
                  key: encryption-key
            - name: HMAC_KEY
              valueFrom:
                secretKeyRef:
                  name: korenet-secrets
                  key: UNIVERSAL_LICK_HMAC_KEY"""

ALREADY_DONE_MARKER = "SERVICEBUS_CONNECTION_STRING"

updated = 0
skipped = 0
not_found = 0

for deploy_file in sorted(CHART_DIR.rglob("deployment.yaml")):
    content = deploy_file.read_text(encoding="utf-8")

    # Skip if already injected
    if ALREADY_DONE_MARKER in content:
        skipped += 1
        continue

    if ANCHOR not in content:
        print(f"  [WARN] anchor not found: {deploy_file.relative_to(CHART_DIR)}")
        not_found += 1
        continue

    # Inject the block immediately after the anchor line
    new_content = content.replace(ANCHOR, ANCHOR + SECRET_BLOCK, 1)
    deploy_file.write_text(new_content, encoding="utf-8")
    updated += 1

print(f"\nDone: {updated} updated, {skipped} already done, {not_found} anchor-not-found")
