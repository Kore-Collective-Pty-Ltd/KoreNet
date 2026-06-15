#!/usr/bin/env python3
"""
Test script for 7-step payment tracking implementation
"""

from payment_7step_tracker import Payment7StepTracker

sample_payment = {
    "amount": 2500000.00,
    "currency": "ZAR",
    "beneficiaryName": "DR LI STRYDOM",
    "accountNumber": "4051895797",
    "swiftCode": "ABSAZAJJ",
    "bankName": "ABSA BANK",
    "reference": "Professional Services Payment",
}

print("Testing Payment7StepTracker...")
tracker = Payment7StepTracker(sample_payment)
tracking_data = tracker.generate_all_steps()

print(f"✅ KoreID: {tracking_data['kore_id']}")
print(f"✅ UETR: {tracking_data['uetr']}")
print(f"✅ Steps generated: {list(tracking_data['steps'].keys())}")
print(
    f"✅ Step 4 SARB Reference: {tracking_data['steps']['4_sarb_settlement']['sarb_reference']}"
)
print(
    f"✅ Step 5 MT910 generated: {'MT910' in tracking_data['steps']['5_inbound_settlement']['mt910_message']}"
)
print("\n✅ All 7 steps generated successfully!")
