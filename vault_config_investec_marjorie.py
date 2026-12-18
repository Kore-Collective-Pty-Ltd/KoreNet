#!/usr/bin/env python3
"""
Investec Marjorie Nostro Vault Configuration
============================================
LOCKED IN PERMANENTLY - DO NOT MODIFY WITHOUT AUTHORIZATION

This is the canonical source of truth for the Investec Marjorie Nostro vault
configuration used across all KoreNet payment operations.

SWIFT BIC: IVESZAJJXXX (Investec Bank Limited, South Africa)
Vault ID: INVESTEC-NOSTRO-MARJORIE-20B
"""

# =============================================================================
# LOCKED CONFIGURATION - CANONICAL SOURCE OF TRUTH
# =============================================================================

# Investec Bank Limited SWIFT BIC (11-character format)
INVESTEC_SWIFT_BIC_11 = "IVESZAJJXXX"

# Investec Bank Limited SWIFT BIC (8-character format)
INVESTEC_SWIFT_BIC_8 = "IVESZAJJ"

# Marjorie Investec Nostro Vault Configuration
MARJORIE_INVESTEC_NOSTRO = {
    "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "account_name": "MARJORIE BINGHAM",
    "account_number": "INVESTEC-NOSTRO-MARJORIE-20B",
    "bank_name": "INVESTEC BANK LIMITED",
    "swift_bic": INVESTEC_SWIFT_BIC_11,
    "swift_bic_8": INVESTEC_SWIFT_BIC_8,
    "swift_code": INVESTEC_SWIFT_BIC_8,  # Alias for compatibility
    "branch_code": "580105",
    "nostro_type": "USD_CORRESPONDENT",
    "correspondent_bank": "CITI BANK",
    "correspondent_swift": "CITIUS33",
    "country": "ZA",
    "country_name": "SOUTH AFRICA",
    "city": "JOHANNESBURG",
    "entity_name": "KORE COLLECTIVE PTY LTD",
    "registration_number": "2020/118214/07",
}

# Escrow Account Configuration (preserved during vault operations)
INVESTEC_ESCROW_ACCOUNT = {
    "account_number": "50023258486",
    "swift_bic": INVESTEC_SWIFT_BIC_11,
    "currency": "ZAR",
    "purpose": "ZAR Operations Escrow",
    "preserved": True,  # Do not release during vault sync operations
}

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_investec_swift_bic(format_11_char: bool = True) -> str:
    """
    Get the canonical Investec SWIFT BIC code.
    
    Args:
        format_11_char: If True, returns 11-character BIC (IVESZAJJXXX)
                       If False, returns 8-character BIC (IVESZAJJ)
    
    Returns:
        The canonical Investec SWIFT BIC code
    """
    return INVESTEC_SWIFT_BIC_11 if format_11_char else INVESTEC_SWIFT_BIC_8


def get_marjorie_vault_config() -> dict:
    """
    Get the complete Marjorie Investec Nostro vault configuration.
    
    Returns:
        Dictionary containing all vault configuration parameters
    """
    return MARJORIE_INVESTEC_NOSTRO.copy()


def get_investec_escrow_config() -> dict:
    """
    Get the Investec escrow account configuration.
    
    Returns:
        Dictionary containing escrow account parameters
    """
    return INVESTEC_ESCROW_ACCOUNT.copy()


# =============================================================================
# CONFIGURATION LOCK VERIFICATION
# =============================================================================

def verify_config_integrity() -> bool:
    """
    Verify that the configuration has not been tampered with.
    
    Returns:
        True if configuration is valid, raises ValueError otherwise
    """
    if INVESTEC_SWIFT_BIC_11 != "IVESZAJJXXX":
        raise ValueError("CRITICAL: Investec SWIFT BIC has been modified!")
    
    if MARJORIE_INVESTEC_NOSTRO["swift_bic"] != INVESTEC_SWIFT_BIC_11:
        raise ValueError("CRITICAL: Vault SWIFT BIC mismatch detected!")
    
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("INVESTEC MARJORIE NOSTRO VAULT CONFIGURATION")
    print("=" * 60)
    print(f"SWIFT BIC (11-char): {INVESTEC_SWIFT_BIC_11}")
    print(f"SWIFT BIC (8-char):  {INVESTEC_SWIFT_BIC_8}")
    print(f"Vault ID:            {MARJORIE_INVESTEC_NOSTRO['vault_id']}")
    print(f"Bank Name:           {MARJORIE_INVESTEC_NOSTRO['bank_name']}")
    print(f"Account Name:        {MARJORIE_INVESTEC_NOSTRO['account_name']}")
    print(f"Entity:              {MARJORIE_INVESTEC_NOSTRO['entity_name']}")
    print(f"Registration:        {MARJORIE_INVESTEC_NOSTRO['registration_number']}")
    print("=" * 60)
    print("STATUS: LOCKED IN PERMANENTLY")
    verify_config_integrity()
    print("INTEGRITY: VERIFIED")
