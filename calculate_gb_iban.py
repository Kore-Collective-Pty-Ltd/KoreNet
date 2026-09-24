#!/usr/bin/env python3
"""
GB IBAN Calculator for UK Barclays Accounts

Calculates valid GB IBAN with mod-97 checksum for UK bank accounts.
Format: GBkk BARC ssssss aaaaaaaa
Where:
  - kk = check digits (calculated via mod-97)
  - BARC = Barclays bank code
  - ssssss = 6-digit sort code
  - aaaaaaaa = 8-digit account number
"""

def calculate_gb_iban(sort_code: str, account_number: str, bank_code: str = "BARC") -> str:
    """
    Calculate a valid GB IBAN using mod-97 algorithm.
    
    Args:
        sort_code: 6-digit sort code (with or without hyphens)
        account_number: 8-digit account number
        bank_code: 4-letter bank code (default: BARC for Barclays)
    
    Returns:
        Valid GB IBAN with correct check digits
    
    Example:
        >>> calculate_gb_iban("201806", "42622661")
        'GB82BARC20180642622661'
    """
    sort_code_digits = sort_code.replace("-", "").replace(" ", "")
    
    if len(sort_code_digits) != 6 or not sort_code_digits.isdigit():
        raise ValueError(f"Sort code must be 6 digits, got: {sort_code}")
    
    if len(account_number) != 8 or not account_number.isdigit():
        raise ValueError(f"Account number must be 8 digits, got: {account_number}")
    
    if len(bank_code) != 4 or not bank_code.isalpha():
        raise ValueError(f"Bank code must be 4 letters, got: {bank_code}")
    
    bban = bank_code.upper() + sort_code_digits + account_number
    
    provisional_iban = "GB00" + bban
    
    rearranged = bban + "GB00"
    
    numeric_string = ""
    for char in rearranged:
        if char.isalpha():
            numeric_string += str(ord(char.upper()) - ord('A') + 10)
        else:
            numeric_string += char
    
    numeric_value = int(numeric_string)
    remainder = numeric_value % 97
    
    check_digits = 98 - remainder
    
    check_digits_str = str(check_digits).zfill(2)
    
    iban = "GB" + check_digits_str + bban
    
    return iban


def format_iban_display(iban: str) -> str:
    """
    Format IBAN for display with spaces every 4 characters.
    
    Args:
        iban: IBAN string (with or without spaces)
    
    Returns:
        Formatted IBAN with spaces
    
    Example:
        >>> format_iban_display("GB82BARC20180642622661")
        'GB82 BARC 2018 0642 6226 61'
    """
    iban_clean = iban.replace(" ", "")
    
    return " ".join([iban_clean[i:i+4] for i in range(0, len(iban_clean), 4)])


def validate_gb_iban(iban: str) -> bool:
    """
    Validate a GB IBAN checksum.
    
    Args:
        iban: IBAN to validate
    
    Returns:
        True if valid, False otherwise
    """
    try:
        iban_clean = iban.replace(" ", "")
        
        if not iban_clean.startswith("GB") or len(iban_clean) != 22:
            return False
        
        rearranged = iban_clean[4:] + iban_clean[:4]
        
        numeric_string = ""
        for char in rearranged:
            if char.isalpha():
                numeric_string += str(ord(char.upper()) - ord('A') + 10)
            else:
                numeric_string += char
        
        return int(numeric_string) % 97 == 1
    except:
        return False


if __name__ == "__main__":
    import sys
    
    print("=" * 80)
    print("GB IBAN Calculator - Spartan Global Barclays Elite Corporate Account")
    print("=" * 80)
    
    print("\n📋 Previous Account Details:")
    print(f"   Sort Code: 200000 (20-00-00) - Barclays Head Office (placeholder)")
    print(f"   Account Number: 42622661")
    print(f"   IBAN: GB20BARC20000042622661")
    print(f"   Valid: {validate_gb_iban('GB20BARC20000042622661')}")
    
    new_sort_code = "201806"
    account_number = "42622661"
    
    print("\n📋 Updated Account Details:")
    print(f"   Sort Code: {new_sort_code} (20-18-06) - Barclays Churchill Place Corporate Banking")
    print(f"   Account Number: {account_number}")
    
    new_iban = calculate_gb_iban(new_sort_code, account_number)
    print(f"   IBAN: {new_iban}")
    print(f"   IBAN (formatted): {format_iban_display(new_iban)}")
    print(f"   Valid: {validate_gb_iban(new_iban)}")
    
    print("\n✅ Verification:")
    iban_with_hyphens = calculate_gb_iban("20-18-06", account_number)
    print(f"   IBAN (from hyphenated sort code): {iban_with_hyphens}")
    print(f"   Match: {new_iban == iban_with_hyphens}")
    
    print("\n" + "=" * 80)
    print("✅ IBAN calculation complete")
    print("=" * 80)
