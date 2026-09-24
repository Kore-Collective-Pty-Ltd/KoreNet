#!/usr/bin/env python3
"""
Analyze GitHub Actions workflow failure log
Extract Docker build errors for korenet-api
"""

import sys


def analyze_workflow_log(log_file):
    print("=" * 80)
    print("🔍 ANALYZING WORKFLOW FAILURE LOG")
    print("=" * 80)

    with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    print(f"\nTotal log lines: {len(lines)}")

    korenet_api_start = None
    for i, line in enumerate(lines):
        if (
            "korenet-api" in line
            and "Build Docker Image" in line
            and "Building Docker image" in line
        ):
            korenet_api_start = i
            break

    if korenet_api_start is None:
        print("\n❌ Could not find korenet-api build section")
        return

    print(f"\n✅ Found korenet-api build start at line {korenet_api_start + 1}")
    print(f"\nBuild command line:")
    print(lines[korenet_api_start].strip())

    print("\n" + "=" * 80)
    print("DOCKER BUILD OUTPUT:")
    print("=" * 80)

    error_found = False
    for i in range(korenet_api_start, min(korenet_api_start + 500, len(lines))):
        line = lines[i].strip()

        if any(
            keyword in line.lower()
            for keyword in [
                "error",
                "failed",
                "fatal",
                "cannot",
                "unable",
                "exited with code",
            ]
        ):
            if not error_found:
                print("\n🔴 ERRORS DETECTED:")
                error_found = True
            print(f"Line {i + 1}: {line}")

        if "ERROR" in line or "Error" in line:
            print(f"\n--- Context around line {i + 1} ---")
            for j in range(max(0, i - 2), min(len(lines), i + 3)):
                print(f"  {j + 1}: {lines[j].rstrip()}")

    if not error_found:
        print("\n⚠️  No obvious errors found in first 500 lines of build output")
        print("Searching for exit codes...")

        for i in range(korenet_api_start, min(korenet_api_start + 1000, len(lines))):
            line = lines[i].strip()
            if "exit code" in line.lower() or "return code" in line.lower():
                print(f"Line {i + 1}: {line}")

    print("\n" + "=" * 80)
    print("SEARCHING FOR FINAL BUILD STATUS:")
    print("=" * 80)

    for i in range(korenet_api_start, min(korenet_api_start + 1000, len(lines))):
        line = lines[i].strip()
        if "korenet-api" in line and (
            "DONE" in line or "Error" in line or "Failed" in line
        ):
            print(f"Line {i + 1}: {line}")


if __name__ == "__main__":
    log_file = "/home/ubuntu/full_outputs/workflow_failed_logs_complete.txt"
    analyze_workflow_log(log_file)
