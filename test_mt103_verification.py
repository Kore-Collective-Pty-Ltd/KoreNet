#!/usr/bin/env python3
from execute_25k_eur_payment_bper_stefano import generate_bper_mt103_message


def test_mt103_structure():
    """Test MT103 message structure and required fields"""
    mt103 = generate_bper_mt103_message()

    print("MT103 Message Structure Verification:")
    print("=" * 50)
    print(mt103)
    print("=" * 50)
    print(f"Message length: {len(mt103)} characters")

    print("\nRequired SWIFT fields present:")
    required_fields = [
        ":20:",
        ":23B:",
        ":32A:",
        ":50K:",
        ":52A:",
        ":57A:",
        ":59:",
        ":70:",
        ":71A:",
    ]
    for field in required_fields:
        present = field in mt103
        status = "✅" if present else "❌"
        print(f"  {field} (Transaction Reference): {status} {present}")

    print("\nBPER Bank Details:")
    bper_details = [
        ("BIC BPMOIT22XXX", "BPMOIT22XXX"),
        ("IBAN IT17K0538710703000047263666", "IT17K0538710703000047263666"),
        ("Beneficiary RAVERA STEFANO", "RAVERA STEFANO"),
        ("Barclays BIC BARCGB22", "BARCGB22"),
    ]

    for desc, value in bper_details:
        present = value in mt103
        status = "✅" if present else "❌"
        print(f"  {desc}: {status} {present}")

    return all(field in mt103 for field in required_fields)


if __name__ == "__main__":
    success = test_mt103_structure()
    print(f'\n🎯 MT103 Structure Test: {"PASSED" if success else "FAILED"}')
