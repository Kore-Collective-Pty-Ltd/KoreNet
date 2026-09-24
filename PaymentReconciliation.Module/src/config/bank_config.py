"""
Universal Bank Configuration for KoreNet Payment Reconciliation
All banks use the same PACS.008 webhook endpoint with different SWIFT codes
Following Universal Settlement API pattern from universal_settlement_gowthega_galaxy.json
"""

SUPPORTED_BANKS = {
    "fnb": {
        "name": "First National Bank",
        "swift_code": "FIRNZAJJ",
        "country": "ZA",
        "currency": "ZAR",
        "settlement_rail": "SWIFT",
        "jurisdiction": "South Africa",
    },
    "standardbank": {
        "name": "Standard Bank South Africa",
        "swift_code": "SBZAZAJJ",
        "country": "ZA",
        "currency": "ZAR",
        "settlement_rail": "SWIFT",
        "jurisdiction": "South Africa",
    },
    "capitec": {
        "name": "Capitec Bank",
        "swift_code": "CABLZAJJ",
        "country": "ZA",
        "currency": "ZAR",
        "settlement_rail": "SWIFT",
        "jurisdiction": "South Africa",
    },
    "absa": {
        "name": "ABSA Bank",
        "swift_code": "ABSAZAJJ",
        "country": "ZA",
        "currency": "ZAR",
        "settlement_rail": "SWIFT",
        "jurisdiction": "South Africa",
    },
    "nedbank": {
        "name": "Nedbank",
        "swift_code": "NEDSZAJJ",
        "country": "ZA",
        "currency": "ZAR",
        "settlement_rail": "SWIFT",
        "jurisdiction": "South Africa",
    },
    "discovery": {
        "name": "Discovery Bank",
        "swift_code": "DISCZA22",
        "country": "ZA",
        "currency": "ZAR",
        "settlement_rail": "SWIFT",
        "jurisdiction": "South Africa",
    },
    "barclays_suisse": {
        "name": "Barclays Bank Suisse SA",
        "swift_code": "BARCCHZZ",
        "country": "CH",
        "currency": "CHF",
        "settlement_rail": "SWIFT",
        "jurisdiction": "Switzerland",
    },
    "barclays": {
        "name": "Barclays Bank PLC",
        "swift_code": "BARCGB22",
        "country": "GB",
        "currency": "GBP",
        "settlement_rail": "SWIFT",
        "jurisdiction": "United Kingdom",
    },
    "emirates": {
        "name": "Emirates NBD Bank",
        "swift_code": "EBILAEAD",
        "country": "AE",
        "currency": "AED",
        "settlement_rail": "SWIFT",
        "jurisdiction": "United Arab Emirates",
    },
    "hsbc_hk": {
        "name": "HSBC Hong Kong",
        "swift_code": "HSBCHKHHHKH",
        "country": "HK",
        "currency": "HKD",
        "settlement_rail": "SWIFT",
        "jurisdiction": "Hong Kong",
    },
    "jpmorgan": {
        "name": "JP Morgan Chase Bank",
        "swift_code": "CHASUS33",
        "country": "US",
        "currency": "USD",
        "settlement_rail": "SWIFT",
        "jurisdiction": "United States",
    },
    "wellsfargo": {
        "name": "Wells Fargo Bank",
        "swift_code": "WFBIUS6S",
        "country": "US",
        "currency": "USD",
        "settlement_rail": "SWIFT",
        "jurisdiction": "United States",
    },
    "boa": {
        "name": "Bank of America",
        "swift_code": "BOFAUS3N",
        "country": "US",
        "currency": "USD",
        "settlement_rail": "SWIFT",
        "jurisdiction": "United States",
    },
    "citibank": {
        "name": "Citibank N.A.",
        "swift_code": "CITIUS33",
        "country": "US",
        "currency": "USD",
        "settlement_rail": "SWIFT",
        "jurisdiction": "United States",
    },
}

PACS_WEBHOOK_ENDPOINT = "/api/pacs/webhook"
PACS_MESSAGE_TYPE = "pacs.008.001.08"


def get_bank_by_swift(swift_code: str):
    """Get bank configuration by SWIFT code"""
    for bank_id, config in SUPPORTED_BANKS.items():
        if config["swift_code"] == swift_code:
            return {"id": bank_id, **config}
    return None


def get_bank_by_id(bank_id: str):
    """Get bank configuration by bank identifier"""
    if bank_id in SUPPORTED_BANKS:
        return {"id": bank_id, **SUPPORTED_BANKS[bank_id]}
    return None


def get_all_banks():
    """Get list of all supported bank identifiers"""
    return list(SUPPORTED_BANKS.keys())


def get_all_swift_codes():
    """Get list of all supported SWIFT codes"""
    return [config["swift_code"] for config in SUPPORTED_BANKS.values()]
