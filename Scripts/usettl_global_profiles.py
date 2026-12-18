"""Jurisdiction profiles for USETTL agreements, proposals and engagement letters.

Named statutes appear only where they are well established; elsewhere the text refers to
applicable law generically. Every profile is subject to local counsel review before dispatch.
"""

COUNTRY = {
    "ZA": "South Africa", "US": "United States", "CA": "Canada", "GB": "United Kingdom", "NL": "the Netherlands",
    "DE": "Germany", "EU": "the euro area", "FR": "France", "ES": "Spain", "IT": "Italy", "BE": "Belgium",
    "LU": "Luxembourg", "IE": "Ireland", "AT": "Austria", "PT": "Portugal", "FI": "Finland", "GR": "Greece",
    "CH": "Switzerland", "LI": "Liechtenstein", "SE": "Sweden", "DK": "Denmark", "NO": "Norway", "PL": "Poland",
    "CN": "the People's Republic of China", "HK": "Hong Kong SAR", "UG": "Uganda", "BW": "Botswana",
    "SZ": "Eswatini", "AE": "the United Arab Emirates", "SA": "Saudi Arabia", "QA": "Qatar", "KW": "Kuwait",
    "BH": "Bahrain", "OM": "Oman", "JO": "Jordan", "EG": "Egypt", "JP": "Japan", "AU": "Australia",
    "IN": "India", "ID": "Indonesia", "PH": "the Philippines", "BD": "Bangladesh", "MV": "the Maldives",
    "AG": "Antigua and Barbuda", "KN": "Saint Kitts and Nevis",
}

_GENERIC_REGIMES = "applicable anti-money laundering, counter-terrorist financing, sanctions and data protection laws"

# Pack folder layout: <Region>/<Country name>/<institution>.
REGION = {
    "Africa": ["ZA", "BW", "SZ", "UG", "EG"],
    "North America": ["US", "CA"],
    "Caribbean": ["AG", "KN"],
    "Europe": ["GB", "EU", "AT", "BE", "DK", "FI", "FR", "DE", "GR", "IE", "IT", "LI", "LU", "NL", "NO", "PL", "PT",
               "ES", "SE", "CH"],
    "Middle East": ["AE", "BH", "JO", "KW", "OM", "QA", "SA"],
    "Asia-Pacific": ["AU", "BD", "CN", "HK", "IN", "ID", "JP", "MV", "PH"],
}
REGION_OF = {code: region for region, codes in REGION.items() for code in codes}
REGION_ORDER = list(REGION)

FOLDER_NAME = {
    "ZA": "South Africa", "BW": "Botswana", "SZ": "Eswatini", "UG": "Uganda", "EG": "Egypt",
    "US": "United States", "CA": "Canada", "AG": "Antigua and Barbuda", "KN": "Saint Kitts and Nevis",
    "GB": "United Kingdom", "EU": "European Union (ECB)", "AT": "Austria", "BE": "Belgium", "DK": "Denmark",
    "FI": "Finland", "FR": "France", "DE": "Germany", "GR": "Greece", "IE": "Ireland", "IT": "Italy",
    "LI": "Liechtenstein", "LU": "Luxembourg", "NL": "Netherlands", "NO": "Norway", "PL": "Poland",
    "PT": "Portugal", "ES": "Spain", "SE": "Sweden", "CH": "Switzerland",
    "AE": "United Arab Emirates", "BH": "Bahrain", "JO": "Jordan", "KW": "Kuwait", "OM": "Oman", "QA": "Qatar",
    "SA": "Saudi Arabia", "AU": "Australia", "BD": "Bangladesh", "CN": "China", "HK": "Hong Kong",
    "IN": "India", "ID": "Indonesia", "JP": "Japan", "MV": "Maldives", "PH": "Philippines",
}


def jurisdiction_order(codes):
    """Region order, then country name alphabetically within each region."""
    return sorted(codes, key=lambda c: (REGION_ORDER.index(REGION_OF[c]) if c in REGION_OF else len(REGION_ORDER),
                                        FOLDER_NAME.get(c, c)))
_GENERIC_ESIGN = "applicable law on electronic signatures and transactions"


