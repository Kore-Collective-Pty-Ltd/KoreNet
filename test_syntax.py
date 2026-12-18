#!/usr/bin/env python3

import sys
import importlib.util


def test_script_syntax(script_path):
    """Test if a Python script has valid syntax"""
    try:
        spec = importlib.util.spec_from_file_location("test_module", script_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        print(f"✅ {script_path} - Syntax is valid")
        return True
    except Exception as e:
        print(f"❌ {script_path} - Syntax error: {str(e)}")
        return False


if __name__ == "__main__":
    scripts = [
        "create_50m_usdt_escrow_marjorie_bingham_investec.py",
        "execute_usdt_trc20_transfers_binance.py",
    ]

    all_valid = True
    for script in scripts:
        if not test_script_syntax(script):
            all_valid = False

    if all_valid:
        print("\n✅ All scripts have valid syntax")
        sys.exit(0)
    else:
        print("\n❌ Some scripts have syntax errors")
        sys.exit(1)
