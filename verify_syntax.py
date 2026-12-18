#!/usr/bin/env python3
import ast
import sys

files_to_check = [
    "test_hamilton_reserve_payment.py",
    "test_validator_coordination.py",
    "test_tyme_card_morrison_integration.py",
    "test_vault_endpoint.py",
]

all_passed = True
for filename in files_to_check:
    try:
        with open(filename, "r") as f:
            ast.parse(f.read())
        print(f"✅ {filename}")
    except SyntaxError as e:
        print(f"❌ {filename}: {e}")
        all_passed = False
    except Exception as e:
        print(f"❌ {filename}: {e}")
        all_passed = False

if all_passed:
    print("\n✅ All syntax fixes verified successfully!")
    sys.exit(0)
else:
    print("\n❌ Some files still have syntax errors")
    sys.exit(1)