def _eu(country, forum):
    return {
        "law": f"the laws of {country}",
        "forum": forum,
        "regimes": "national law implementing the EU anti-money laundering directives, EU and national sanctions "
        "measures, and the General Data Protection Regulation",
        "esign": "Regulation (EU) No 910/2014 (eIDAS)",
    }


def _generic(country, forum, regimes=_GENERIC_REGIMES, esign=_GENERIC_ESIGN):
    return {"law": f"the laws of {country}", "forum": forum, "regimes": regimes, "esign": esign}


LAW = {
    "CA": {"law": "the laws of the Province of Ontario and the federal laws of Canada applicable therein",
           "forum": "the courts of the Province of Ontario",
           "regimes": "the Proceeds of Crime (Money Laundering) and Terrorist Financing Act, Canadian sanctions "
                      "legislation and the Personal Information Protection and Electronic Documents Act",
           "esign": "the Electronic Commerce Act, 2000 (Ontario)"},
    "FR": _eu("France", "the courts of Paris"),
    "ES": _eu("Spain", "the courts of Madrid"),
    "IT": _eu("Italy", "the courts of Milan"),
    "BE": _eu("Belgium", "the courts of Brussels"),
    "LU": _eu("the Grand Duchy of Luxembourg", "the courts of Luxembourg City"),
    "IE": _eu("Ireland", "the courts of Ireland"),
    "AT": _eu("Austria", "the competent courts in Vienna"),
    "PT": _eu("Portugal", "the courts of Lisbon"),
    "FI": _eu("Finland", "the Helsinki District Court"),
    "GR": _eu("Greece", "the courts of Athens"),
    "SE": _eu("Sweden", "the Stockholm District Court"),
    "DK": _eu("Denmark", "the Copenhagen City Court"),
    "PL": _eu("Poland", "the common courts competent for Warsaw"),
    "NO": _generic("Norway", "the Oslo District Court",
                   "the Norwegian Money Laundering Act, Norwegian sanctions regulations and the General Data "
                   "Protection Regulation as incorporated into the EEA Agreement",
                   "Regulation (EU) No 910/2014 (eIDAS) as incorporated into the EEA Agreement"),
    "LI": _generic("the Principality of Liechtenstein", "the courts of Vaduz",
                   "the Due Diligence Act (SPG), Liechtenstein sanctions measures and the General Data Protection "
                   "Regulation as incorporated into the EEA Agreement",
                   "Regulation (EU) No 910/2014 (eIDAS) as incorporated into the EEA Agreement"),
    "CH": {"law": "the laws of Switzerland", "forum": "the courts of the City of Zurich",
           "regimes": "the Anti-Money Laundering Act (AMLA), the Embargo Act and the Federal Act on Data Protection",
           "esign": "the Federal Act on Electronic Signatures (ZertES)"},
    "CN": {"law": "the laws of the People's Republic of China",
           "forum": "arbitration administered by the China International Economic and Trade Arbitration Commission "
                    "in Beijing",
           "regimes": "the Anti-Money Laundering Law, the Personal Information Protection Law and the Data "
                      "Security Law of the People's Republic of China",
           "esign": "the Electronic Signature Law of the People's Republic of China"},
    "HK": {"law": "the laws of the Hong Kong Special Administrative Region",
           "forum": "the courts of the Hong Kong Special Administrative Region",
           "regimes": "the Anti-Money Laundering and Counter-Terrorist Financing Ordinance (Cap. 615), applicable "
                      "sanctions measures and the Personal Data (Privacy) Ordinance (Cap. 486)",
           "esign": "the Electronic Transactions Ordinance (Cap. 553)"},
    "UG": {"law": "the laws of the Republic of Uganda",
           "forum": "the High Court of Uganda (Commercial Division), Kampala",
           "regimes": "the Anti-Money Laundering Act 2013, the Data Protection and Privacy Act 2019 and the "
                      "National Payment Systems Act 2020",
           "esign": "the Electronic Signatures Act 2011"},
    "BW": _generic("the Republic of Botswana", "the High Court of Botswana, Gaborone",
                   "the Financial Intelligence Act, applicable sanctions measures and applicable data protection law"),
    "SZ": _generic("the Kingdom of Eswatini", "the High Court of Eswatini"),
    "AE": {"law": "the laws of the Dubai International Financial Centre", "forum": "the DIFC Courts",
           "regimes": "UAE Federal Decree-Law No. 20 of 2018 on Anti-Money Laundering and Combating the Financing "
                      "of Terrorism, applicable sanctions measures and applicable data protection law",
           "esign": _GENERIC_ESIGN},
    "SA": _generic("the Kingdom of Saudi Arabia", "the competent courts of Riyadh",
                   "the Anti-Money Laundering Law, the Personal Data Protection Law and applicable sanctions measures"),
    "QA": _generic("the State of Qatar", "the competent courts of Doha",
                   "Law No. 20 of 2019 on Combating Money Laundering and Terrorism Financing, applicable sanctions "
                   "measures and applicable data protection law"),
    "KW": _generic("the State of Kuwait", "the competent courts of Kuwait"),
    "BH": _generic("the Kingdom of Bahrain", "the competent courts of the Kingdom of Bahrain"),
    "OM": _generic("the Sultanate of Oman", "the competent courts of Muscat"),
    "JO": _generic("the Hashemite Kingdom of Jordan", "the competent courts of Amman"),
    "EG": _generic("the Arab Republic of Egypt", "the competent courts of Cairo"),
    "AU": {"law": "the laws of New South Wales", "forum": "the courts of New South Wales",
           "regimes": "the Anti-Money Laundering and Counter-Terrorism Financing Act 2006 (Cth), Australian "
                      "sanctions laws and the Privacy Act 1988 (Cth)",
           "esign": "the Electronic Transactions Act 1999 (Cth)"},
    "IN": {"law": "the laws of India", "forum": "the courts of Mumbai",
           "regimes": "the Prevention of Money-laundering Act 2002, the Foreign Exchange Management Act 1999 and "
                      "the Digital Personal Data Protection Act 2023",
           "esign": "the Information Technology Act 2000"},
    "ID": _generic("the Republic of Indonesia", "the competent courts of Jakarta"),
    "PH": {"law": "the laws of the Republic of the Philippines", "forum": "the competent courts of Makati City",
           "regimes": "the Anti-Money Laundering Act (Republic Act No. 9160, as amended) and the Data Privacy Act "
                      "of 2012 (Republic Act No. 10173)",
           "esign": "the Electronic Commerce Act of 2000 (Republic Act No. 8792)"},
    "BD": _generic("the People's Republic of Bangladesh", "the competent courts of Dhaka",
                   "the Money Laundering Prevention Act 2012, applicable sanctions measures and applicable data "
                   "protection law"),
    "MV": _generic("the Republic of Maldives", "the competent courts of Malé"),
    "AG": _generic("Antigua and Barbuda", "the High Court of Justice of Antigua and Barbuda"),
    "KN": _generic("Saint Kitts and Nevis", "the High Court of Justice of Saint Christopher and Nevis"),
}

