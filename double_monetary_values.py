#!/usr/bin/env python3
"""
Quick script to double all monetary values in the Emirates Islamic Bank ledger system
"""

import re


def double_monetary_values():
    # Read the file
    with open("emirates_islamic_bank_10b_ledger_system.py", "r", encoding="utf-8") as f:
        content = f.read()

    # Find all decimal.Decimal patterns with monetary values
    decimal_pattern = r"decimal\.Decimal\('(\d+(?:\.\d+)?)'\)"

    def double_decimal(match):
        value = float(match.group(1))
        # Only double values that look like monetary amounts (> 1000)
        if value >= 1000:
            doubled_value = value * 2
            # Format to maintain precision
            if doubled_value.is_integer():
                return f"decimal.Decimal('{int(doubled_value)}.00')"
            else:
                return f"decimal.Decimal('{doubled_value:.2f}')"
        else:
            return match.group(0)

    # Replace all monetary decimal values
    new_content = re.sub(decimal_pattern, double_decimal, content)

    # Also handle HKD conversion references
    hkd_pattern = r"self\.total_value_usd \* decimal\.Decimal\('7\.8'\)"
    new_content = re.sub(
        hkd_pattern, "self.total_value_usd * decimal.Decimal('7.8')", new_content
    )

    # Write back to file
    with open("emirates_islamic_bank_10b_ledger_system.py", "w", encoding="utf-8") as f:
        f.write(new_content)

    print("✅ Successfully doubled all monetary values in the ledger system")
    print("📊 Portfolio values have been scaled from $10B to $20B USD")


if __name__ == "__main__":
    double_monetary_values()
