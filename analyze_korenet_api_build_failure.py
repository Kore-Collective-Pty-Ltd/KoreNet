#!/usr/bin/env python3
"""
Analyze korenet-api Docker build failure logs
Extract compilation errors and build failures
"""

import re

log_file = "/tmp/korenet_api_build_failure_18407947996.txt"

print("=" * 80)
print("🔍 ANALYZING KORENET-API BUILD FAILURE")
print("=" * 80)

with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
    lines = f.readlines()

print(f"\nTotal log lines: {len(lines)}")

build_start = None
for i, line in enumerate(lines):
    if "Building Docker image" in line and "korenet-api" in line:
        build_start = i
        break

if build_start:
    print(f"\n✅ Found Docker build start at line {build_start + 1}")
else:
    print("\n⚠️  Could not find Docker build start, searching entire log...")
    build_start = 0

print("\n" + "=" * 80)
print("COMPILATION ERRORS:")
print("=" * 80)

error_patterns = [
    r"error CS\d+:",
    r"Error:",
    r"ERROR:",
    r"\[ERROR\]",
    r"Build FAILED",
    r"exited with code",
    r"The command.*failed",
]

errors_found = []
for i in range(build_start, len(lines)):
    line = lines[i]

    for pattern in error_patterns:
        if re.search(pattern, line, re.IGNORECASE):
            errors_found.append((i + 1, line.strip()))
            break

if errors_found:
    print(f"\n🔴 Found {len(errors_found)} error lines:")

    current_group = []
    for line_num, line_text in errors_found[-100:]:  # Show last 100 errors
        if not current_group or line_num - current_group[-1][0] <= 3:
            current_group.append((line_num, line_text))
        else:
            for ln, lt in current_group:
                print(f"{ln}: {lt}")
            print()
            current_group = [(line_num, line_text)]

    for ln, lt in current_group:
        print(f"{ln}: {lt}")
else:
    print("\n⚠️  No standard error patterns found")

print("\n" + "=" * 80)
print("C# COMPILATION DETAILS:")
print("=" * 80)

cs_errors = []
for i in range(build_start, len(lines)):
    if "error CS" in lines[i]:
        start = max(0, i - 3)
        end = min(len(lines), i + 4)
        context = "".join(lines[start:end])
        cs_errors.append((i + 1, context))

if cs_errors:
    print(f"\n🔴 Found {len(cs_errors)} C# compilation error(s):\n")
    for line_num, context in cs_errors[-5:]:  # Show last 5
        print(f"--- Error at line {line_num} ---")
        print(context)
        print()
else:
    print("\n✅ No C# compilation errors found")

print("\n" + "=" * 80)
print("DOCKER BUILD STATUS:")
print("=" * 80)

for i in range(build_start, len(lines)):
    line = lines[i]
    if any(keyword in line for keyword in ["Step ", "RUN dotnet", "COPY ", "FROM "]):
        if any(err in line.lower() for err in ["error", "failed"]):
            print(f"{i + 1}: {line.strip()}")

print("\n" + "=" * 80)
print("ANALYSIS COMPLETE")
print("=" * 80)