# Central bank engagement-letter metadata. "rtgs" is the large-value settlement system where
# well established; otherwise the letter asks about settlement access generically.
CENTRAL = {
    "bank-of-england": ("Bank of England", "Threadneedle Street, London EC2R 8AH, United Kingdom", "UK banks", "RTGS and CHAPS",
                        "Whether KoreNet's activity requires authorisation or registration with the Prudential Regulation "
                        "Authority or the Financial Conduct Authority, including under the Payment Services Regulations 2017."),
    "pboc": ("The People's Bank of China", "32 Chengfang Street, Xicheng District, Beijing, China", "Chinese banks", "CNAPS and CIPS", None),
    "hkma": ("Hong Kong Monetary Authority", "Two International Finance Centre, 8 Finance Street, Central, Hong Kong", "Hong Kong banks", "CHATS", None),
    "bank-of-uganda": ("Bank of Uganda", "Kampala, Uganda", "Ugandan banks", None,
                       "Licensing requirements under the National Payment Systems Act 2020."),
    "bank-of-botswana": ("Bank of Botswana", "Gaborone, Botswana", "Botswana banks", None, None),
    "central-bank-eswatini": ("Central Bank of Eswatini", "Mbabane, Eswatini", "Eswatini banks", None, None),
    "banque-de-france": ("Banque de France", "Paris, France", "French banks", "TARGET services", None),
    "banco-de-espana": ("Banco de España", "Madrid, Spain", "Spanish banks", "TARGET services", None),
    "banca-d-italia": ("Banca d'Italia", "Rome, Italy", "Italian banks", "TARGET services", None),
    "snb": ("Swiss National Bank", "Zurich, Switzerland", "Swiss banks", "SIC", None),
    "nbb": ("National Bank of Belgium", "Brussels, Belgium", "Belgian banks", "TARGET services", None),
    "bcl": ("Banque centrale du Luxembourg", "Luxembourg", "Luxembourg banks", "TARGET services", None),
    "central-bank-of-ireland": ("Central Bank of Ireland", "Dublin, Ireland", "Irish banks", "TARGET services", None),
    "oenb": ("Oesterreichische Nationalbank", "Vienna, Austria", "Austrian banks", "TARGET services", None),
    "banco-de-portugal": ("Banco de Portugal", "Lisbon, Portugal", "Portuguese banks", "TARGET services", None),
    "bank-of-finland": ("Bank of Finland", "Helsinki, Finland", "Finnish banks", "TARGET services", None),
    "bank-of-greece": ("Bank of Greece", "Athens, Greece", "Greek banks", "TARGET services", None),
    "riksbank": ("Sveriges Riksbank", "Stockholm, Sweden", "Swedish banks", "RIX", None),
    "danmarks-nationalbank": ("Danmarks Nationalbank", "Copenhagen, Denmark", "Danish banks", "Kronos2", None),
    "norges-bank": ("Norges Bank", "Oslo, Norway", "Norwegian banks", "Norges Bank's settlement system (NBO)", None),
    "nbp": ("Narodowy Bank Polski", "Warsaw, Poland", "Polish banks", "SORBNET", None),
    "central-bank-uae": ("Central Bank of the UAE", "Abu Dhabi, United Arab Emirates", "UAE banks", "UAEFTS", None),
    "sama": ("Saudi Central Bank", "Riyadh, Saudi Arabia", "Saudi banks", "SARIE", None),
    "qcb": ("Qatar Central Bank", "Doha, Qatar", "Qatari banks", None, None),
    "cbk": ("Central Bank of Kuwait", "Kuwait City, Kuwait", "Kuwaiti banks", None, None),
    "cbb": ("Central Bank of Bahrain", "Manama, Bahrain", "Bahraini banks", None, None),
    "central-bank-oman": ("Central Bank of Oman", "Muscat, Oman", "Omani banks", None, None),
    "cbj": ("Central Bank of Jordan", "Amman, Jordan", "Jordanian banks", None, None),
    "cbe": ("Central Bank of Egypt", "Cairo, Egypt", "Egyptian banks", None, None),
    "bank-of-canada": ("Bank of Canada", "234 Wellington Street, Ottawa, Ontario K1A 0G9, Canada", "Canadian banks", "Lynx",
                       "Registration and supervisory requirements under the Retail Payment Activities Act."),
    "bangladesh-bank": ("Bangladesh Bank", "Motijheel, Dhaka, Bangladesh", "Bangladeshi banks", None, None),
}


def central_bank_entry(slug):
    name, address, market, rtgs, licensing = CENTRAL[slug]
    matters = [
        ("Licensing and authorisation", licensing or "Whether KoreNet's activity requires a licence, registration or "
                                                    "exemption, and which authority is competent."),
        ("Settlement access", f"Eligibility and process for access to {rtgs}, or the correspondent arrangements "
                              "that apply instead." if rtgs else
                              "Eligibility and process for access to the national settlement system, or the "
                              "correspondent arrangements that apply instead."),
        ("AML and sanctions", "Supervisory expectations for anti-money laundering and sanctions controls applied by "
                              "participating banks to KoreNet-originated messages."),
    ]
    return {"name": name, "to": f"{name}, {address}", "market": market, "matters": matters,
            "packs": "No application has been submitted; we will follow the process the Bank specifies.",
            "enclosures": "Company and ownership documents; description of the KoreNet message and settlement flows."}
