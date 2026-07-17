#!/usr/bin/env python3
import datetime
from datetime import timezone


def generate_corrected_capitec_mt103():
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:FT{date_str}{time_str}
:23B:CRED
:32A:{date_str}ZAR15000000.00
:50K:/capitec-sovereign-vault
CAPITEC BANK LIMITED
SOVEREIGN VAULT OPERATIONS
STELLENBOSCH ZA
:52A:CABLZAJJ
:59:/1560706447
BW MAIDEN
CAPITEC BANK LIMITED
STELLENBOSCH ZA
:70:SOVEREIGN VAULT TRANSFER
KORE COLLECTIVE TO BW MAIDEN
15M ZAR PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/EFT TRANSFER - CAPITEC
/BANK/CAPITEC BANK LIMITED
/BRANCH/250655
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


print("CORRECTED CAPITEC 15M MT103:")
print(generate_corrected_capitec_mt103())
