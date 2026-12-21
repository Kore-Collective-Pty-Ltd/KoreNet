#!/usr/bin/env python3
import datetime
from datetime import timezone


def generate_hamilton_reserve_us_mt103():
    """Generate Hamilton Reserve US transaction with IRVTUS3N SWIFT code"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:US{date_str}{time_str}
:23B:CRED
:32A:{date_str}USD150000000.00
:50K:/hamilton-reserve-us-vault
KORE COLLECTIVE PTY LTD
SIGNATORY: BRYAN WAYNE MAIDEN
US INSTITUTIONAL OPERATIONS
NEW YORK US
:52A:IRVTUS3N
:59:/US1234567890123456
KORE COLLECTIVE PTY LTD
SIGNATORY: BRYAN WAYNE MAIDEN
INSTITUTIONAL ACCOUNT
NEW YORK US
:70:HAMILTON RESERVE US TRANSFER
INSTITUTIONAL VAULT OPERATIONS
150M USD PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/US INSTITUTIONAL TRANSFER
/REF/HAMILTON RESERVE US
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_barclays_uk_reserve_mt103():
    """Generate Barclays UK 10B GBP reserve vault transaction"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:UK{date_str}{time_str}
:23B:CRED
:32A:{date_str}GBP10000000000.00
:50K:/barclays-plc-reserve-vault
BARCLAYS PLC
UK RESERVE OPERATIONS
LONDON GB
:52A:BARCGB22
:59:/GB29BARC20031234567890
BARCLAYS PLC
RESERVE ACCOUNT
LONDON GB
:70:BARCLAYS UK RESERVE TRANSFER
INSTITUTIONAL VAULT OPERATIONS
10B GBP RESERVE PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/UK RESERVE TRANSFER
/REF/BARCLAYS RESERVE UK
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_barclays_uk_perpetual_mt103():
    """Generate Barclays UK 100B GBP perpetual sovereign vault transaction"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:UK{date_str}{time_str}
:23B:CRED
:32A:{date_str}GBP100000000000.00
:50K:/barclays-plc-perpetual-sovereign-vault
BARCLAYS PLC
UK PERPETUAL SOVEREIGN OPERATIONS
LONDON GB
:52A:BARCGB22
:59:/GB29BARC20031234567890
BARCLAYS PLC
PERPETUAL SOVEREIGN ACCOUNT
LONDON GB
:70:BARCLAYS UK PERPETUAL SOVEREIGN TRANSFER
INSTITUTIONAL VAULT OPERATIONS
100B GBP PERPETUAL PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/UK PERPETUAL SOVEREIGN TRANSFER
/REF/BARCLAYS PERPETUAL UK
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_abn_amro_netherlands_mt103():
    """Generate ABN AMRO Netherlands 10M EUR to EM SWART transaction"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:NL{date_str}{time_str}
:23B:CRED
:32A:{date_str}EUR10000000.00
:50K:/abn-amro-netherlands-vault
ABN AMRO BANK N.V.
NETHERLANDS INSTITUTIONAL OPERATIONS
AMSTERDAM NL
:52A:ABNANL2A
:59:/NL71ABNA0136213278
EM SWART
ABN AMRO NETHERLANDS
AMSTERDAM NL
:70:ABN AMRO NETHERLANDS TRANSFER
INSTITUTIONAL VAULT OPERATIONS
10M EUR PAYMENT TO EM SWART
:71A:BEN
:72:/ACC/VALIDATED
/INS/NETHERLANDS INSTITUTIONAL TRANSFER
/REF/ABN AMRO NETHERLANDS
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_dubai_nbd_emirates_mt103():
    """Generate Dubai NBD Emirates transaction with AED currency"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:AE{date_str}{time_str}
:23B:CRED
:32A:{date_str}AED15000000000.00
:50K:/dubai-nbd-emirates-reserve-vault
DUBAI NBD EMIRATES
UAE RESERVE OPERATIONS
DUBAI AE
:52A:NBDAEADXXX
:59:/AE123456789012345678
DUBAI NBD EMIRATES
INSTITUTIONAL ACCOUNT
DUBAI AE
:70:DUBAI NBD EMIRATES TRANSFER
INSTITUTIONAL VAULT OPERATIONS
15B AED RESERVE PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/UAE RESERVE TRANSFER
/REF/DUBAI NBD EMIRATES
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_sohar_bank_oman_mt103():
    """Generate Sohar Bank Oman transaction with OMR currency"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:OM{date_str}{time_str}
:23B:CRED
:32A:{date_str}OMR8000000000.00
:50K:/sohar-bank-oman-reserve-vault
SOHAR INTERNATIONAL BANK
OMAN RESERVE OPERATIONS
MUSCAT OM
:52A:SOHAROMRX
:59:/OM123456789012345678
SOHAR INTERNATIONAL BANK
INSTITUTIONAL ACCOUNT
MUSCAT OM
:70:SOHAR BANK OMAN TRANSFER
INSTITUTIONAL VAULT OPERATIONS
8B OMR RESERVE PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/OMAN RESERVE TRANSFER
/REF/SOHAR BANK OMAN
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_uba_ghana_mt103():
    """Generate UBA Ghana transaction with USD currency"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:GH{date_str}{time_str}
:23B:CRED
:32A:{date_str}USD5000000000.00
:50K:/uba-ghana-institutional-vault
UBA GHANA
GHANA INSTITUTIONAL OPERATIONS
ACCRA GH
:52A:UBAGHGHXXX
:59:/01122198602261
UBA GHANA
INSTITUTIONAL ACCOUNT
ACCRA GH
:70:UBA GHANA TRANSFER
INSTITUTIONAL VAULT OPERATIONS
5B USD PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/GHANA INSTITUTIONAL TRANSFER
/REF/UBA GHANA
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_ecobank_ghana_mt103():
    """Generate Ecobank Ghana transaction with USD currency"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:GH{date_str}{time_str}
