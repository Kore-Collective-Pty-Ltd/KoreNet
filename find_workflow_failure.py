#!/usr/bin/env python3
"""Find the actual workflow failure in korenet-api job"""

with open(
    "/home/ubuntu/full_outputs/workflow_failed_logs_complete.txt",
    "r",
    encoding="utf-8",
    errors="ignore",
) as f:
    lines = f.readlines()

print("Searching for korenet-api job failure...")

failure_lines = []
for i, line in enumerate(lines):
    if "korenet-api" not in line:
        continue

    if "##[warning]" in line:
        continue

    if any(
        word in line
        for word in [
            "##[error]",
            "Error:",
            "ERROR",
            "FAILED",
            "Failed",
            "exit code 1",
            "exited with code 1",
        ]
    ):
        failure_lines.append((i + 1, line.strip()))

if failure_lines:
    print(f"\n🔴 Found {len(failure_lines)} failure indicators:")
    for line_num, line in failure_lines[-30:]:  # Show last 30
        print(f"{line_num}: {line}")
else:
    print("\n⚠️ No explicit failures found. Checking for step cancellations...")

    for i, line in enumerate(lines):
        if "korenet-api" in line and (
            "CANCELED" in line or "SKIPPED" in line or "##[group]" in line
        ):
            print(f"{i+1}: {line.strip()}")
