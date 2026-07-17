#!/usr/bin/env python3
import time

# Global optimizer stub
# Replace with real metrics + cost + latency signals

regions = ["eastus", "southafricanorth", "northcentralus", "southcentralus", "westcentralus"]

print("=== GLOBAL OPTIMIZER START ===")

idx = 0
while True:
    region = regions[idx % len(regions)]
    idx += 1

    print(f"Evaluating region: {region}")
    print("Decision: shift heavy workloads toward larger clusters where capacity is higher")

    time.sleep(10)