:23B:CRED
:32A:{date_str}USD5000000000.00
:50K:/ecobank-ghana-institutional-vault
ECOBANK GHANA
GHANA INSTITUTIONAL OPERATIONS
ACCRA GH
:52A:ECOCZGHAXXX
:59:/2441000323545
ECOBANK GHANA
INSTITUTIONAL ACCOUNT
ACCRA GH
:70:ECOBANK GHANA TRANSFER
INSTITUTIONAL VAULT OPERATIONS
5B USD PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/GHANA INSTITUTIONAL TRANSFER
/REF/ECOBANK GHANA
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_hsbc_uk_500b_dissolution_mt103():
    """Generate HSBC UK 500B EUR vault dissolution"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:UK{date_str}{time_str}
:23B:CRED
:32A:{date_str}EUR500000000000.00
:50K:/hsbc-uk-500b-dissolution-vault
HSBC UK BANK PLC
UK DISSOLUTION OPERATIONS
LONDON GB
:52A:MIDLGB22XXX
:59:/GB28MIDL40051539048574
HSBC UK BANK PLC
DISSOLUTION ACCOUNT
LONDON GB
:70:HSBC UK 500B EUR DISSOLUTION
INSTITUTIONAL VAULT DISSOLUTION
500B EUR DISSOLUTION PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/UK DISSOLUTION TRANSFER
/REF/HSBC UK 500B DISSOLUTION
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_hsbc_uk_600b_dissolution_mt103():
    """Generate HSBC UK 600B EUR vault dissolution"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:UK{date_str}{time_str}
:23B:CRED
:32A:{date_str}EUR600000000000.00
:50K:/hsbc-uk-600b-dissolution-vault
HSBC UK BANK PLC
UK DISSOLUTION OPERATIONS
LONDON GB
:52A:HBUKGB4BXXX
:59:/GB52HSUK40123870067784
HSBC UK BANK PLC
DISSOLUTION ACCOUNT
LONDON GB
:70:HSBC UK 600B EUR DISSOLUTION
INSTITUTIONAL VAULT DISSOLUTION
600B EUR DISSOLUTION PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/UK DISSOLUTION TRANSFER
/REF/HSBC UK 600B DISSOLUTION
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def generate_philippines_central_bank_mt103():
    """Generate Philippines Central Bank transaction with PHP currency"""
    now = datetime.datetime.now(timezone.utc)
    date_str = now.strftime("%y%m%d")
    time_str = now.strftime("%H%M%S")

    mt103_message = f""":20:PH{date_str}{time_str}
:23B:CRED
:32A:{date_str}PHP25000000000.00
:50K:/philippines-central-bank-reserve-vault
BANGKO SENTRAL NG PILIPINAS
PHILIPPINES CENTRAL BANK OPERATIONS
MANILA PH
:52A:BSPBPHMMXXX
:59:/PH123456789012345678
BANGKO SENTRAL NG PILIPINAS
CENTRAL BANK ACCOUNT
MANILA PH
:70:PHILIPPINES CENTRAL BANK TRANSFER
INSTITUTIONAL VAULT OPERATIONS
25B PHP RESERVE PAYMENT
:71A:BEN
:72:/ACC/VALIDATED
/INS/PHILIPPINES CENTRAL BANK TRANSFER
/REF/PHILIPPINES CENTRAL BANK
/ACK/REQUEST ACKNOWLEDGMENT"""

    return mt103_message


def main():
    print("🌍 INTERNATIONAL BANKS MT103 GENERATION")
    print("=" * 60)

    print("\n🇺🇸 HAMILTON RESERVE US MT103:")
    print(generate_hamilton_reserve_us_mt103())

    print("\n🇬🇧 BARCLAYS UK RESERVE MT103:")
    print(generate_barclays_uk_reserve_mt103())

    print("\n🇬🇧 BARCLAYS UK PERPETUAL SOVEREIGN MT103:")
    print(generate_barclays_uk_perpetual_mt103())

    print("\n🇳🇱 ABN AMRO NETHERLANDS MT103:")
    print(generate_abn_amro_netherlands_mt103())

    print("\n🇦🇪 DUBAI NBD EMIRATES MT103:")
    print(generate_dubai_nbd_emirates_mt103())

    print("\n🇴🇲 SOHAR BANK OMAN MT103:")
    print(generate_sohar_bank_oman_mt103())

    print("\n🇬🇭 UBA GHANA MT103:")
    print(generate_uba_ghana_mt103())

    print("\n🇬🇭 ECOBANK GHANA MT103:")
    print(generate_ecobank_ghana_mt103())

    print("\n🇬🇧 HSBC UK 500B DISSOLUTION MT103:")
    print(generate_hsbc_uk_500b_dissolution_mt103())

    print("\n🇬🇧 HSBC UK 600B DISSOLUTION MT103:")
    print(generate_hsbc_uk_600b_dissolution_mt103())

    print("\n🇵🇭 PHILIPPINES CENTRAL BANK MT103:")
    print(generate_philippines_central_bank_mt103())

    print(
        "\n✅ All international bank MT103 messages generated with acknowledgment requests"
    )


if __name__ == "__main__":
    main()
