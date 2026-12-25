import hashlib
import html
import json
import os
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zipfile import ZipFile

import yaml
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = r"C:\Code\kn\KoreNet"
OUTDIR = os.path.join(ROOT, "deliverables", "usettl_statements")
PDFTOTEXT = r"C:\Program Files\Git\mingw64\bin\pdftotext.exe"
NOT_EV = "NOT EVIDENCED"

GOLD = colors.HexColor("#8A6D1F")
GOLD2 = colors.HexColor("#8A6D1F")
PALE_GOLD = colors.HexColor("#FFF8E6")
INK = colors.HexColor("#1A1A1A")
NAVY = colors.HexColor("#1A1A1A")
MUTED = colors.HexColor("#5C5546")
RULE = colors.HexColor("#555555")
TABLE_HEAD = colors.HexColor("#F0EAD6")
POSITIVE = colors.HexColor("#0A5C0A")

for _name, _path in [
    ("Georgia", r"C:\Windows\Fonts\georgia.ttf"),
    ("Georgia-Bold", r"C:\Windows\Fonts\georgiab.ttf"),
    ("TimesNewRoman", r"C:\Windows\Fonts\times.ttf"),
    ("TimesNewRoman-Bold", r"C:\Windows\Fonts\timesbd.ttf"),
    ("Consolas", r"C:\Windows\Fonts\consola.ttf"),
]:
    try:
        if os.path.exists(_path):
            pdfmetrics.registerFont(TTFont(_name, _path))
    except Exception:
        pass
CREST = os.path.join(
    ROOT, "assets", "branding", "derivatives", "korenation-crest-clean-256.png"
)
SEAL = os.path.join(
    ROOT, "assets", "branding", "derivatives", "korenation-seal-clean-512.jpg"
)
WORDMARK = os.path.join(
    ROOT, "assets", "branding", "derivatives", "korenation-royal-wordmark-256.png"
)

TARGETS = [
    {
        "slug": "african-bank",
        "name": "African Bank Limited",
        "bics": ["AFRCZAJJ"],
        "aliases": ["african bank", "african_bank", "african-bank"],
        "edgeDirs": [
            r"bank_edge_docs_all\AFRICA\South Africa (ZA)\African Bank Limited (AFRICAN_BANK)",
            r"bank_edge_docs_all\AFRICA\South Africa (ZA)\African Bank Limited (AFRCZAJJ)",
        ],
    },
    {
        "slug": "jpmorgan",
        "name": "JPMorgan Chase Bank, N.A.",
        "bics": ["CHASUS33"],
        "aliases": ["jpmorgan", "j.p. morgan", "jp morgan", "jpmorgan chase", "chas"],
        "edgeDirs": [
            r"bank_edge_docs_all\AMERICAS\United States (US)\JPMorgan Chase Bank, N.A. (JPMORGAN)"
        ],
    },
    {
        "slug": "citibank",
        "name": "Citibank, N.A.",
        "bics": ["CITIUS33"],
        "aliases": ["citibank", "citi"],
        "edgeDirs": [
            r"bank_edge_docs_all\AMERICAS\United States (US)\Citibank, N.A. (CITIBANK_NY)"
        ],
    },
    {
        "slug": "barclays",
        "name": "Barclays Bank PLC",
        "bics": ["BARCGB22", "BUKBGB22"],
        "aliases": ["barclays", "barcgb22", "bukbgb22"],
        "edgeDirs": [
            r"bank_edge_docs_all\EUROPE\United Kingdom (GB)\Barclays Bank PLC (BARCLAYS)"
        ],
    },
    {
        "slug": "hsbc-uk",
        "name": "HSBC UK Bank plc",
        "bics": ["HBUKGB4B"],
        "aliases": ["hsbc-uk", "hsbc uk", "hbukgb4b"],
        "edgeDirs": [
            r"bank_edge_docs_all\EUROPE\United Kingdom (GB)\HSBC UK Bank PLC (HSBC_UK)"
        ],
    },
    {
        "slug": "hsbc",
        "name": "HSBC",
        "bics": ["MIDLGB22"],
        "aliases": ["hsbc", "midlgb22"],
        "edgeDirs": [],
    },
    {
        "slug": "rabobank",
        "name": "Cooperatieve Rabobank U.A.",
        "bics": ["RABONL2U"],
        "aliases": ["rabobank", "rabo"],
        "edgeDirs": [
            r"bank_edge_docs_all\EUROPE\Netherlands (NL)\Cooperatieve Rabobank U.A. (RABOBANK)"
        ],
    },
    {
        "slug": "revolut",
        "name": "Revolut Ltd",
        "bics": ["REVOGB21", "REVOGB2L", "REVOGB23", "REVONL22"],
        "aliases": ["revolut", "revogb21", "revogb22", "revonl22"],
        "edgeDirs": [
            r"bank_edge_docs_all\EUROPE\United Kingdom (GB)\Revolut Ltd (REVOLUT)"
        ],
    },
    {
        "slug": "ing",
        "name": "ING Bank N.V.",
        "bics": ["INGBNL2A"],
        "aliases": ["ing bank", "ingbnl2a", "ing"],
        "edgeDirs": [r"bank_edge_docs_all\EUROPE\Netherlands (NL)\ING Bank N.V. (ING)"],
    },
    {
        "slug": "abn-amro",
        "name": "ABN AMRO Bank N.V.",
        "bics": ["ABNANL2A"],
        "aliases": ["abn amro", "abnamro", "abn-amro", "abnanl2a"],
        "edgeDirs": [
            r"bank_edge_docs_all\EUROPE\Netherlands (NL)\ABN AMRO Bank N.V. (ABN_AMRO)"
        ],
    },
    {
        "slug": "de-nederlandse-bank",
        "name": "De Nederlandsche Bank",
        "bics": ["FLORNL2A"],
        "aliases": [
            "de nederlandse bank",
            "de-nederlandse-bank",
            "de nederlandsche",
            "flornl2a",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "wise",
        "name": "Wise Payments Limited",
        "bics": ["TRWIGB2L", "TRWIGB22"],
        "aliases": ["wise", "trwigb2l", "trwigb22"],
        "edgeDirs": [
            r"bank_edge_docs_all\EUROPE\United Kingdom (GB)\Wise Payments Limited (WISE)"
        ],
    },
    {
        "slug": "deutsche-bank",
        "name": "Deutsche Bank AG",
        "bics": ["DEUTDEFF", "DEUTDEDB"],
        "aliases": [
            "deutsche bank",
            "deutsche-bank",
            "deutschebank",
            "deutdeff",
            "deutdedb",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "ecb",
        "name": "European Central Bank",
        "bics": ["ECBFDEFF"],
        "aliases": ["european central bank", "ecb", "ecbffeff", "ecbffdeff"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-japan",
        "name": "Bank of Japan",
        "bics": ["BOJPJPJT"],
        "aliases": ["bank of japan", "boj", "bojpjpjt"],
        "edgeDirs": [],
    },
    {
        "slug": "deutsche-bundesbank",
        "name": "Deutsche Bundesbank",
        "bics": ["MARKDEFF"],
        "aliases": ["deutsche bundesbank", "bundesbank", "markdeff"],
        "edgeDirs": [],
    },
    {
        "slug": "wells-fargo",
        "name": "Wells Fargo Bank, N.A.",
        "bics": ["WFBIUS6S"],
        "aliases": ["wells fargo", "wells-fargo", "wfbius6s"],
        "edgeDirs": [],
    },
    {
        "slug": "sarb",
        "name": "South African Reserve Bank",
        "bics": ["SARBZAJH", "SARBZAJP"],
        "aliases": ["south african reserve bank", "sarb"],
        "edgeDirs": [],
    },
    {
        "slug": "standard-bank",
        "name": "Standard Bank of South Africa Limited",
        "bics": ["SBZAZAJJ"],
        "aliases": [
            "standard bank of south africa",
            "standard bank",
            "standard-bank",
            "sbzazajj",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "absa",
        "name": "Absa Bank Limited",
        "bics": ["ABSAZAJJ"],
        "aliases": ["absa bank", "absa", "absazajj"],
        "edgeDirs": [],
    },
    {
        "slug": "fnb",
        "name": "First National Bank",
        "bics": ["FIRNZAJJ"],
        "aliases": ["first national bank", "fnb", "firnzajj"],
        "edgeDirs": [],
    },
    {
        "slug": "capitec",
        "name": "Capitec Bank Limited",
        "bics": ["CABLZAJJ"],
        "aliases": ["capitec bank", "capitec", "cablzajj"],
        "edgeDirs": [],
    },
    {
        "slug": "capitec-business",
        "name": "Capitec Business Bank",
        "bics": ["CABLZAJJ"],
        "aliases": ["capitec business bank", "capitec business", "capitec-business"],
        "edgeDirs": [],
    },
    {
        "slug": "nedbank",
        "name": "Nedbank Limited",
        "bics": ["NEDSZAJJ"],
        "aliases": ["nedbank", "nedszajj"],
        "edgeDirs": [],
    },
    {
        "slug": "investec",
        "name": "Investec Bank Limited",
        "bics": ["IVESZAJJ"],
        "aliases": ["investec", "iveszajj"],
        "edgeDirs": [],
    },
    {
        "slug": "smbc",
        "name": "Sumitomo Mitsui Banking Corporation",
        "bics": ["SMBCJPJT"],
        "aliases": ["sumitomo mitsui banking corporation", "smbc", "smbcjpjt"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-america",
        "name": "Bank of America, N.A.",
        "bics": ["BOFAUS3N"],
        "aliases": ["bank of america", "bank-of-america", "bofaus3n"],
        "edgeDirs": [],
    },
    {
        "slug": "us-bank",
        "name": "U.S. Bank National Association",
        "bics": ["USBKUS44"],
        "aliases": [
            "us bank",
            "u.s. bank",
            "u.s. bank national association",
            "usbank",
            "u.s. bancorp",
            "us bancorp",
            "usbkus44",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "truist",
        "name": "Truist Bank",
        "bics": ["BRBTUS33"],
        "aliases": ["truist", "truist financial", "trusus33", "brbtus33"],
        "edgeDirs": [],
    },
    {
        "slug": "stanbic-uganda",
        "name": "Stanbic Bank Uganda Limited",
        "bics": ["SBICUGKX"],
        "aliases": [
            "stanbic bank uganda",
            "stanbic uganda",
            "stanbic-uganda",
            "sbicugkx",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "absa-uganda",
        "name": "Absa Bank Uganda Limited",
        "bics": ["BARCUGKX"],
        "aliases": ["absa bank uganda", "absa uganda", "absa-uganda", "barcugkx"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-uganda",
        "name": "Bank of Uganda",
        "bics": ["UGBAUGKA"],
        "aliases": ["bank of uganda", "bank-of-uganda", "ugbaugka"],
        "edgeDirs": [],
    },
    {
        "slug": "central-bank-nigeria",
        "name": "Central Bank of Nigeria",
        "bics": ["CBNINGLA", "CBNINGLG"],
        "aliases": [
            "central bank of nigeria",
            "nigerian central bank",
            "cbningla",
            "cbninglg",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "uba-nigeria",
        "name": "United Bank for Africa Nigeria",
        "bics": ["UNAFNGLA"],
        "aliases": ["united bank for africa", "uba nigeria", "uba", "unafngca"],
        "edgeDirs": [],
    },
    {
        "slug": "access-bank-nigeria",
        "name": "Access Bank Nigeria",
        "bics": ["ABNGNGLA"],
        "aliases": ["access bank nigeria", "access nigeria", "abngngla"],
        "edgeDirs": [],
    },
    {
        "slug": "eswatini-bank",
        "name": "Eswatini Development and Savings Bank",
        "bics": ["SDSBSZMB"],
        "aliases": [
            "eswatini development and savings bank",
            "eswatini bank",
            "sdsbszmb",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "standard-bank-eswatini",
        "name": "Standard Bank Eswatini Limited",
        "bics": ["SBICSZMX"],
        "aliases": ["standard bank eswatini", "standard-bank-eswatini", "sbicszmx"],
        "edgeDirs": [],
    },
    {
        "slug": "central-bank-eswatini",
        "name": "Central Bank of Eswatini",
        "bics": ["SWAZSZMB"],
        "aliases": ["central bank of eswatini", "central eswatini bank", "swazszmb"],
        "edgeDirs": [],
    },
    {
        "slug": "emirates-islamic",
        "name": "Emirates Islamic Bank",
        "bics": ["MEBLAEAD"],
        "aliases": ["emirates islamic", "emirates-islamic", "meblaead", "maboraed"],
        "edgeDirs": [],
    },
    {
        "slug": "emirates-nbd",
        "name": "Emirates NBD",
        "bics": ["EBILAEAD"],
        "aliases": ["emirates nbd", "emirates-nbd", "ebilaead"],
        "edgeDirs": [],
    },
    {
        "slug": "adcb",
        "name": "Abu Dhabi Commercial Bank",
        "bics": ["ADCBAEAA"],
        "aliases": [
            "abu dhabi commercial bank",
            "abu dhabi commercial",
            "adcb",
            "adcbaeaa",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "fab",
        "name": "First Abu Dhabi Bank PJSC",
        "bics": ["NBADAEAA", "NBADOMAS"],
        "aliases": [
            "first abu dhabi",
            "first abu dhabi bank",
            "first abu dhabi bank pjsc",
            "fab",
            "nbad",
            "nbad aeaa",
            "nbadaeaa",
            "nbadomas",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "dubai-islamic",
        "name": "Dubai Islamic Bank",
        "bics": ["DUIBAEAD"],
        "aliases": ["dubai islamic bank", "dubai islamic", "dubai-islamic", "duibaead"],
        "edgeDirs": [],
    },
    {
        "slug": "banco-reservo",
        "name": "Banco Reservo",
        "bics": [],
        "aliases": ["banco reservo", "banco freservo", "banco-reservo"],
        "edgeDirs": [],
    },
    {
        "slug": "abu-dhabi-commercial-bank-pjsc",
        "name": "Abu Dhabi Commercial Bank PJSC",
        "bics": ["ADCBAEAA"],
        "aliases": [
            "abu-dhabi-commercial-bank-pjsc",
            "abu dhabi commercial bank pjsc",
            "adcbaeaa",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "acb",
        "name": "ACB — owner-named sovereign institution (details pending)",
        "bics": ["ACBZZXXX"],
        "aliases": [
            "acb",
            "acbzzxxx",
            "acb — owner-named sovereign institution (details pending)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "afra-aid",
        "name": "AFRA-AID — owner-named sovereign institution (details pending)",
        "bics": ["AFRAIDZX"],
        "aliases": [
            "afra-aid",
            "afra aid",
            "afraidzx",
            "afra-aid — owner-named sovereign institution (details pending)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "afra",
        "name": "AFRA — owner-named sovereign institution (details pending)",
        "bics": ["AFRAZZXX"],
        "aliases": [
            "afra",
            "afrazzxx",
            "afra — owner-named sovereign institution (details pending)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "anz",
        "name": "Australia and New Zealand Banking Group",
        "bics": ["ANZBAU3M"],
        "aliases": ["anz", "anzbau3m", "australia and new zealand banking group"],
        "edgeDirs": [],
    },
    {
        "slug": "bancaja-cvalesvv",
        "name": "Caja de Ahorros de Valencia, Castellon y Alicante (BANCAJA)",
        "bics": ["CVALESVVXXX"],
        "aliases": [
            "bancaja-cvalesvv",
            "bancaja cvalesvv",
            "cvalesvvxxx",
            "caja de ahorros de valencia, castellon y alicante (bancaja)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "banco-central-brasil",
        "name": "Banco Central do Brasil",
        "bics": ["BCBRBRDF"],
        "aliases": [
            "banco-central-brasil",
            "banco central brasil",
            "bcbrbrdf",
            "banco central do brasil",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-canada",
        "name": "Bank of Canada",
        "bics": ["BCANCATT"],
        "aliases": ["bank-of-canada", "bank of canada", "bcancatt"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-china",
        "name": "Bank of China Limited",
        "bics": ["BKCHCNBJ"],
        "aliases": [
            "bank-of-china",
            "bank of china",
            "bkchcnbj",
            "bank of china limited",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-england",
        "name": "Bank of England",
        "bics": ["BKENGB2L"],
        "aliases": ["bank-of-england", "bank of england", "bkengb2l"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-ghana",
        "name": "Bank of Ghana",
        "bics": ["BAGHGHAC"],
        "aliases": ["bank-of-ghana", "bank of ghana", "baghghac"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-korea",
        "name": "Bank of Korea",
        "bics": ["BOKRKRSE"],
        "aliases": ["bank-of-korea", "bank of korea", "bokrkrse"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-of-mexico",
        "name": "Banco de Mexico",
        "bics": ["BDEMMXMM"],
        "aliases": ["bank-of-mexico", "bank of mexico", "bdemmxmm", "banco de mexico"],
        "edgeDirs": [],
    },
    {
        "slug": "bank-zero",
        "name": "Bank Zero Mutual Bank",
        "bics": ["ZERMZAJJ"],
        "aliases": ["bank-zero", "bank zero", "zermzajj", "bank zero mutual bank"],
        "edgeDirs": [],
    },
    {
        "slug": "bankservafrica",
        "name": "BankservAfrica (Pty) Ltd",
        "bics": ["BKSVZAJJ"],
        "aliases": ["bankservafrica", "bksvzajj", "bankservafrica (pty) ltd"],
        "edgeDirs": [],
    },
    {
        "slug": "bbva",
        "name": "Banco Bilbao Vizcaya Argentaria, S.A.",
        "bics": ["BBVAESMM"],
        "aliases": ["bbva", "bbvaesmm", "banco bilbao vizcaya argentaria, s.a."],
        "edgeDirs": [],
    },
    {
        "slug": "bnp-paribas",
        "name": "BNP Paribas SA",
        "bics": ["BNPAFRPP"],
        "aliases": ["bnp-paribas", "bnp paribas", "bnpafrpp", "bnp paribas sa"],
        "edgeDirs": [],
    },
    {
        "slug": "bny-mellon",
        "name": "The Bank of New York Mellon",
        "bics": ["IRVTUS3N"],
        "aliases": [
            "bny-mellon",
            "bny mellon",
            "irvtus3n",
            "the bank of new york mellon",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "boj",
        "name": "Bank of Japan",
        "bics": ["BOJPJPJT"],
        "aliases": ["boj", "bojpjpjt", "bank of japan"],
        "edgeDirs": [],
    },
    {
        "slug": "cbe-eswatini",
        "name": "Central Bank of Eswatini",
        "bics": ["SWAZSZMB"],
        "aliases": [
            "cbe-eswatini",
            "cbe eswatini",
            "swazszmb",
            "central bank of eswatini",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "cbe-ethiopia",
        "name": "Commercial Bank of Ethiopia",
        "bics": ["CBETETAA"],
        "aliases": [
            "cbe-ethiopia",
            "cbe ethiopia",
            "cbetetaa",
            "commercial bank of ethiopia",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "central-bank-kenya",
        "name": "Central Bank of Kenya",
        "bics": ["CBKEKENX"],
        "aliases": [
            "central-bank-kenya",
            "central bank kenya",
            "cbkekenx",
            "central bank of kenya",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "central-bank-uae",
        "name": "Central Bank of the UAE",
        "bics": ["CBAUAEAA"],
        "aliases": [
            "central-bank-uae",
            "central bank uae",
            "cbauaeaa",
            "central bank of the uae",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "charles-schwab",
        "name": "Charles Schwab & Co., Inc.",
        "bics": ["CSCHUS6S"],
        "aliases": [
            "charles-schwab",
            "charles schwab",
            "cschus6s",
            "charles schwab & co., inc.",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "clearstream",
        "name": "Clearstream Banking SA",
        "bics": ["CEDELULL"],
        "aliases": ["clearstream", "cedelull", "clearstream banking sa"],
        "edgeDirs": [],
    },
    {
        "slug": "commonwealth",
        "name": "Commonwealth Bank of Australia",
        "bics": ["CTBAAU2S"],
        "aliases": ["commonwealth", "ctbaau2s", "commonwealth bank of australia"],
        "edgeDirs": [],
    },
    {
        "slug": "credit-suisse",
        "name": "Credit Suisse Group AG",
        "bics": ["CRESCHZZ"],
        "aliases": [
            "credit-suisse",
            "credit suisse",
            "creschzz",
            "credit suisse group ag",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "csrb",
        "name": "CSRB — owner-named sovereign institution (details pending)",
        "bics": ["CSRBZZXX"],
        "aliases": [
            "csrb",
            "csrbzzxx",
            "csrb — owner-named sovereign institution (details pending)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "dbs",
        "name": "DBS Bank Ltd",
        "bics": ["DBSSSGSG"],
        "aliases": ["dbs", "dbsssgsg", "dbs bank ltd"],
        "edgeDirs": [],
    },
    {
        "slug": "dubai-islamic-bank-pjsc",
        "name": "Dubai Islamic Bank PJSC",
        "bics": ["DUIBAEAD"],
        "aliases": ["dubai-islamic-bank-pjsc", "dubai islamic bank pjsc", "duibaead"],
        "edgeDirs": [],
    },
    {
        "slug": "emirates-islamic-bank-pjsc",
        "name": "Emirates Islamic Bank PJSC",
        "bics": ["MEBLAEAD"],
        "aliases": [
            "emirates-islamic-bank-pjsc",
            "emirates islamic bank pjsc",
            "meblaead",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "emirates-nbd-bank-pjsc",
        "name": "Emirates NBD Bank PJSC",
        "bics": ["EBILAEAD"],
        "aliases": ["emirates-nbd-bank-pjsc", "emirates nbd bank pjsc", "ebilaead"],
        "edgeDirs": [],
    },
    {
        "slug": "euroclear",
        "name": "Euroclear Bank SA/NV",
        "bics": ["MGTCBEBE"],
        "aliases": ["euroclear", "mgtcbebe", "euroclear bank sa/nv"],
        "edgeDirs": [],
    },
    {
        "slug": "european-central-bank",
        "name": "European Central Bank",
        "bics": ["ECBFDEFF"],
        "aliases": ["european-central-bank", "european central bank", "ecbfdeff"],
        "edgeDirs": [],
    },
    {
        "slug": "federal-reserve-ny",
        "name": "Federal Reserve Bank of New York",
        "bics": ["FRNYUS33"],
        "aliases": [
            "federal-reserve-ny",
            "federal reserve ny",
            "frnyus33",
            "federal reserve bank of new york",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "first-abu-dhabi-bank-pjsc",
        "name": "First Abu Dhabi Bank PJSC",
        "bics": ["NBADAEAA"],
        "aliases": [
            "first-abu-dhabi-bank-pjsc",
            "first abu dhabi bank pjsc",
            "nbadaeaa",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "goldman-sachs",
        "name": "Goldman Sachs Group, Inc.",
        "bics": ["GOLDUS33"],
        "aliases": [
            "goldman-sachs",
            "goldman sachs",
            "goldus33",
            "goldman sachs group, inc.",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "hkma",
        "name": "Hong Kong Monetary Authority",
        "bics": ["HKMAHKHH"],
        "aliases": ["hkma", "hkmahkhh", "hong kong monetary authority"],
        "edgeDirs": [],
    },
    {
        "slug": "hsbc-germany",
        "name": "HSBC Trinkaus & Burkhardt GmbH",
        "bics": ["TUBDDEDD"],
        "aliases": [
            "hsbc-germany",
            "hsbc germany",
            "tubddedd",
            "hsbc trinkaus & burkhardt gmbh",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "icbc",
        "name": "Industrial and Commercial Bank of China",
        "bics": ["ICBKCNBJ"],
        "aliases": ["icbc", "icbkcnbj", "industrial and commercial bank of china"],
        "edgeDirs": [],
    },
    {
        "slug": "kraken-exchange",
        "name": "Kraken Digital Asset Exchange",
        "bics": ["KRKNUS33"],
        "aliases": [
            "kraken-exchange",
            "kraken exchange",
            "krknus33",
            "kraken digital asset exchange",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "lloyds",
        "name": "Lloyds Bank PLC",
        "bics": ["LOYDGB2L"],
        "aliases": ["lloyds", "loydgb2l", "lloyds bank plc"],
        "edgeDirs": [],
    },
    {
        "slug": "mashreq",
        "name": "Mashreq Bank PJSC",
        "bics": ["BOMLAEAD"],
        "aliases": ["mashreq", "bomlaead", "mashreq bank pjsc"],
        "edgeDirs": [],
    },
    {
        "slug": "mizuho",
        "name": "Mizuho Financial Group, Inc.",
        "bics": ["MHCBJPJT"],
        "aliases": ["mizuho", "mhcbjpjt", "mizuho financial group, inc."],
        "edgeDirs": [],
    },
    {
        "slug": "monetary-authority-singapore",
        "name": "Monetary Authority of Singapore",
        "bics": ["MASGSGSG"],
        "aliases": [
            "monetary-authority-singapore",
            "monetary authority singapore",
            "masgsgsg",
            "monetary authority of singapore",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "morgan-stanley",
        "name": "Morgan Stanley Bank, N.A.",
        "bics": ["MSNYUS33"],
        "aliases": [
            "morgan-stanley",
            "morgan stanley",
            "msnyus33",
            "morgan stanley bank, n.a.",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "mufg",
        "name": "Mitsubishi UFJ Financial Group",
        "bics": ["BOTKJPJT"],
        "aliases": ["mufg", "botkjpjt", "mitsubishi ufj financial group"],
        "edgeDirs": [],
    },
    {
        "slug": "navy-federal-cu",
        "name": "Navy Federal Credit Union",
        "bics": ["NFCUUS33"],
        "aliases": [
            "navy-federal-cu",
            "navy federal cu",
            "nfcuus33",
            "navy federal credit union",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "nbk",
        "name": "National Bank of Kuwait S.A.K.P.",
        "bics": ["NBOKKWKW"],
        "aliases": ["nbk", "nbokkwkw", "national bank of kuwait s.a.k.p."],
        "edgeDirs": [],
    },
    {
        "slug": "northern-trust",
        "name": "The Northern Trust Company",
        "bics": ["CNORUS44"],
        "aliases": [
            "northern-trust",
            "northern trust",
            "cnorus44",
            "the northern trust company",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "pentagon-federal-cu",
        "name": "Pentagon Federal Credit Union",
        "bics": ["PENFUS33"],
        "aliases": [
            "pentagon-federal-cu",
            "pentagon federal cu",
            "penfus33",
            "pentagon federal credit union",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "peoples-bank-china",
        "name": "Peoples Bank of China",
        "bics": ["PBOCCNBJ"],
        "aliases": [
            "peoples-bank-china",
            "peoples bank china",
            "pboccnbj",
            "peoples bank of china",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "qnb",
        "name": "Qatar National Bank (Q.P.S.C.)",
        "bics": ["QNBAQAQA"],
        "aliases": ["qnb", "qnbaqaqa", "qatar national bank (q.p.s.c.)"],
        "edgeDirs": [],
    },
    {
        "slug": "rbc",
        "name": "Royal Bank of Canada",
        "bics": ["ROYCCAT2"],
        "aliases": ["rbc", "royccat2", "royal bank of canada"],
        "edgeDirs": [],
    },
    {
        "slug": "reserve-bank-australia",
        "name": "Reserve Bank of Australia",
        "bics": ["RSBKAU2S"],
        "aliases": [
            "reserve-bank-australia",
            "reserve bank australia",
            "rsbkau2s",
            "reserve bank of australia",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "reserve-bank-india",
        "name": "Reserve Bank of India",
        "bics": ["RBISINBB"],
        "aliases": [
            "reserve-bank-india",
            "reserve bank india",
            "rbisinbb",
            "reserve bank of india",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "santander",
        "name": "Banco Santander S.A.",
        "bics": ["BSCHESMM"],
        "aliases": ["santander", "bschesmm", "banco santander s.a."],
        "edgeDirs": [],
    },
    {
        "slug": "saudi-central-bank",
        "name": "Saudi Central Bank",
        "bics": ["SAMASARI"],
        "aliases": ["saudi-central-bank", "saudi central bank", "samasari"],
        "edgeDirs": [],
    },
    {
        "slug": "sbs-eswatini",
        "name": "SBS Bank Eswatini (formerly Swaziland Building Society)",
        "bics": ["SBSWSZMB"],
        "aliases": [
            "sbs-eswatini",
            "sbs eswatini",
            "sbswszmb",
            "sbs bank eswatini (formerly swaziland building society)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "sdsbszmb-swazi-bank",
        "name": "Eswatini Development and Savings Bank (Swazi Bank)",
        "bics": ["SDSBSZMB"],
        "aliases": [
            "sdsbszmb-swazi-bank",
            "sdsbszmb swazi bank",
            "sdsbszmb",
            "eswatini development and savings bank (swazi bank)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "singapore-gulf-bank",
        "name": "Singapore Gulf Bank B.S.C.",
        "bics": ["SGBDBHB2XXX"],
        "aliases": [
            "singapore-gulf-bank",
            "singapore gulf bank",
            "sgbdbhb2xxx",
            "singapore gulf bank b.s.c.",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "societe-generale",
        "name": "Societe Generale S.A.",
        "bics": ["SOGEFRPP"],
        "aliases": [
            "societe-generale",
            "societe generale",
            "sogefrpp",
            "societe generale s.a.",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "south-african-reserve-bank",
        "name": "South African Reserve Bank",
        "bics": ["SARBZAJP"],
        "aliases": [
            "south-african-reserve-bank",
            "south african reserve bank",
            "sarbzajp",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "standard-chartered",
        "name": "Standard Chartered PLC",
        "bics": ["SCBLGB2L"],
        "aliases": [
            "standard-chartered",
            "standard chartered",
            "scblgb2l",
            "standard chartered plc",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "state-employees-cu",
        "name": "State Employees Credit Union",
        "bics": ["SECUUS33"],
        "aliases": [
            "state-employees-cu",
            "state employees cu",
            "secuus33",
            "state employees credit union",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "state-street",
        "name": "State Street Bank and Trust Company",
        "bics": ["SBOSUS33"],
        "aliases": [
            "state-street",
            "state street",
            "sbosus33",
            "state street bank and trust company",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "swiss-national-bank",
        "name": "Swiss National Bank",
        "bics": ["SNBZCHZZ"],
        "aliases": ["swiss-national-bank", "swiss national bank", "snbzchzz"],
        "edgeDirs": [],
    },
    {
        "slug": "td-bank",
        "name": "Toronto-Dominion Bank",
        "bics": ["TDOMCATT"],
        "aliases": ["td-bank", "td bank", "tdomcatt", "toronto-dominion bank"],
        "edgeDirs": [],
    },
    {
        "slug": "tyme-bank",
        "name": "TymeBank Limited",
        "bics": ["CBZAZAJJ"],
        "aliases": ["tyme-bank", "tyme bank", "cbzazajj", "tymebank limited"],
        "edgeDirs": [],
    },
    {
        "slug": "ubs",
        "name": "UBS Group AG",
        "bics": ["UBSWCHZH"],
        "aliases": ["ubs", "ubswchzh", "ubs group ag"],
        "edgeDirs": [],
    },
    {
        "slug": "unicredit",
        "name": "UniCredit S.p.A.",
        "bics": ["UNCRITMM"],
        "aliases": ["unicredit", "uncritmm", "unicredit s.p.a."],
        "edgeDirs": [],
    },
    {
        "slug": "vale",
        "name": "Vale — owner-named institution (details pending owner)",
        "bics": ["VALEZZXX"],
        "aliases": [
            "vale",
            "valezzxx",
            "vale — owner-named institution (details pending owner)",
        ],
        "edgeDirs": [],
    },
    {
        "slug": "zurich-kantonalbank",
        "name": "Zuercher Kantonalbank",
        "bics": ["ZKBKCHZZ"],
        "aliases": [
            "zurich-kantonalbank",
            "zurich kantonalbank",
            "zkbkchzz",
            "zuercher kantonalbank",
        ],
        "edgeDirs": [],
    },
]

EDGE_DIR_OVERRIDES = {
    "sarb": [
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJ2)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJ4)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJ6)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJ7)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJ8)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJ9)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJH)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJP)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJS)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SARBZAJT)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SRCRZAJ1)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\South African Reserve Bank (SRROZAJ1)",
    ],
    "standard-bank": [
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\Standard Bank of South Africa Limited (STANDARD_BANK)"
    ],
    "absa": [
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\Absa Bank Limited (ABSA)",
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\Absa Bank Limited (ABSAZAJJ)",
    ],
    "fnb": [r"bank_edge_docs_all\AFRICA\South Africa (ZA)\First National Bank (FNB)"],
    "capitec": [
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\Capitec Bank Limited (CAPITEC)"
    ],
    "capitec-business": [
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\Capitec Business Bank (CAPITEC_BUSINESS)"
    ],
    "nedbank": [
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\Nedbank Limited (NEDBANK)"
    ],
    "investec": [
        r"bank_edge_docs_all\AFRICA\South Africa (ZA)\Investec Bank Limited (INVESTEC)"
    ],
    "smbc": [
        r"bank_edge_docs_all\ASIA\Japan (JP)\Sumitomo Mitsui Banking Corporation (SMBCJPJT)"
    ],
    "bank-of-japan": [r"bank_edge_docs_all\ASIA\Japan (JP)\Bank Of Japan (BOJPJPJT)"],
    "bank-of-america": [
        r"bank_edge_docs_all\AMERICAS\United States (US)\Bank of America, N.A. (BANK_OF_AMERICA)"
    ],
    "truist": [
        r"bank_edge_docs_all\AMERICAS\United States (US)\Truist Financial (TRUIST)"
    ],
    "wells-fargo": [
        r"bank_edge_docs_all\AMERICAS\United States (US)\Wells Fargo Bank, N.A. (WELLS_FARGO)"
    ],
    "stanbic-uganda": [
        r"bank_edge_docs_all\AFRICA\Uganda (UG)\Stanbic Bank Uganda Limited (STANBIC_UGANDA)"
    ],
    "absa-uganda": [
        r"bank_edge_docs_all\AFRICA\Uganda (UG)\Absa Bank Uganda Limited (ABSA_UGANDA)",
        r"bank_edge_docs_all\AFRICA\Uganda (UG)\Absa Bank Uganda Limited (BARCUGKX)",
    ],
    "bank-of-uganda": [
        r"bank_edge_docs_all\AFRICA\Uganda (UG)\Bank of Uganda (BANK_OF_UGANDA)",
        r"bank_edge_docs_all\AFRICA\Uganda (UG)\Bank Of Uganda (UGBAUGKA)",
    ],
    "central-bank-nigeria": [
        r"bank_edge_docs_all\AFRICA\Nigeria (NG)\Central Bank Of Nigeria,Abuja (CBNINGLA)",
        r"bank_edge_docs_all\AFRICA\Nigeria (NG)\Central Bank Of Nigeria,Abuja (CBNINGLG)",
    ],
    "eswatini-bank": [
        r"bank_edge_docs_all\AFRICA\Eswatini (SZ)\Eswatini Development And Savings Bank (SDSBSZMB)"
    ],
    "standard-bank-eswatini": [
        r"bank_edge_docs_all\AFRICA\Eswatini (SZ)\Standard Bank Eswatini Limited (SBICSZMX)",
        r"bank_edge_docs_all\AFRICA\Eswatini (SZ)\Standard Bank Eswatini Limited (STANDARD_BANK_ESWATINI)",
    ],
    "central-bank-eswatini": [
        r"bank_edge_docs_all\AFRICA\Eswatini (SZ)\Central Bank of Eswatini (CENTRAL_BANK_ESWATINI)",
        r"bank_edge_docs_all\AFRICA\Eswatini (SZ)\Central Bank Of Eswatini (SWAZSZMB)",
    ],
    "ecb": [r"bank_edge_docs_all\EUROPE\Germany (DE)\European Central Bank (ECBFDEFF)"],
    "adcb": [
        r"bank_edge_docs_all\MIDDLE_EAST\United Arab Emirates (AE)\Abu Dhabi Commercial Bank (ADCBAEAA)"
    ],
}


PAIRING_SLUG_ALIASES = {
    "bank-of-japan": ["boj"],
    "standard-bank": ["standardbank"],
    "deutsche-bundesbank": ["bundesbank"],
    "deutsche-bank": ["deutsche-bank-deutdeff"],
    "us-bank": ["usbank", "us-bancorp", "usbancorp"],
    "fab": ["first-abu-dhabi", "first-abu-dhabi-bank", "nbad"],
}

VAULT_CODE_ALIASES = {
    "african-bank": ["AFRC", "AFRICAN"],
    "jpmorgan": ["CHAS", "JPMC"],
    "citibank": ["CITI"],
    "barclays": ["BARC", "BUKB"],
    "hsbc-uk": ["HBUK", "HSBC"],
    "hsbc": ["MIDL", "HSBC"],
    "rabobank": ["RABO"],
    "revolut": ["REVO"],
    "ing": ["INGB", "ING"],
    "abn-amro": ["ABNA", "ABN"],
    "de-nederlandse-bank": ["FLOR", "DNB"],
    "wise": ["TRWI", "WISE"],
    "deutsche-bank": ["DEUT", "DB"],
    "ecb": ["ECBF", "ECB"],
    "bank-of-japan": ["BOJP", "BOJ"],
    "deutsche-bundesbank": ["MARK", "BUNDESBANK"],
    "wells-fargo": ["WFBI", "WELLS"],
    "sarb": ["SARB"],
    "standard-bank": ["SBZA", "STANDARD", "STANDBANK"],
    "absa": ["ABSA"],
    "fnb": ["FIRN", "FNB"],
    "capitec": ["CABL", "CAPITEC"],
    "capitec-business": ["CABL", "CAPITEC"],
    "nedbank": ["NEDS", "NEDBANK"],
    "investec": ["IVES", "INVESTEC"],
    "smbc": ["SMBC"],
    "bank-of-america": ["BOFA"],
    "us-bank": ["USBK", "USBANK"],
    "truist": ["BRBT", "TRUIST"],
    "stanbic-uganda": ["SBIC", "STANBIC"],
    "absa-uganda": ["BARC", "ABSA"],
    "bank-of-uganda": ["UGBA"],
    "central-bank-nigeria": ["CBNI", "CBN"],
    "uba-nigeria": ["UNAF", "UBA"],
    "access-bank-nigeria": ["ABNG", "ACCESS"],
    "eswatini-bank": ["SDSB", "ESWATINI"],
    "standard-bank-eswatini": ["SBIC", "STANDARD"],
    "central-bank-eswatini": ["SWAZ", "ESWATINI"],
    "emirates-islamic": ["MEBL", "EMIRATES"],
    "emirates-nbd": ["EBIL", "ENBD", "EMIRATES"],
    "adcb": ["ADCB"],
    "fab": ["NBAD", "FAB"],
    "dubai-islamic": ["DUIB", "DUBAI"],
    "banco-reservo": ["RESERVO", "BANCO"],
}

CONFIG_ACCOUNT_EXTRA_FILES = {
    "hsbc-uk": [r"config\accounts\hsbc-uk-maiden-korecollective.yaml"],
    "hsbc": [r"config\accounts\hsbc-germany.yaml"],
    "capitec-business": [r"config\accounts\capitec-business-ops.yaml"],
    "adcb": [r"config\accounts\adcb-maiden-korecollective.yaml"],
    "fab": [r"config\accounts\fab-maiden-korecollective.yaml"],
    "emirates-islamic": [
        r"config\accounts\emirates-islamic-maiden-korecollective.yaml"
    ],
    "emirates-nbd": [r"config\accounts\emirates-nbd-maiden-korecollective.yaml"],
    "dubai-islamic": [r"config\accounts\dubai-islamic-maiden-korecollective.yaml"],
    "abn-amro": [r"configccounts\abn-amro-worldconvergence.yaml"],
    "absa": [r"configccounts\absa-worldconvergence.yaml"],
    "abu-dhabi-commercial-bank-pjsc": [
        r"configccounts\abu-dhabi-commercial-bank-pjsc-worldconvergence.yaml"
    ],
    "acb": [r"configccounts\acb-worldconvergence.yaml"],
    "afra": [r"configccounts\afra-worldconvergence.yaml"],
    "afra-aid": [r"configccounts\afra-aid-worldconvergence.yaml"],
    "anz": [r"configccounts\anz-worldconvergence.yaml"],
    "bancaja-cvalesvv": [r"configccounts\bancaja-cvalesvv-worldconvergence.yaml"],
    "banco-central-brasil": [
        r"configccounts\banco-central-brasil-worldconvergence.yaml"
    ],
    "bank-of-america": [r"configccounts\bank-of-america-worldconvergence.yaml"],
    "bank-of-canada": [r"configccounts\bank-of-canada-worldconvergence.yaml"],
    "bank-of-china": [r"configccounts\bank-of-china-worldconvergence.yaml"],
    "bank-of-england": [r"configccounts\bank-of-england-worldconvergence.yaml"],
    "bank-of-ghana": [r"configccounts\bank-of-ghana-worldconvergence.yaml"],
    "bank-of-korea": [r"configccounts\bank-of-korea-worldconvergence.yaml"],
    "bank-of-mexico": [r"configccounts\bank-of-mexico-worldconvergence.yaml"],
    "bank-zero": [r"configccounts\bank-zero-worldconvergence.yaml"],
    "bankservafrica": [r"configccounts\bankservafrica-worldconvergence.yaml"],
    "barclays": [r"configccounts\barclays-worldconvergence.yaml"],
    "bbva": [r"configccounts\bbva-worldconvergence.yaml"],
    "bnp-paribas": [r"configccounts\bnp-paribas-worldconvergence.yaml"],
    "bny-mellon": [r"configccounts\bny-mellon-worldconvergence.yaml"],
    "boj": [r"configccounts\boj-worldconvergence.yaml"],
    "capitec": [r"configccounts\capitec-worldconvergence.yaml"],
    "cbe-eswatini": [r"configccounts\cbe-eswatini-worldconvergence.yaml"],
    "cbe-ethiopia": [r"configccounts\cbe-ethiopia-worldconvergence.yaml"],
    "central-bank-kenya": [r"configccounts\central-bank-kenya-worldconvergence.yaml"],
    "central-bank-nigeria": [
        r"configccounts\central-bank-nigeria-worldconvergence.yaml"
    ],
    "central-bank-uae": [r"configccounts\central-bank-uae-worldconvergence.yaml"],
    "charles-schwab": [r"configccounts\charles-schwab-worldconvergence.yaml"],
    "citibank": [r"configccounts\citibank-worldconvergence.yaml"],
    "clearstream": [r"configccounts\clearstream-worldconvergence.yaml"],
    "commonwealth": [r"configccounts\commonwealth-worldconvergence.yaml"],
    "credit-suisse": [r"configccounts\credit-suisse-worldconvergence.yaml"],
    "csrb": [r"configccounts\csrb-worldconvergence.yaml"],
    "dbs": [r"configccounts\dbs-worldconvergence.yaml"],
    "deutsche-bank": [r"configccounts\deutsche-bank-worldconvergence.yaml"],
    "deutsche-bundesbank": [
        r"configccounts\deutsche-bundesbank-worldconvergence.yaml"
    ],
    "dubai-islamic-bank-pjsc": [
        r"configccounts\dubai-islamic-bank-pjsc-worldconvergence.yaml"
    ],
    "emirates-islamic-bank-pjsc": [
        r"configccounts\emirates-islamic-bank-pjsc-worldconvergence.yaml"
    ],
    "emirates-nbd-bank-pjsc": [
        r"configccounts\emirates-nbd-bank-pjsc-worldconvergence.yaml"
    ],
    "euroclear": [r"configccounts\euroclear-worldconvergence.yaml"],
    "european-central-bank": [
        r"configccounts\european-central-bank-worldconvergence.yaml"
    ],
    "federal-reserve-ny": [r"configccounts\federal-reserve-ny-worldconvergence.yaml"],
    "first-abu-dhabi-bank-pjsc": [
        r"configccounts\first-abu-dhabi-bank-pjsc-worldconvergence.yaml"
    ],
    "fnb": [r"configccounts\fnb-worldconvergence.yaml"],
    "goldman-sachs": [r"configccounts\goldman-sachs-worldconvergence.yaml"],
    "hkma": [r"configccounts\hkma-worldconvergence.yaml"],
    "hsbc-germany": [r"configccounts\hsbc-germany-worldconvergence.yaml"],
    "icbc": [r"configccounts\icbc-worldconvergence.yaml"],
    "ing": [r"configccounts\ing-worldconvergence.yaml"],
    "investec": [r"configccounts\investec-worldconvergence.yaml"],
    "jpmorgan": [r"configccounts\jpmorgan-worldconvergence.yaml"],
    "kraken-exchange": [r"configccounts\kraken-exchange-worldconvergence.yaml"],
    "lloyds": [r"configccounts\lloyds-worldconvergence.yaml"],
    "mashreq": [r"configccounts\mashreq-worldconvergence.yaml"],
    "mizuho": [r"configccounts\mizuho-worldconvergence.yaml"],
    "monetary-authority-singapore": [
        r"configccounts\monetary-authority-singapore-worldconvergence.yaml"
    ],
    "morgan-stanley": [r"configccounts\morgan-stanley-worldconvergence.yaml"],
    "mufg": [r"configccounts\mufg-worldconvergence.yaml"],
    "navy-federal-cu": [r"configccounts\navy-federal-cu-worldconvergence.yaml"],
    "nbk": [r"configccounts\nbk-worldconvergence.yaml"],
    "nedbank": [r"configccounts\nedbank-worldconvergence.yaml"],
    "northern-trust": [r"configccounts\northern-trust-worldconvergence.yaml"],
    "pentagon-federal-cu": [
        r"configccounts\pentagon-federal-cu-worldconvergence.yaml"
    ],
    "peoples-bank-china": [r"configccounts\peoples-bank-china-worldconvergence.yaml"],
    "qnb": [r"configccounts\qnb-worldconvergence.yaml"],
    "rabobank": [r"configccounts\rabobank-worldconvergence.yaml"],
    "rbc": [r"configccounts\rbc-worldconvergence.yaml"],
    "reserve-bank-australia": [
        r"configccounts\reserve-bank-australia-worldconvergence.yaml"
    ],
    "reserve-bank-india": [r"configccounts\reserve-bank-india-worldconvergence.yaml"],
    "revolut": [r"configccounts\revolut-worldconvergence.yaml"],
    "santander": [r"configccounts\santander-worldconvergence.yaml"],
    "saudi-central-bank": [r"configccounts\saudi-central-bank-worldconvergence.yaml"],
    "sbs-eswatini": [r"configccounts\sbs-eswatini-worldconvergence.yaml"],
    "sdsbszmb-swazi-bank": [
        r"configccounts\sdsbszmb-swazi-bank-worldconvergence.yaml"
    ],
    "singapore-gulf-bank": [
        r"configccounts\singapore-gulf-bank-worldconvergence.yaml"
    ],
    "smbc": [r"configccounts\smbc-worldconvergence.yaml"],
    "societe-generale": [r"configccounts\societe-generale-worldconvergence.yaml"],
    "south-african-reserve-bank": [
        r"configccounts\south-african-reserve-bank-worldconvergence.yaml"
    ],
    "standard-bank": [r"configccounts\standard-bank-worldconvergence.yaml"],
    "standard-bank-eswatini": [
        r"configccounts\standard-bank-eswatini-worldconvergence.yaml"
    ],
    "standard-chartered": [r"configccounts\standard-chartered-worldconvergence.yaml"],
    "state-employees-cu": [r"configccounts\state-employees-cu-worldconvergence.yaml"],
    "state-street": [r"configccounts\state-street-worldconvergence.yaml"],
    "swiss-national-bank": [
        r"configccounts\swiss-national-bank-worldconvergence.yaml"
    ],
    "td-bank": [r"configccounts\td-bank-worldconvergence.yaml"],
    "tyme-bank": [r"configccounts\tyme-bank-worldconvergence.yaml"],
    "ubs": [r"configccounts\ubs-worldconvergence.yaml"],
    "unicredit": [r"configccounts\unicredit-worldconvergence.yaml"],
    "vale": [r"configccounts\vale-worldconvergence.yaml"],
    "wells-fargo": [r"configccounts\wells-fargo-worldconvergence.yaml"],
    "wise": [r"configccounts\wise-worldconvergence.yaml"],
    "zurich-kantonalbank": [
        r"configccounts\zurich-kantonalbank-worldconvergence.yaml"
    ],
}

ONBOARDING_DOC_DIRS = {
    "us-bank": "usbank",
}

CONFIG_BANK_EXTRA_FILES = {
    "hsbc-uk": [r"config\banks\hsbc-uk.yaml"],
    "hsbc": [r"config\banks\hsbc-germany.yaml"],
    "capitec": [r"config\banks\capitec.yaml"],
    "bank-of-japan": [r"config\banks\boj.yaml"],
    "smbc": [r"config\banks\smbc.yaml"],
    "wise": [r"config\banks\wise.yaml"],
    "eswatini-bank": [r"config\banks\sdsbszmb-swazi-bank.yaml"],
    "central-bank-eswatini": [r"config\banks\cbe-eswatini.yaml"],
    "standard-bank-eswatini": [r"config\banks\standard-bank-eswatini.yaml"],
    "adcb": [r"config\banks\abu-dhabi-commercial-bank-pjsc.yaml"],
    "fab": [r"config\banks\first-abu-dhabi-bank-pjsc.yaml"],
    "dubai-islamic": [r"config\banks\dubai-islamic-bank-pjsc.yaml"],
    "emirates-islamic": [
        r"config\banks\emirates-islamic-bank-pjsc.yaml",
        r"config\banks\emirates-islamic.yaml",
        r"config\banks\emirates-banks.yaml",
    ],
    "emirates-nbd": [
        r"config\banks\emirates-nbd-bank-pjsc.yaml",
        r"config\banks\emirates-nbd.yaml",
        r"config\banks\emirates-banks.yaml",
    ],
}

PAIR_KEYS = [
    "pairingId",
    "bankNodeId",
    "edgeNodeId",
    "bankTenantId",
    "koreTenantId",
    "trustAnchorId",
    "mandateId",
    "delegationId",
    "pairingCertificate",
    "jurisdiction",
    "issuedAt",
    "expiresAt",
]
MEMBER_KEYS = [
    "membership",
    "evidence",
    "admittedAt",
    "ledgerFlags",
    "postingEndpoint",
    "postingContract",
    "postingAccount",
    "pairedVaults",
]
SCOPE_KEYS = [
    "allowedOperations",
    "allowedMessageTypes",
    "allowedLedgerScopes",
    "allowedSettlementScopes",
    "allowedCommunicationScopes",
]


def esc(x):
    if x is None or str(x) == "":
        x = NOT_EV
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def val(x):
    if x is None:
        return NOT_EV
    s = str(x).strip()
    if not s or s.upper() in ("TBD", "(CONFIRM)", "-"):
        return NOT_EV if not s or s.upper() != "-" else "-"
    return s


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def sha_obj(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def rel(path):
    try:
        return os.path.relpath(path, ROOT).replace("/", "\\")
    except Exception:
        return str(path)


def load_yaml(path):
    try:
        return yaml.safe_load(open(path, encoding="utf-8", errors="ignore")) or {}
    except Exception:
        return {}


def load_json(path):
    try:
        return json.load(open(path, encoding="utf-8-sig", errors="ignore")) or {}
    except Exception:
        return {}


def evidence_ref(data, source):
    if not source:
        return NOT_EV
    source = str(source)
    idx = data.setdefault("evidenceIndex", {})
    if source not in idx:
        idx[source] = "E%03d" % (len(idx) + 1)
    return idx[source]


def refs_for(data, sources):
    out = []
    for s in sources:
        if s:
            ref = evidence_ref(data, s)
            if ref not in out:
                out.append(ref)
    return "+".join(out) if out else NOT_EV


def pdftotext(path, layout=True):
    if not os.path.exists(path) or not os.path.exists(PDFTOTEXT):
        return ""
    key = (os.path.abspath(path), bool(layout))
    if key in _PDF_TEXT_CACHE:
        return _PDF_TEXT_CACHE[key]
    cache_dir = os.path.join(OUTDIR, ".pdftotext_cache")
    os.makedirs(cache_dir, exist_ok=True)
    try:
        st = os.stat(path)
        cache_key = hashlib.sha256(
            (
                os.path.abspath(path)
                + "|"
                + str(st.st_mtime)
                + "|"
                + str(st.st_size)
                + "|"
                + str(bool(layout))
            ).encode("utf-8")
        ).hexdigest()
        cache_file = os.path.join(cache_dir, cache_key + ".txt")
        if os.path.exists(cache_file):
            out = open(cache_file, encoding="utf-8", errors="ignore").read()
            # Do not preserve a poisoned empty cache entry produced while a large PDF
            # was still being written or when the old short subprocess timeout fired.
            if out or os.path.getsize(path) < 50000:
                _PDF_TEXT_CACHE[key] = out
                return out
    except Exception:
        cache_file = ""
    cmd = [PDFTOTEXT]
    if layout:
        cmd.append("-layout")
    cmd += [os.path.abspath(path), "-"]
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True, errors="ignore", timeout=30
        )
        out = r.stdout if r.returncode == 0 else ""
    except Exception:
        out = ""
    _PDF_TEXT_CACHE[key] = out
    if cache_file:
        try:
            tmp = cache_file + "." + str(os.getpid()) + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(out)
            os.replace(tmp, cache_file)
        except Exception:
            pass
    return out


def field(text, label):
    m = re.search(r"^\s*" + re.escape(label) + r":\s*(.+?)\s*$", text, re.M | re.I)
    return m.group(1).strip() if m else ""


def parse_signatories(text, source):
    out = []
    pat = re.compile(
        r"Name:\s*(.+?)\s*\n\s*Title:\s*(.+?)\s*\n\s*Role:\s*(.+?)\s*\n\s*Signature ID:\s*(.+?)\s*\n",
        re.I,
    )
    for m in pat.finditer(text):
        out.append(
            {
                "kind": "digital notarization / authorised signature",
                "name": m.group(1).strip(),
                "title": m.group(2).strip(),
                "role": m.group(3).strip(),
                "signatureId": m.group(4).strip(),
                "source": source,
            }
        )
    return out


def parse_bank_edge_pdf(path, kind):
    layout = pdftotext(path, True)
    plain = pdftotext(path, False) if kind == "vault-summary" else ""
    source = rel(path)
    rec = {
        "kind": kind,
        "source": source,
        "signatories": parse_signatories(layout, source),
    }
    labels = {
        "accountNumber": "Account Number",
        "accountHolder": "Account Holder",
        "accountType": "Account Type",
        "category": "Category",
        "bank": "Bank",
        "swift": "SWIFT/BIC",
        "branch": "Branch",
        "branchCode": "Branch Code",
        "currency": "Currency",
        "status": "Status",
        "apoState": "APO State",
        "relationshipManager": "Relationship Manager",
        "bankOfficer": "Bank Officer",
        "currentBalance": "Current Balance",
        "confirmedBalance": "Confirmed Balance",
        "creditLine": "Credit Line",
        "totalAvailable": "Total Available",
        "liquidityPool": "Liquidity Pool",
        "vaultId": "Vault Pairing",
        "holds": "Holds/Encumbrances",
        "pendingTransactions": "Pending Transactions",
        "sealId": "Seal ID",
        "sovereignSealId": "Sovereign Seal ID",
        "authorizedBy": "Authorized By",
        "multiSignature": "Multi-Signature",
        "sealStatus": "Status",
        "stampReference": "Stamp Reference",
        "verificationCode": "Verification Code",
        "regulatedBy": "Regulated By",
        "documentHash": "Document Hash",
        "mtlsCertificateId": "mTLS Certificate ID",
        "handshakeId": "Handshake ID",
        "responseStatus": "Response Status",
    }
    for k, lab in labels.items():
        v = field(layout, lab)
        if v:
            rec[k] = v
    # The first Status label is account status; a second SEALED status is not needed as account status.
    if (
        rec.get("sealStatus")
        and rec.get("sealStatus") != "SEALED"
        and "SOVEREIGN AUTHORITY SEAL" in layout
    ):
        rec.pop("sealStatus", None)
    if "SOVEREIGN AUTHORITY SEAL" in layout:
        rec["sealStatus"] = field(layout, "Status:") or (
            "SEALED" if re.search(r"Status:\s+SEALED", layout) else ""
        )
    # Vault summaries use a generated two-column layout. In plain extraction the values remain in a stable order.
    if kind == "vault-summary":
        pat = re.compile(
            r"(?P<vaultId>[A-Z0-9][A-Z0-9_-]*(?:20251203|CORRIDOR))\s+(?P<vaultType>Perpetual Sovereign|Corridor Settlement)\s+(?P<custodian>\S+@\S+)\s+(?P<bondType>Notarised Sovereign)\s+(?P<insurance>Sovereign Surety)\s+(?P<authorizedSigners>.*?)\s+(?P<multiSigThreshold>\d+)\s+(?P<linkedAccounts>\d+)\s+(?P<totalBalance>[A-Z]{3}\s+[\d,]+\.\d{2})"
        )
        m = pat.search(plain)
        if m:
            rec.update(m.groupdict())
    return rec


def read_docx_text(path):
    try:
        xml = ZipFile(path).read("word/document.xml").decode("utf-8", errors="ignore")
        txt = re.sub(r"<[^>]+>", " ", xml)
        return html.unescape(re.sub(r"\s+", " ", txt)).strip()
    except Exception:
        return ""


def capture_after(txt, label, stops):
    stop = "|".join(re.escape(s) for s in stops)
    m = re.search(
        r"\b" + re.escape(label) + r"\s+(.+?)(?=\s+(?:" + stop + r")\b)", txt, re.I
    )
    return m.group(1).strip() if m else ""


def parse_pairing_docx(path):
    txt = read_docx_text(path)
    if not txt:
        return {}
    out = {"source": rel(path), "rawTextLength": len(txt)}
    for i, key in enumerate(PAIR_KEYS):
        stops = PAIR_KEYS[i + 1 :] + ["3. Permitted"]
        out[key] = capture_after(txt, key, stops) or NOT_EV
    m = re.search(r"\bMembership\s+([A-Z]+)\b", txt)
    out["membership"] = m.group(1) if m else NOT_EV
    simples = [
        ("evidence", "Evidence"),
        ("admittedAt", "Admitted at"),
        ("postingEndpoint", "Posting endpoint"),
        ("postingContract", "Posting contract"),
        ("postingAccount", "Posting account"),
        ("pairedVaults", "Paired account vaults"),
    ]
    nexts = [
        "Evidence",
        "Admitted at",
        "postToLedger / readLedger / syncLedger",
        "Posting endpoint",
        "Posting contract",
        "Posting account",
        "Paired account vaults",
        "2. Pairing",
    ]
    for key, lab in simples:
        out[key] = capture_after(txt, lab, nexts) or NOT_EV
    m = re.search(
        r"postToLedger / readLedger / syncLedger\s+(True|False)\s*/\s*(True|False)\s*/\s*(True|False)",
        txt,
        re.I,
    )
    out["ledgerFlags"] = (
        ("post=" + m.group(1) + " read=" + m.group(2) + " sync=" + m.group(3))
        if m
        else NOT_EV
    )
    labels = {
        "allowedOperations": "Allowed Operations",
        "allowedMessageTypes": "Allowed Message Types",
        "allowedLedgerScopes": "Allowed Ledger Scopes",
        "allowedSettlementScopes": "Allowed Settlement Scopes",
        "allowedCommunicationScopes": "Allowed Communication Scopes",
    }
    for key, lab in labels.items():
        m = re.search(
            re.escape(lab) + r":\s+(.+?)(?=\s+Allowed |\s+4\. Outstanding)", txt, re.I
        )
        out[key] = m.group(1).strip() if m else NOT_EV
    # Six standing outstanding/required items. 4.6 is affirmative wording rather than a parenthesised status.
    item_defs = [
        ("countersignature", r"4\.1\s+Pairing manifest countersignature\s*\((.*?)\)"),
        ("channelCredentials", r"4\.2\s+Channel credentials\s*\((.*?)\)"),
        ("liveChannelEnrolment", r"4\.3\s+Live channel enrolment\s*\((.*?)\)"),
        (
            "settlementNostroCoordinates",
            r"4\.4\s+Settlement / nostro coordinates confirmation\s*\((.*?)\)",
        ),
        ("namedTechnicalContact", r"4\.5\s+Named technical contact\s*\((.*?)\)"),
    ]
    outstanding = []
    titles = {
        "countersignature": "Countersigned manifest",
        "channelCredentials": "Channel credentials",
        "liveChannelEnrolment": "Live channel enrolment",
        "settlementNostroCoordinates": "Settlement / nostro coordinates",
        "namedTechnicalContact": "Named technical contact",
    }
    for key, pat in item_defs:
        m = re.search(pat, txt, re.I)
        outstanding.append(
            {"item": titles[key], "status": m.group(1).strip() if m else NOT_EV}
        )
    m = re.search(
        r"release of at least\s+(.+?)\s+through the paired channel by the member deadline",
        txt,
        re.I,
    )
    release = (
        (
            "release of at least "
            + m.group(1).strip()
            + " through the paired channel by the member deadline"
        )
        if m
        else NOT_EV
    )
    outstanding.append({"item": "Release obligation", "status": release})
    out["outstandingItems"] = outstanding
    out["releaseObligation"] = release
    # Signature blocks in the canonical manifest are blank unless a separate signed artifact evidences names.
    out["bankAuthorizedOfficer"] = (
        NOT_EV + " IN USETTL MANIFEST (signature block present)"
    )
    out["koreAuthorizedOfficer"] = (
        NOT_EV + " IN USETTL MANIFEST (signature block present)"
    )
    return out


def merge_account(dst, src):
    priority_overwrite = {
        "currentBalance",
        "confirmedBalance",
        "creditLine",
        "totalAvailable",
        "availableBalance",
        "liquidityPool",
        "vaultId",
        "bankOfficer",
        "relationshipManager",
    }
    for k, v in src.items():
        if k in ("source", "signatories", "kind"):
            continue
        if v in (None, ""):
            continue
        if k in priority_overwrite or k not in dst or dst.get(k) in (None, "", NOT_EV):
            dst[k] = v
    return dst


def target_matches_text(txt, target):
    # Token/phrase matching avoids false positives such as the bank alias "ING"
    # matching the end of ordinary words like "banking".
    hay = " " + norm(txt) + " "
    needles = (
        [target["slug"], target["name"]]
        + target.get("aliases", [])
        + target.get("bics", [])
    )
    for needle in needles:
        n = norm(needle)
        if n and (" " + n + " ") in hay:
            return True
    return False


def pairing_candidate_slugs(target):
    out = [target["slug"]] + PAIRING_SLUG_ALIASES.get(target["slug"], [])
    return list(dict.fromkeys(out))


def extract_pairing(target, data):
    slug = target["slug"]
    candidates = pairing_candidate_slugs(target)
    pairing = {k: NOT_EV for k in PAIR_KEYS}
    pairing.update({k: NOT_EV for k in MEMBER_KEYS + SCOPE_KEYS})
    pairing["outstandingItems"] = []
    pairing["releaseObligation"] = NOT_EV
    pairing["sources"] = []
    pairing["additionalPairings"] = []

    # Member registry is a canonical machine-readable source.
    reg_path = os.path.join(ROOT, "config", "usettl", "member-bank-roots.json")
    reg = load_json(reg_path)
    reg_matches = []
    for m in reg.get("members") or []:
        if m.get("bankNodeId") in candidates or m.get("bic") in target.get("bics", []):
            reg_matches.append(m)
    reg_matches.sort(
        key=lambda m: (
            candidates.index(m.get("bankNodeId"))
            if m.get("bankNodeId") in candidates
            else len(candidates)
        )
    )
    for ridx, m in enumerate(reg_matches):
        src = "config/usettl/member-bank-roots.json"
        pairing["sources"].append(src)
        if m.get("bic") and m.get("bic") not in data["bics"]:
            data["bics"].append(m["bic"])
        if ridx == 0:
            registry_pairing = str(m.get("pairingId") or "")
            if registry_pairing:
                pairing["registryPairingId"] = registry_pairing
            for k in ("pairingId", "bankNodeId", "jurisdiction"):
                if m.get(k):
                    pairing[k] = str(m[k])
            if m.get("membership"):
                pairing["membership"] = str(m["membership"])
            if m.get("evidence"):
                pairing["evidence"] = str(m["evidence"])
            if m.get("routes"):
                pairing["routes"] = ", ".join(m["routes"])
        else:
            extra = {
                "source": src,
                "nodeSlug": m.get("bankNodeId"),
                "pairingId": m.get("pairingId"),
                "bankNodeId": m.get("bankNodeId"),
                "membership": m.get("membership"),
                "evidence": m.get("evidence"),
                "jurisdiction": m.get("jurisdiction"),
                "registryEntry": True,
            }
            pairing["additionalPairings"].append(extra)

    # Machine-readable KSSCP manifests. Some institutions have both a canonical
    # node slug and a BIC/short-node slug; retain extras as additional pairings.
    manifest_paths = []
    for cand in candidates:
        mf = os.path.join(ROOT, "config", "usettl", "pairing-manifests", cand + ".json")
        if os.path.exists(mf) and mf not in manifest_paths:
            manifest_paths.append(mf)
    for idx, mf in enumerate(manifest_paths):
        d = load_json(mf)
        src = rel(mf)
        pairing["sources"].append(src)
        if idx == 0:
            for k in PAIR_KEYS + SCOPE_KEYS:
                v = d.get(k)
                if isinstance(v, list):
                    v = ", ".join(map(str, v))
                if v not in (None, "", []):
                    pairing[k] = str(v)
        else:
            extra = {"source": src}
            for k in PAIR_KEYS + SCOPE_KEYS:
                v = d.get(k)
                if isinstance(v, list):
                    v = ", ".join(map(str, v))
                if v not in (None, "", []):
                    extra[k] = str(v)
            pairing["additionalPairings"].append(extra)

    # Canonical DOCX member packs carry membership, ledger flags, outstanding
    # items and release obligation. Parse every candidate directory so duplicate
    # canonical/BIC-specific packs are corroborated rather than silently dropped.
    docx_records = []
    site_dirs = []
    for cand in candidates:
        bankdir = os.path.join(ROOT, "site", "usettl", "banks", cand)
        if os.path.isdir(bankdir):
            site_dirs.append(bankdir)
            for f in sorted(os.listdir(bankdir)):
                if f.lower().endswith(".docx") and "pairing" in f.lower():
                    docx_records.append((cand, os.path.join(bankdir, f)))

    primary_seen = False
    additional_seen = set()
    for cand, docx in docx_records:
        d = parse_pairing_docx(docx)
        if not d:
            continue
        pairing["sources"].append(d.get("source"))
        if not primary_seen:
            for k in (
                PAIR_KEYS
                + MEMBER_KEYS
                + SCOPE_KEYS
                + [
                    "releaseObligation",
                    "bankAuthorizedOfficer",
                    "koreAuthorizedOfficer",
                ]
            ):
                if d.get(k) and d.get(k) != NOT_EV:
                    pairing[k] = d[k]
            pairing["outstandingItems"] = d.get("outstandingItems") or []
            primary_seen = True
        else:
            pid = d.get("pairingId") or ""
            # Duplicate renderings of the same pairing are corroborating sources,
            # not separate pairings.
            if pid and pid == pairing.get("pairingId"):
                continue
            if pid and any(
                x.get("pairingId") == pid for x in pairing["additionalPairings"]
            ):
                continue
            key = (pid, d.get("source") or "")
            if key not in additional_seen:
                additional_seen.add(key)
                extra = {"source": d.get("source"), "nodeSlug": cand}
                for k in PAIR_KEYS + [
                    "membership",
                    "evidence",
                    "ledgerFlags",
                    "releaseObligation",
                ]:
                    if d.get(k) and d.get(k) != NOT_EV:
                        extra[k] = d[k]
                pairing["additionalPairings"].append(extra)

    if not primary_seen:
        pairing["bankAuthorizedOfficer"] = NOT_EV
        pairing["koreAuthorizedOfficer"] = NOT_EV

    merged_extras = []
    extra_index = {}
    for extra in pairing["additionalPairings"]:
        key = (
            extra.get("pairingId")
            or extra.get("source")
            or json.dumps(extra, sort_keys=True, default=str)
        )
        if key not in extra_index:
            extra_index[key] = dict(extra)
            merged_extras.append(extra_index[key])
        else:
            cur = extra_index[key]
            if extra.get("source") and extra.get("source") not in str(
                cur.get("source", "")
            ):
                cur["source"] = (
                    str(cur.get("source") or "") + "; " + str(extra.get("source"))
                )
            for k, v in extra.items():
                if cur.get(k) in (None, "", NOT_EV) and v not in (None, "", NOT_EV):
                    cur[k] = v
    pairing["additionalPairings"] = merged_extras

    alt_ids = []
    for extra in pairing["additionalPairings"]:
        pid = extra.get("pairingId")
        if pid and pid != pairing.get("pairingId") and pid not in alt_ids:
            alt_ids.append(pid)
    reg_pid = pairing.get("registryPairingId")
    if reg_pid and reg_pid != pairing.get("pairingId") and reg_pid not in alt_ids:
        alt_ids.append(reg_pid + " (member-bank-roots registry)")
    if alt_ids:
        pairing["alternatePairingIds"] = "; ".join(alt_ids)

    # PDF pairing manifests are fallback / corroborating artifacts.
    for bankdir in site_dirs:
        for fn in ("01_PAIRING_MANIFEST.pdf",):
            p = os.path.join(bankdir, fn)
            if os.path.exists(p):
                pairing["sources"].append(rel(p))
        for f in os.listdir(bankdir):
            if f.lower().endswith(".pdf") and "usettl_manifest" in f.lower():
                pairing["sources"].append(rel(os.path.join(bankdir, f)))

    pairing["sources"] = list(dict.fromkeys([x for x in pairing["sources"] if x]))
    data["pairing"] = pairing


def join_compact(v, limit=500):
    if v in (None, ""):
        return ""
    if isinstance(v, list):
        parts = []
        for x in v:
            if isinstance(x, dict):
                parts.append(
                    "/".join(
                        str(x.get(k)) for k in ("name", "type", "state") if x.get(k)
                    )
                    or json.dumps(x, sort_keys=True, default=str)[:120]
                )
            else:
                parts.append(str(x))
        return ", ".join(parts)[:limit]
    if isinstance(v, dict):
        return json.dumps(v, sort_keys=True, default=str)[:limit]
    return str(v)[:limit]


def config_file_candidates(target):
    acctdir = os.path.join(ROOT, "config", "accounts")
    bankdir = os.path.join(ROOT, "config", "banks")
    paths = []
    for fn in (target["slug"] + ".yaml", "_bank_accounts_" + target["slug"] + ".yaml"):
        paths.append(os.path.join(acctdir, fn))
    paths.append(os.path.join(bankdir, target["slug"] + ".yaml"))
    for extra in (CONFIG_ACCOUNT_EXTRA_FILES, CONFIG_BANK_EXTRA_FILES):
        for item in extra.get(target["slug"], []):
            paths.append(os.path.join(ROOT, item))
    return list(dict.fromkeys(paths))


def extract_profile_records(d, src, target, data):
    records = []
    spec = d.get("spec") if isinstance(d.get("spec"), dict) else {}
    tenants = spec.get("tenants") or []
    if tenants:
        for t in tenants:
            hay = " ".join(
                str(t.get(k) or "")
                for k in ("bankCode", "legalName", "bic", "tenantSlug", "serviceName")
            )
            if not target_matches_text(hay, target):
                continue
            records.append(
                {
                    "source": src,
                    "profileType": "bank tenant catalog entry",
                    "bankCode": t.get("bankCode"),
                    "bankName": t.get("legalName"),
                    "swiftCode": t.get("bic"),
                    "bicValidationState": t.get("bicValidationState"),
                    "tenantSlug": t.get("tenantSlug"),
                    "deploymentState": spec.get("defaults", {}).get("deploymentState"),
                    "productionEnabled": spec.get("defaults", {}).get(
                        "productionEnabled"
                    ),
                    "baseCurrency": spec.get("defaults", {}).get("baseCurrency"),
                    "rails": join_compact(t.get("rails")),
                    "requiredBankInputs": join_compact(
                        t.get("requiredBankInputs"), 900
                    ),
                    "vaultLinkingMode": join_compact(
                        spec.get("defaults", {}).get("vaultLinking", {}), 500
                    ),
                    "evidenceType": "config bank tenant catalog",
                }
            )
        return records

    if not any(
        d.get(k)
        for k in (
            "bankCode",
            "bankName",
            "swiftCode",
            "ledgerModel",
            "ledgerModelType",
            "debitSource",
            "nostroReadiness",
        )
    ):
        return records
    lm = d.get("ledgerModel") or {}
    ds = d.get("debitSource") or {}
    integration = d.get("integration") or {}
    nostro = d.get("nostroReadiness") or {}
    rails = d.get("paymentRails") or d.get("rails") or []
    records.append(
        {
            "source": src,
            "profileType": "bank profile",
            "bankCode": d.get("bankCode"),
            "bankName": d.get("bankName"),
            "swiftCode": d.get("swiftCode"),
            "ledgerModelType": d.get("ledgerModelType") or lm.get("type"),
            "baseCurrency": d.get("baseCurrency") or lm.get("baseCurrency"),
            "supportedCurrencies": join_compact(lm.get("supportedCurrencies")),
            "reconciliationMode": lm.get("reconciliationMode"),
            "ledgerSyncTargets": join_compact(lm.get("ledgerSyncTargets")),
            "primarySource": ds.get("primarySource"),
            "fallbackSource": ds.get("fallbackSource"),
            "prefundingRequired": ds.get("prefundingRequired"),
            "minimumBalance": ds.get("minimumBalance"),
            "overdraftAllowed": ds.get("overdraftAllowed"),
            "overdraftLimit": ds.get("overdraftLimit"),
            "defaultCreditGL": (d.get("creditGLGuidance") or {}).get("defaultCreditGL"),
            "rails": join_compact(rails, 700),
            "vaultType": integration.get("vaultType"),
            "complianceLevel": integration.get("complianceLevel"),
            "multiSigThreshold": integration.get("multiSigThreshold"),
            "nostroStatus": nostro.get("status"),
            "pendingItems": join_compact(nostro.get("pendingItems"), 900),
            "notes": join_compact(nostro.get("notes"), 700),
            "evidenceType": "config bank profile",
        }
    )
    return records


def add_config_signatories(d, src, data):
    for prof in d.get("profiles") or []:
        if not isinstance(prof, dict):
            continue
        pname = prof.get("fullName") or prof.get("entityName") or prof.get("profileId")
        roles = prof.get("roles") or {}
        if isinstance(roles, dict):
            for role, person in roles.items():
                if person is True:
                    person = pname
                if person and str(person) not in ("False", "false"):
                    data["signatories"].append(
                        {
                            "kind": "config profile role",
                            "name": str(person),
                            "title": prof.get("profileType") or NOT_EV,
                            "role": str(role),
                            "signatureId": NOT_EV,
                            "source": src,
                        }
                    )
        if prof.get("signatory") and prof.get("signatory") is not True:
            data["signatories"].append(
                {
                    "kind": "config profile signatory",
                    "name": str(prof.get("signatory")),
                    "title": prof.get("profileType") or NOT_EV,
                    "role": "signatory",
                    "signatureId": NOT_EV,
                    "source": src,
                }
            )


def enrich_config_account(q):
    api = q.get("api") or {}
    resp = (
        ((api.get("pairAccount") or {}).get("response") or {})
        if isinstance(api, dict)
        else {}
    )
    if isinstance(resp, dict):
        for key in (
            "pairingId",
            "vaultId",
            "routingNumber",
            "accountHolder",
            "status",
            "apoState",
            "pairedAt",
            "productionMode",
            "ledgerSyncEnabled",
            "stpEnabled",
        ):
            if resp.get(key) not in (None, "") and q.get(key) in (None, ""):
                q[key] = resp.get(key)
    return q


def scalarish(v):
    return v is not None and not isinstance(v, (dict, list))


def first_present(rec, names):
    for name in names:
        if scalarish(rec.get(name)) and rec.get(name) not in (None, ""):
            return rec.get(name)
    return None


def pending_account_reference(v):
    return str(v or "").strip().upper() in {
        "PENDING_BANK_ISSUE",
        "PENDING_ACCOUNT_DETAILS",
        "PENDING_BANK_DETAILS",
    }


def explicit_bic_values(obj):
    vals = []
    if not isinstance(obj, dict):
        return vals
    for k, v in obj.items():
        if not scalarish(v):
            continue
        lk = re.sub(r"[^a-z0-9]", "", str(k).lower())
        if lk in (
            "bic",
            "swift",
            "swiftbic",
            "bankbic",
            "senderbic",
            "receiverbic",
            "masterbic",
            "centralbankbic",
            "pairedbank",
            "pairedbankbic",
            "accountownerbic",
            "accounthandledatbic",
            "accountheldatbic",
            "ownerbic",
            "holderbic",
            "custodianbic",
        ):
            s = str(v).strip().upper()
            if re.fullmatch(r"[A-Z0-9]{8,11}", s):
                vals.append(s)
    return list(dict.fromkeys(vals))


def balance_fields(rec):
    out = []
    for k, v in rec.items():
        if not scalarish(v):
            continue
        lk = str(k).lower()
        if "balance" in lk or lk in (
            "amount",
            "totalamount",
            "totalcapacity",
            "capacity",
            "availablebalance",
            "currentbalance",
            "confirmedbalance",
            "totalavailable",
        ):
            if v not in (None, ""):
                out.append((k, v))
    return out


def moneyish(v, currency=""):
    if v in (None, ""):
        return ""
    try:
        return ((currency + " ") if currency else "") + format(float(v), ",.2f")
    except Exception:
        return str(v)


def strip_amount_source_label(txt):
    return re.sub(r"^[A-Za-z][A-Za-z0-9_]*\s*:\s*(?=(?:[A-Z]{3}\s|-?\d))", "", str(txt))


def humanize_balance_label(key):
    s = str(key)
    s = re.sub(
        r"(?i)(?:[_\s-]?(?:aed|usd|eur|gbp|zar|jpy|chf|cny|ngn|ugx|szl))$", "", s
    )
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s)
    s = s.replace("_", " ").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s or "balance"


def amount_display(v, currency=""):
    if v in (None, ""):
        return ""
    if isinstance(v, dict):
        amt = first_present(v, ("amount", "value", "balance", "total"))
        cur = v.get("currency") or currency
        txt = moneyish(amt, cur) if amt not in (None, "") else ""
        basis = v.get("basis")
        if txt and basis:
            txt += (
                " ("
                + str(basis)
                + ("; not bank-confirmed" if v.get("bankConfirmed") is False else "")
                + ")"
            )
        return txt or json.dumps(v, sort_keys=True, default=str)
    if isinstance(v, (int, float)) or re.fullmatch(r"-?\d+(?:\.\d+)?", str(v)):
        return moneyish(v, currency)
    return strip_amount_source_label(v)


def looks_like_financial_record(rec):
    keys = {re.sub(r"[^a-z0-9]", "", str(k).lower()) for k in rec.keys()}
    markers = {
        "vaultid",
        "mastervault",
        "centralbankmastervault",
        "pairedvaultid",
        "accountref",
        "accountnumber",
        "nostro",
        "nostroref",
        "treasuryaccountid",
        "settlementaccountid",
        "nostroaccountid",
        "vostroaccountid",
        "liquiditypoolid",
        "pairedwallet",
    }
    if keys & markers:
        return True
    return any("balance" in k for k in keys) and (
        "bic" in keys or "swiftbic" in keys or "bank" in keys or "node" in keys
    )


def bic_values_by_role(obj):
    held, direct, owner = [], [], []
    if not isinstance(obj, dict):
        return held, direct, owner
    for k, v in obj.items():
        if not scalarish(v):
            continue
        lk = re.sub(r"[^a-z0-9]", "", str(k).lower())
        s = str(v).strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{8,11}", s):
            continue
        if lk in ("accountheldatbic", "heldatbic", "custodianbic"):
            held.append(s)
        elif lk in ("accountownerbic", "ownerbic", "holderbic"):
            owner.append(s)
        elif lk in (
            "bic",
            "swift",
            "swiftbic",
            "bankbic",
            "senderbic",
            "receiverbic",
            "masterbic",
            "pairedbank",
            "pairedbankbic",
        ):
            direct.append(s)
    return (
        list(dict.fromkeys(held)),
        list(dict.fromkeys(direct)),
        list(dict.fromkeys(owner)),
    )


def record_matches_target(rec, target, context):
    target_bics = {str(x).upper() for x in target.get("bics") or []}
    rec_held, rec_direct, rec_owner = bic_values_by_role(rec)
    ctx_held, ctx_direct, ctx_owner = bic_values_by_role(context)
    # Held-at dominates owner: an FNB-owned nostro held at Investec is Investec
    # custody evidence, not evidence that FNB itself holds the account.
    for vals in (rec_held, rec_direct, rec_owner, ctx_held, ctx_direct, ctx_owner):
        if vals:
            return bool(target_bics & set(vals))
    for key in ("node", "bankNodeId", "nodePairing", "tenantSlug"):
        if rec.get(key) and norm(rec.get(key)) == norm(target["slug"]):
            return True
    for key in ("bank", "bankName", "bank_name", "masterBank", "legalName"):
        if rec.get(key) and target_matches_text(str(rec.get(key)), target):
            return True
    if context:
        for key in ("bank", "bankName", "bank_name", "masterBank", "legalName"):
            if context.get(key) and target_matches_text(str(context.get(key)), target):
                return True
    return target_matches_text(json.dumps(rec, default=str), target)


def iter_financial_records(obj, context=None, path=""):
    context = dict(context or {})
    if isinstance(obj, dict):
        for bk in ("swiftBic", "bic", "swift_bic", "bankBic", "masterBic"):
            if obj.get(bk):
                context["bic"] = obj.get(bk)
        for nk in ("bank", "bankName", "bank_name", "masterBank", "legalName"):
            if obj.get(nk):
                context["bank"] = obj.get(nk)
        for ck in ("currency", "ccy"):
            if obj.get(ck):
                context["currency"] = obj.get(ck)
        if looks_like_financial_record(obj):
            yield obj, context, path or "root"
        for k, v in obj.items():
            yield from iter_financial_records(
                v, context, (path + "/" + str(k)) if path else str(k)
            )
    elif isinstance(obj, list):
        for i, x in enumerate(obj):
            yield from iter_financial_records(x, context, path + "[" + str(i) + "]")


def copy_record_scalars(dst, rec):
    mapping = {
        "vault_type": "vaultType",
        "bank_name": "bankName",
        "account_ref": "accountRef",
        "treasury_account_id": "treasuryAccountId",
        "settlement_account_id": "settlementAccountId",
        "nostro_account_id": "nostroAccountId",
        "vostro_account_id": "vostroAccountId",
        "liquidity_pool_id": "liquidityPoolId",
        "bank_pairing_id": "bankPairingId",
        "edge_node_id": "edgeNodeId",
        "peer_edge_id": "peerEdgeId",
        "swift_bic": "swiftBic",
        "multi_sig_threshold": "multiSigThreshold",
        "authorized_signers": "authorizedSigners",
        "total_capacity": "totalCapacity",
        "total_balance": "totalBalance",
        "account_number": "accountNumber",
        "account_id": "accountId",
        "account_holder": "accountHolder",
        "account_name": "accountName",
    }
    for k, v in rec.items():
        if not scalarish(v):
            continue
        key = mapping.get(k, k)
        if key not in dst or dst.get(key) in (None, "", NOT_EV):
            dst[key] = v
    return dst


def vault_code_tokens(target):
    codes = set()
    for bic in target.get("bics") or []:
        if len(str(bic)) >= 4:
            codes.add(str(bic).upper()[:4])
    for x in VAULT_CODE_ALIASES.get(target["slug"], []):
        codes.add(x.upper())
    return codes


def all_foreign_vault_codes(target):
    own = vault_code_tokens(target)
    out = set()
    for t in TARGETS:
        if t["slug"] == target["slug"]:
            continue
        out.update(vault_code_tokens(t))
    return out - own


def vault_id_foreign(vid, target):
    if not vid:
        return False
    tokens = set(x for x in re.split(r"[^A-Z0-9]+", str(vid).upper()) if x)
    own = vault_code_tokens(target)
    if tokens & own:
        return False
    return bool(tokens & all_foreign_vault_codes(target))


def process_vault_record(rec, context, src, target, data):
    currency = first_present(rec, ("currency", "ccy")) or context.get("currency") or ""
    if not currency:
        infer_currency_from_keyed_amounts(rec)
        currency = rec.get("currency") or ""
    balances = balance_fields(rec)
    balance_text = ""
    account_balance_text = ""
    if balances:
        bk, bv = balances[0]
        balance_text = str(bk) + ": " + moneyish(bv, currency)
        account_balance_text = balance_text
        norm_balance_key = re.sub(r"[^a-z0-9]", "", str(bk).lower())
        if norm_balance_key.startswith("seededbalance") and first_present(
            rec, ("masterVault", "centralBankMasterVault", "omega777MasterVault")
        ):
            account_balance_text = ""
    vid = first_present(
        rec,
        (
            "vault_id",
            "vaultId",
            "masterVault",
            "centralBankMasterVault",
            "pairedVaultId",
            "omega777MasterVault",
            "vault",
        ),
    )
    acct = first_present(
        rec,
        (
            "accountNumber",
            "account_ref",
            "accountRef",
            "nostro",
            "nostro_ref",
            "nostroRef",
            "pairedWallet",
        ),
    )
    if not acct and re.search(r"nostro|vostro", str(rec.get("role") or ""), re.I):
        acct = first_present(rec, ("id", "accountId", "account_id"))
    if vid and not vault_id_foreign(vid, target):
        ent = data["vaults"].setdefault(str(vid), {"vaultId": str(vid), "sources": []})
        copy_record_scalars(ent, rec)
        estate_pairing = first_present(
            rec,
            ("bank_pairing_id", "bankPairingId", "pairingId", "pairing_id", "pairing"),
        )
        rec_id = str(rec.get("id") or "")
        if (
            not estate_pairing
            and rec_id.upper().startswith("BAP-")
            and first_present(rec, ("nostro", "nostro_ref", "nostroRef"))
        ):
            estate_pairing = rec_id
        if estate_pairing and not ent.get("estatePairingId"):
            ent["estatePairingId"] = estate_pairing
        ent["source"] = ent.get("source") or src
        ent["evidenceType"] = "config vault/corridor topology"
        ent.setdefault("sources", []).append(src)
        if balance_text and not ent.get("declaredBalance"):
            ent["declaredBalance"] = (
                balance_text + " (registry-declared/seeded amount; not bank-confirmed)"
            )
        if acct and not ent.get("linkedAccount"):
            ent["linkedAccount"] = acct
    if (
        acct
        or first_present(
            rec,
            (
                "treasury_account_id",
                "treasuryAccountId",
                "settlement_account_id",
                "settlementAccountId",
                "nostro_account_id",
                "nostroAccountId",
                "accountId",
            ),
        )
        or (
            re.search(r"nostro|vostro", str(rec.get("role") or ""), re.I)
            and first_present(rec, ("id",))
        )
    ):
        account_id = first_present(
            rec,
            (
                "treasuryAccountId",
                "treasury_account_id",
                "nostroAccountId",
                "nostro_account_id",
                "settlementAccountId",
                "settlement_account_id",
                "accountId",
                "account_id",
            ),
        )
        if not account_id and re.search(
            r"nostro|vostro", str(rec.get("role") or ""), re.I
        ):
            account_id = first_present(rec, ("id",))
        key = (
            str(account_id)
            if pending_account_reference(acct) and account_id
            else str(acct or account_id)
        )
        ent = data["accounts"].setdefault(key, {"accountNumber": key, "sources": []})
        account_rec = rec
        if first_present(
            rec, ("masterVault", "centralBankMasterVault", "omega777MasterVault")
        ):
            account_rec = dict(rec)
            for bk in list(account_rec):
                if re.sub(r"[^a-z0-9]", "", str(bk).lower()).startswith(
                    "seededbalance"
                ):
                    account_rec.pop(bk, None)
        copy_record_scalars(ent, account_rec)
        estate_pairing = first_present(
            rec,
            ("bank_pairing_id", "bankPairingId", "pairingId", "pairing_id", "pairing"),
        )
        rec_id = str(rec.get("id") or "")
        if (
            not estate_pairing
            and rec_id.upper().startswith("BAP-")
            and first_present(rec, ("nostro", "nostro_ref", "nostroRef"))
        ):
            estate_pairing = rec_id
        if estate_pairing and not ent.get("estatePairingId"):
            ent["estatePairingId"] = estate_pairing
        if account_id and not ent.get("accountId"):
            ent["accountId"] = account_id
        if acct and not ent.get("accountNumber"):
            ent["accountNumber"] = acct
        ent["source"] = ent.get("source") or src
        ent["evidenceType"] = "config vault/corridor topology"
        ent.setdefault("sources", []).append(src)
        if account_balance_text and not ent.get("declaredBalance"):
            ent["declaredBalance"] = (
                account_balance_text
                + " (registry-declared/seeded amount; not bank-confirmed)"
            )
        if currency and not ent.get("currency"):
            ent["currency"] = currency
    member_vaults = rec.get("vaults")
    if isinstance(member_vaults, list):
        member_pairing = first_present(
            rec,
            ("bank_pairing_id", "bankPairingId", "pairingId", "pairing_id", "pairing"),
        )
        for member_vault in member_vaults:
            if not scalarish(member_vault) or vault_id_foreign(member_vault, target):
                continue
            mv = data["vaults"].setdefault(
                str(member_vault), {"vaultId": str(member_vault), "sources": []}
            )
            mv["role"] = mv.get("role") or "global nostro estate member vault"
            mv["currency"] = mv.get("currency") or currency
            mv["linkedAccount"] = mv.get("linkedAccount") or acct
            mv["estatePairingId"] = mv.get("estatePairingId") or member_pairing
            mv["source"] = mv.get("source") or src
            mv["evidenceType"] = (
                mv.get("evidenceType") or "config vault/corridor topology"
            )
            if src not in mv.setdefault("sources", []):
                mv["sources"].append(src)
    pool = first_present(rec, ("liquidity_pool_id", "liquidityPoolId"))
    if pool:
        data["pools"].append(
            {
                "poolId": pool,
                "source": src,
                "evidenceType": "config vault/corridor topology",
                "accountNumber": acct,
                "currency": currency,
                "status": rec.get("state") or rec.get("status"),
            }
        )
    od = first_present(rec, ("overdraft_limit", "overdraftLimit"))
    if od not in (None, "", 0, "0"):
        data["creditLines"].append(
            {
                "accountNumber": acct or NOT_EV,
                "accountId": first_present(
                    rec,
                    (
                        "treasury_account_id",
                        "treasuryAccountId",
                        "accountId",
                        "account_id",
                    ),
                )
                or NOT_EV,
                "currency": currency,
                "creditLineType": "VAULT_CORRIDOR_OVERDRAFT_LIMIT",
                "creditLineAmount": od,
                "overdraftLimit": od,
                "pairingId": first_present(
                    rec,
                    (
                        "bank_pairing_id",
                        "bankPairingId",
                        "pairingId",
                        "pairing_id",
                        "pairing",
                    ),
                )
                or data.get("pairing", {}).get("pairingId", NOT_EV),
                "vaultId": vid or NOT_EV,
                "status": "CONFIG VAULT/CORRIDOR LIMIT ONLY - BANK CONFIRMATION NOT EVIDENCED",
                "source": src,
                "evidenceType": "config vault/corridor overdraft limit",
            }
        )


def extract_config_vaults(target, data):
    root = os.path.join(ROOT, "config", "vaults")
    if not os.path.isdir(root):
        return
    for fn in sorted(os.listdir(root)):
        if not fn.lower().endswith((".yaml", ".yml", ".json")):
            continue
        p = os.path.join(root, fn)
        try:
            raw = open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        if not target_matches_text(fn + "\n" + raw, target):
            continue
        d = load_json(p) if fn.lower().endswith(".json") else load_yaml(p)
        if not isinstance(d, dict):
            continue
        src = rel(p)
        used = False
        for rec, context, path in iter_financial_records(d):
            if record_matches_target(rec, target, context):
                process_vault_record(rec, context, src, target, data)
                used = True
        if used:
            data["source_files"].append(src)


def extract_global_nostro_accounts(target, data):
    p = os.path.join(ROOT, "config", "nostro", "nostro-accounts-global.yaml")
    if not os.path.exists(p):
        return
    d = load_yaml(p)
    if not isinstance(d, dict):
        return
    target_bics = {str(x).upper() for x in target.get("bics") or []}
    records = []
    for rec in d.get("nostroAccounts") or []:
        if not isinstance(rec, dict):
            continue
        hay = " ".join(
            str(rec.get(k) or "") for k in ("bankCode", "bankName", "swiftCode")
        )
        if str(
            rec.get("swiftCode") or ""
        ).upper() in target_bics or target_matches_text(hay, target):
            records.append(rec)
    if not records:
        return
    src = rel(p)
    data["source_files"].append(src)
    for rec in records:
        nostro_id = str(rec.get("nostroId") or "")
        if not nostro_id:
            continue
        account_number = rec.get("accountNumber")
        display_account = (
            str(account_number)
            if account_number and not pending_account_reference(account_number)
            else nostro_id
        )
        ent = data["accounts"].setdefault(
            nostro_id, {"accountNumber": display_account, "sources": []}
        )
        q = {
            "accountId": nostro_id,
            "nostro": nostro_id,
            "accountNumber": display_account,
            "accountType": rec.get("accountType") or "NOSTRO",
            "bank": rec.get("bankName"),
            "swift": rec.get("swiftCode"),
            "currency": rec.get("currency"),
            "country": rec.get("country"),
            "region": rec.get("region"),
            "status": rec.get("status"),
            "reconciliationMode": rec.get("reconciliationMode"),
            "settlementWindow": rec.get("settlementWindow"),
            "corridorVaultId": rec.get("corridorVaultId"),
            "pairedVaultId": rec.get("pairedVaultId"),
            "estatePairingId": rec.get("canonicalPairingId"),
            "smbcPairingId": rec.get("smbcPairingId"),
            "declaredBalance": rec.get("declaredBalance"),
            "evidenceType": "global nostro account registry",
            "source": src,
        }
        merge_account(ent, q)
        if src not in ent.setdefault("sources", []):
            ent["sources"].append(src)
        for signer in rec.get("authorizedSigners") or []:
            data["signatories"].append(
                {
                    "kind": "config declared nostro authorized signer",
                    "name": str(signer),
                    "title": NOT_EV,
                    "role": "authorized signer for "
                    + nostro_id
                    + " (registry declaration; not a bank-side signature)",
                    "signatureId": NOT_EV,
                    "source": src,
                }
            )
        for vid, role in (
            (rec.get("corridorVaultId"), "nostro corridor vault"),
            (rec.get("pairedVaultId"), "cross-paired corridor vault"),
        ):
            if vid:
                v = data["vaults"].setdefault(
                    str(vid), {"vaultId": str(vid), "sources": []}
                )
                v["role"] = v.get("role") or role
                v["currency"] = v.get("currency") or rec.get("currency")
                v["source"] = v.get("source") or src
                v["evidenceType"] = (
                    v.get("evidenceType") or "global nostro account registry"
                )
                if src not in v.setdefault("sources", []):
                    v["sources"].append(src)


def extract_config_accounts(target, data):
    for p in config_file_candidates(target):
        if not os.path.exists(p):
            continue
        src = rel(p)
        data["source_files"].append(src)
        d = load_yaml(p)
        for rec in extract_profile_records(d, src, target, data):
            data["bankProfiles"].append(rec)
            if rec.get("overdraftAllowed") is True and rec.get(
                "overdraftLimit"
            ) not in (None, "", 0, "0"):
                data["creditLines"].append(
                    {
                        "accountNumber": NOT_EV,
                        "accountId": str(rec.get("bankCode") or target["slug"])
                        + "-PROFILE",
                        "currency": rec.get("baseCurrency"),
                        "creditLineType": "PROFILE_OVERDRAFT_LIMIT",
                        "creditLineAmount": rec.get("overdraftLimit"),
                        "overdraftLimit": rec.get("overdraftLimit"),
                        "pairingId": data.get("pairing", {}).get("pairingId", NOT_EV),
                        "vaultId": NOT_EV,
                        "status": "CONFIG PROFILE ONLY - BANK CONFIRMATION NOT EVIDENCED",
                        "source": src,
                        "evidenceType": "config bank profile overdraft limit",
                    }
                )
        add_config_signatories(d, src, data)
        lp = d.get("liquidityPool") or {}
        if lp:
            q = dict(lp)
            q["source"] = src
            q["evidenceType"] = "config account topology"
            data["pools"].append(q)
            if lp.get("vaultId"):
                data["vaults"].setdefault(
                    lp["vaultId"],
                    {
                        "vaultId": lp["vaultId"],
                        "source": src,
                        "role": "liquidity pool / corridor vault",
                        "evidenceType": "config account topology",
                    },
                )
        for cl in d.get("creditLines") or []:
            q = dict(cl)
            q["source"] = src
            q["evidenceType"] = "config credit-line topology"
            data["creditLines"].append(q)
            if cl.get("vaultId"):
                data["vaults"].setdefault(
                    cl["vaultId"],
                    {
                        "vaultId": cl["vaultId"],
                        "source": src,
                        "role": "credit line vault",
                        "evidenceType": "config account topology",
                    },
                )
        for a in d.get("accounts") or []:
            q = enrich_config_account(dict(a))
            q["source"] = src
            q["evidenceType"] = "config account topology"
            if pending_account_reference(q.get("accountNumber")) and q.get("accountId"):
                key = str(q.get("accountId"))
            else:
                key = str(
                    q.get("accountNumber")
                    or q.get("hostAccountNumber")
                    or q.get("accountId")
                    or ""
                )
            if key:
                data["accounts"].setdefault(key, {"accountNumber": key, "sources": []})
                merge_account(data["accounts"][key], q)
                data["accounts"][key]["sources"].append(src)
            if q.get("overdraftAllowed") is True and q.get("overdraftLimit") not in (
                None,
                "",
                0,
                "0",
            ):
                data["creditLines"].append(
                    {
                        "accountNumber": q.get("accountNumber") or NOT_EV,
                        "accountId": q.get("accountId") or key,
                        "currency": q.get("currency") or d.get("baseCurrency"),
                        "creditLineType": "ACCOUNT_OVERDRAFT_LIMIT",
                        "creditLineAmount": q.get("overdraftLimit"),
                        "overdraftLimit": q.get("overdraftLimit"),
                        "pairingId": q.get("pairingId")
                        or data.get("pairing", {}).get("pairingId", NOT_EV),
                        "vaultId": q.get("vaultId")
                        or q.get("corridorVaultId")
                        or NOT_EV,
                        "status": "CONFIG ACCOUNT LIMIT ONLY - BANK CONFIRMATION NOT EVIDENCED",
                        "source": src,
                        "evidenceType": "config account overdraft limit",
                    }
                )
            for signer in q.get("authorizedSigners") or []:
                data["signatories"].append(
                    {
                        "kind": "account authorized signer",
                        "name": str(signer),
                        "title": NOT_EV,
                        "role": "authorized signer",
                        "signatureId": NOT_EV,
                        "source": src,
                    }
                )
            for vk in ("vaultId", "corridorVaultId"):
                if q.get(vk):
                    data["vaults"].setdefault(
                        q[vk],
                        {
                            "vaultId": q[vk],
                            "source": src,
                            "role": "account corridor vault",
                            "evidenceType": "config account topology",
                        },
                    )


_EDGE_BANKDIRS = None
_PDF_TEXT_CACHE = {}
_ISO_BIC_INDEX = None
_ISO_BIC_LOCK = threading.Lock()


def edge_bankdirs():
    global _EDGE_BANKDIRS
    if _EDGE_BANKDIRS is not None:
        return _EDGE_BANKDIRS
    bed = os.path.join(ROOT, "bank_edge_docs_all")
    found = []
    if os.path.isdir(bed):
        for region in os.listdir(bed):
            rp = os.path.join(bed, region)
            if not os.path.isdir(rp):
                continue
            for country in os.listdir(rp):
                cp = os.path.join(rp, country)
                if not os.path.isdir(cp):
                    continue
                for bankdir in os.listdir(cp):
                    bp = os.path.join(cp, bankdir)
                    if os.path.isdir(bp):
                        found.append((bankdir, os.path.relpath(bp, ROOT)))
    _EDGE_BANKDIRS = found
    return found


def discover_edge_dirs(target):
    return [
        relpath
        for bankdir, relpath in edge_bankdirs()
        if target_matches_text(bankdir, target)
    ]


def extract_bank_edge(target, data):
    pdfs = []
    edge_dirs = (
        target.get("edgeDirs")
        or EDGE_DIR_OVERRIDES.get(target["slug"])
        or discover_edge_dirs(target)
    )
    for d in edge_dirs:
        root = os.path.join(ROOT, d)
        if not os.path.isdir(root):
            data["warnings"].append("bank-edge directory not found: " + d)
            continue
        for dp, dn, fn in os.walk(root):
            for f in fn:
                if f.lower().endswith(".pdf"):
                    pdfs.append(os.path.join(dp, f))
    for p in sorted(pdfs):
        lower = os.path.basename(p).lower()
        if "_statement_" in lower:
            kind = "statement"
        elif "accountconfirmation" in lower:
            kind = "account-confirmation"
        elif "vault_summary" in lower:
            kind = "vault-summary"
        elif "vaultconfirmation" in lower:
            kind = "vault-confirmation"
        elif "enablement" in lower:
            kind = "enablement-letter"
        else:
            kind = "bank-edge artifact"
        rec = parse_bank_edge_pdf(p, kind)
        rec["evidenceRef"] = evidence_ref(data, rec["source"])
        data["edgeArtifacts"].append(rec)
        data["source_files"].append(rec["source"])
        for s in rec.get("signatories") or []:
            data["signatories"].append(s)
        if kind in ("statement", "account-confirmation"):
            acct = rec.get("accountNumber", "")
            if acct:
                ent = data["accounts"].setdefault(
                    acct, {"accountNumber": acct, "sources": []}
                )
                merge_account(ent, rec)
                ent["sources"].append(rec["source"])
                if rec.get("vaultId"):
                    data["vaults"].setdefault(
                        rec["vaultId"],
                        {
                            "vaultId": rec["vaultId"],
                            "source": rec["source"],
                            "role": "bank-edge paired vault",
                            "evidenceType": "bank-edge statement/confirmation",
                        },
                    )
                if rec.get("liquidityPool"):
                    data["pools"].append(
                        {
                            "poolId": rec.get("liquidityPool"),
                            "source": rec["source"],
                            "evidenceType": "bank-edge statement/confirmation",
                            "accountNumber": acct,
                        }
                    )
                if rec.get("creditLine"):
                    data["creditLines"].append(
                        {
                            "accountNumber": acct,
                            "accountId": rec.get("accountNumber"),
                            "currency": rec.get("currency"),
                            "creditLineAmount": rec.get("creditLine"),
                            "overdraftLimit": NOT_EV,
                            "pairingId": data.get("pairing", {}).get(
                                "pairingId", NOT_EV
                            ),
                            "vaultId": rec.get("vaultId", NOT_EV),
                            "status": "EVIDENCED IN BANK-EDGE " + kind.upper(),
                            "source": rec["source"],
                            "evidenceType": "bank-edge " + kind,
                        }
                    )
        elif kind == "vault-summary":
            vid = rec.get("vaultId", "")
            if vid:
                v = data["vaults"].setdefault(vid, {"vaultId": vid, "sources": []})
                for k in (
                    "vaultType",
                    "custodian",
                    "bondType",
                    "insurance",
                    "authorizedSigners",
                    "multiSigThreshold",
                    "linkedAccounts",
                    "totalBalance",
                ):
                    if rec.get(k):
                        v[k] = rec[k]
                v["source"] = rec["source"]
                v["evidenceType"] = "bank-edge vault summary"
                v.setdefault("sources", []).append(rec["source"])
        elif kind == "enablement-letter":
            # The letters are signed by Bryan Maiden in the visible closing block.
            txt = pdftotext(p, True)
            if re.search(r"Kind regards,\s*\n\s*Bryan Maiden\s*\n\s*Director", txt):
                data["signatories"].append(
                    {
                        "kind": "letter author / officer",
                        "name": "Bryan Maiden",
                        "title": "Director -- Kore Collective Pty Ltd",
                        "role": "KoreNet Treasury Operations",
                        "signatureId": NOT_EV,
                        "source": rec["source"],
                    }
                )


def artifact_bic_matches(value, target):
    val = str(value or "").strip().upper()
    return any(
        val == str(b).upper()
        or (len(val) > len(str(b)) and val.startswith(str(b).upper()))
        for b in (target.get("bics") or [])
    )


def extract_structured_artifacts(target, data):
    """Bounded structured artifacts outside config/ that carry canonical operation evidence."""
    p = os.path.join(
        ROOT, "artifacts", "deutsche_bank_sovereign_vault_report_20251126_230100.json"
    )
    if os.path.exists(p):
        d = load_json(p)
        bank = d.get("bank") or {}
        if artifact_bic_matches(bank.get("swift_code"), target) or target_matches_text(
            str(bank.get("bank_name") or ""), target
        ):
            src = rel(p)
            data["source_files"].append(src)
            sv = d.get("sovereign_vault") or {}
            ca = d.get("corporate_account") or {}
            cur = sv.get("currency") or bank.get("currency") or ""
            vid = sv.get("vault_id")
            if vid and not vault_id_foreign(vid, target):
                v = data["vaults"].setdefault(
                    str(vid), {"vaultId": str(vid), "sources": []}
                )
                v.update({k: v.get(k) for k in ()})
                v["vaultType"] = v.get("vaultType") or sv.get("type")
                v["currency"] = v.get("currency") or cur
                v["status"] = v.get("status") or "ARTIFACT-DECLARED OPERATION RECORD"
                bal = amount_display(sv.get("balance"), cur)
                callable_amt = amount_display(sv.get("callable"), cur)
                if bal:
                    v["declaredBalance"] = (
                        bal
                        + (
                            "; callable facility: " + callable_amt
                            if callable_amt
                            else ""
                        )
                        + " (artifact-declared operation amount; not bank-confirmed)"
                    )
                v["source"] = v.get("source") or src
                v["evidenceType"] = "structured operation artifact"
                v.setdefault("sources", []).append(src)
            acct = ca.get("account_id")
            if acct:
                a = data["accounts"].setdefault(
                    str(acct), {"accountNumber": str(acct), "sources": []}
                )
                merge_account(
                    a,
                    {
                        "accountId": acct,
                        "accountHolder": bank.get("bank_name"),
                        "currency": ca.get("currency") or cur,
                        "creditLine": ca.get("credit_line"),
                        "status": "ARTIFACT-DECLARED OPERATION RECORD",
                        "source": src,
                        "evidenceType": "structured operation artifact",
                    },
                )
                a.setdefault("sources", []).append(src)
                data["creditLines"].append(
                    {
                        "accountNumber": acct,
                        "accountId": acct,
                        "currency": ca.get("currency") or cur,
                        "creditLineType": "SOVEREIGN_CORPORATE_CREDIT_LINE",
                        "creditLineAmount": ca.get("credit_line"),
                        "overdraftLimit": NOT_EV,
                        "pairingId": (d.get("pairing") or {}).get("pairing_id")
                        or NOT_EV,
                        "vaultId": vid or NOT_EV,
                        "status": "ARTIFACT-DECLARED OPERATION RECORD - BANK CONFIRMATION NOT EVIDENCED",
                        "source": src,
                        "evidenceType": "structured operation artifact",
                    }
                )
            data["instruments"].append(
                {
                    "instrumentContext": "sovereign vault / corporate credit-line operation artifact",
                    "bank": bank.get("bank_name"),
                    "swift": bank.get("swift_code"),
                    "bic": bank.get("swift_code"),
                    "currency": cur,
                    "source": src,
                    "sources": [src],
                    "identifiers": [
                        x
                        for x in (
                            vid,
                            acct,
                            (d.get("pairing") or {}).get("pairing_id"),
                            d.get("operation_kore_id"),
                        )
                        if x
                    ],
                    "evidenceLines": [
                        "sovereign vault balance: "
                        + (amount_display(sv.get("balance"), cur) or NOT_EV),
                        "callable facility: "
                        + (amount_display(sv.get("callable"), cur) or NOT_EV),
                        "corporate account limit: "
                        + (
                            amount_display(ca.get("limit"), ca.get("currency") or cur)
                            or NOT_EV
                        ),
                        "corporate credit line: "
                        + (
                            amount_display(
                                ca.get("credit_line"), ca.get("currency") or cur
                            )
                            or NOT_EV
                        ),
                    ],
                    "note": "Structured local operation artifact; amounts are artifact-declared and not bank-side confirmed spendable balances.",
                }
            )

    p = os.path.join(ROOT, "artifacts", "direct_db_vault_creation_report.json")
    if os.path.exists(p):
        d = load_json(p)
        src = rel(p)
        used = False
        for row in d.get("created_vaults") or []:
            vid = row.get("id")
            name = str(row.get("name") or "")
            if (
                not vid
                or vault_id_foreign(vid, target)
                or not target_matches_text(name + " " + str(vid), target)
            ):
                continue
            v = data["vaults"].setdefault(
                str(vid), {"vaultId": str(vid), "sources": []}
            )
            v["vaultType"] = v.get("vaultType") or row.get("type")
            v["currency"] = v.get("currency") or row.get("currency")
            v["status"] = (
                v.get("status")
                or "LOCAL VAULT CREATION REPORTED - BANK CONFIRMATION NOT EVIDENCED"
            )
            v["role"] = v.get("role") or name
            v["source"] = v.get("source") or src
            v["evidenceType"] = "structured vault creation artifact"
            v.setdefault("sources", []).append(src)
            used = True
        if used:
            data["source_files"].append(src)

    root = os.path.join(ROOT, "artifacts", "sovereign_credit_line_confirmations")
    if os.path.isdir(root):
        for dp, dn, fn in os.walk(root):
            for f in sorted(fn):
                if f != "credit_line_bank_confirmation.json":
                    continue
                p = os.path.join(dp, f)
                d = load_json(p)
                cl = d.get("creditLine") or {}
                bc = cl.get("bankConfirmation") or {}
                bank_name = bc.get("bankName") or cl.get("bankName")
                swift = bc.get("bankSwift") or cl.get("bankSwift")
                if not (
                    artifact_bic_matches(swift, target)
                    or target_matches_text(str(bank_name or ""), target)
                ):
                    continue
                src = rel(p)
                data["source_files"].append(src)
                cur = (
                    bc.get("currency") or cl.get("currency") or d.get("currency") or ""
                )
                acct = d.get("accountNumber") or bc.get("accountNumber") or NOT_EV
                payment_id = d.get("paymentId") or cl.get("creditLineId") or NOT_EV
                if acct != NOT_EV:
                    a = data["accounts"].setdefault(
                        str(acct), {"accountNumber": str(acct), "sources": []}
                    )
                    merge_account(
                        a,
                        {
                            "accountHolder": d.get("beneficiaryName"),
                            "currency": cur,
                            "status": "CREDIT-LINE/FINALITY ARTIFACT EVIDENCE - balance not evidenced",
                            "source": src,
                            "evidenceType": "sovereign credit-line confirmation artifact",
                        },
                    )
                    a.setdefault("sources", []).append(src)
                limit = bc.get("creditLimit") or cl.get("creditLimit")
                data["creditLines"].append(
                    {
                        "accountNumber": acct,
                        "accountId": payment_id,
                        "currency": cur,
                        "creditLineType": "SOVEREIGN_CREDIT_LINE_CONFIRMATION",
                        "creditLineAmount": limit,
                        "overdraftLimit": NOT_EV,
                        "pairingId": cl.get("creditLineId")
                        or bc.get("creditLineId")
                        or NOT_EV,
                        "vaultId": NOT_EV,
                        "status": str(bc.get("status") or "CREDIT_LINE_CONFIRMED")
                        + " / artifact evidence locator only",
                        "source": src,
                        "evidenceType": "sovereign credit-line confirmation artifact",
                    }
                )
                fin = d.get("finality") or {}
                seal = bc.get("sovereignSeal") or {}
                ids = [
                    str(x)
                    for x in (
                        cl.get("creditLineId"),
                        bc.get("confirmationId"),
                        bc.get("bankReference"),
                        fin.get("uetr"),
                        fin.get("postingRef"),
                        fin.get("certificateId"),
                        seal.get("sealId"),
                    )
                    if x
                ]
                ids += [
                    str(x)
                    for x in (bc.get("tokenIds") or cl.get("tokenIds") or [])
                    if str(x) not in ids
                ]
                lines = [
                    "bank: " + str(bank_name or NOT_EV),
                    "beneficiary: " + str(d.get("beneficiaryName") or NOT_EV),
                    "payment amount: "
                    + (amount_display(d.get("amount"), cur) or NOT_EV),
                    "credit limit: " + (amount_display(limit, cur) or NOT_EV),
                    "finality status: "
                    + str(fin.get("status") or NOT_EV)
                    + " / "
                    + str(fin.get("settlementFinality") or NOT_EV),
                    "bank reference / confirmation: "
                    + str(bc.get("bankReference") or NOT_EV)
                    + " / "
                    + str(bc.get("confirmationId") or NOT_EV),
                    "seal: "
                    + str(seal.get("sealId") or NOT_EV)
                    + " / "
                    + str(seal.get("status") or NOT_EV),
                ]
                data["instruments"].append(
                    {
                        "instrumentContext": "sovereign credit-line confirmation / beneficiary payment credit artifact",
                        "bank": bank_name,
                        "beneficiary_name": d.get("beneficiaryName"),
                        "swift": swift,
                        "bic": swift,
                        "currency": cur,
                        "account_ref": acct if acct != NOT_EV else None,
                        "source": src,
                        "sources": [src],
                        "identifiers": ids,
                        "evidenceLines": lines,
                        "note": "Credit-line/finality artifact locator only; not an account balance, clearing code, or payment authorisation.",
                    }
                )
                data["edgeArtifacts"].append(
                    {
                        "kind": "sovereign credit-line confirmation artifact",
                        "source": src,
                        "accountNumber": acct if acct != NOT_EV else "",
                        "bank": bank_name,
                        "swift": swift,
                        "currency": cur,
                        "status": bc.get("status"),
                        "verificationCode": bc.get("confirmationId")
                        or bc.get("bankReference"),
                        "documentHash": seal.get("sealHash"),
                        "sealId": seal.get("sealId"),
                        "authorizedBy": seal.get("authority"),
                        "responseStatus": bc.get("status"),
                        "signatories": [],
                    }
                )


def extract_beneficiary_evidence(target, data):
    root = os.path.join(ROOT, "config", "beneficiaries")
    if not os.path.isdir(root):
        return
    for fn in sorted(os.listdir(root)):
        if not fn.lower().endswith((".yaml", ".yml")):
            continue
        p = os.path.join(root, fn)
        d = load_yaml(p)
        if not isinstance(d, dict):
            continue
        beneficiary = d.get("beneficiary") or {}
        context_text = (
            fn
            + "\n"
            + json.dumps(beneficiary, default=str)
            + "\n"
            + json.dumps(d.get("provenance") or {}, default=str)
        )
        context_match = target_matches_text(context_text, target)
        if not context_match and not target_matches_text(
            open(p, encoding="utf-8", errors="ignore").read(), target
        ):
            continue
        src = rel(p)
        used = False
        for acct in d.get("accounts") or []:
            if not isinstance(acct, dict):
                continue
            acct_text = json.dumps(acct, default=str)
            direct_match = target_matches_text(acct_text, target)
            contextual_match = context_match and target_matches_text(
                str(acct.get("key") or "")
                + " "
                + str(acct.get("accountType") or "")
                + " "
                + str(acct.get("bank") or ""),
                target,
            )
            if not (direct_match or contextual_match):
                continue
            q = dict(acct)
            q["source"] = src
            q["evidenceType"] = "beneficiary receiving-account evidence"
            q["accountId"] = q.get("accountId") or q.get("key")
            q["status"] = (
                q.get("status")
                or q.get("provenance")
                or (d.get("provenance") or {}).get("verificationStatus")
                or d.get("status")
            )
            key = str(
                q.get("accountNumber")
                or q.get("iban")
                or q.get("wallet")
                or q.get("accountId")
                or ""
            )
            if key:
                ent = data["accounts"].setdefault(
                    key, {"accountNumber": key, "sources": []}
                )
                merge_account(ent, q)
                ent.setdefault("sources", []).append(src)
                used = True
        for entl in d.get("entitlements") or []:
            if not isinstance(entl, dict):
                continue
            if not (
                context_match
                or target_matches_text(json.dumps(entl, default=str), target)
            ):
                continue
            currency = entl.get("currency") or ""
            ids = [
                str(x)
                for x in (
                    entl.get("ref"),
                    entl.get("receivingVault"),
                    entl.get("pairedWallet"),
                    entl.get("jointEscrowVault"),
                )
                if x
            ]
            lines = [
                "beneficiary: "
                + str(
                    beneficiary.get("legalName")
                    or beneficiary.get("accountName")
                    or NOT_EV
                ),
                "amount: " + moneyish(entl.get("amount"), currency),
                "status: " + str(entl.get("status") or NOT_EV),
                "purpose: " + str(entl.get("purpose") or NOT_EV),
                "verification: "
                + str((d.get("provenance") or {}).get("verificationStatus") or NOT_EV),
            ]
            data["instruments"].append(
                {
                    "instrumentContext": "beneficiary entitlement / sovereign allocation receiving-vault evidence",
                    "bank": beneficiary.get("corridorBank")
                    or beneficiary.get("legalName"),
                    "beneficiary_name": beneficiary.get("legalName")
                    or beneficiary.get("accountName"),
                    "swift": beneficiary.get("corridorBic"),
                    "bic": beneficiary.get("corridorBic"),
                    "currency": currency,
                    "source": src,
                    "sources": [src],
                    "identifiers": ids,
                    "evidenceLines": lines,
                    "note": "Beneficiary/entitlement evidence only; it is not bank-side credit confirmation or spendability evidence.",
                }
            )
            for vk in ("receivingVault", "jointEscrowVault"):
                if entl.get(vk):
                    v = data["vaults"].setdefault(
                        entl[vk], {"vaultId": entl[vk], "sources": []}
                    )
                    v["source"] = v.get("source") or src
                    v["role"] = v.get("role") or (
                        "beneficiary entitlement receiving vault"
                        if vk == "receivingVault"
                        else "beneficiary joint escrow vault"
                    )
                    v["evidenceType"] = "beneficiary entitlement evidence"
                    v["currency"] = v.get("currency") or currency
                    v["declaredBalance"] = v.get("declaredBalance") or (
                        "allocation amount: "
                        + moneyish(entl.get("amount"), currency)
                        + " (declared entitlement; not bank-confirmed)"
                    )
                    v.setdefault("sources", []).append(src)
            used = True
        officer = d.get("bankOfficer") or {}
        if officer and (
            context_match
            or target_matches_text(json.dumps(officer, default=str), target)
        ):
            data["signatories"].append(
                {
                    "kind": "beneficiary bank officer",
                    "name": officer.get("name") or NOT_EV,
                    "title": officer.get("title") or NOT_EV,
                    "role": "bank officer / contact",
                    "signatureId": NOT_EV,
                    "source": src,
                }
            )
            used = True
        if beneficiary and (context_match or used):
            data["signatories"].append(
                {
                    "kind": "beneficiary counterparty",
                    "name": beneficiary.get("legalName")
                    or beneficiary.get("accountName")
                    or NOT_EV,
                    "title": beneficiary.get("trustStatus") or NOT_EV,
                    "role": "beneficiary / receiving counterparty",
                    "signatureId": NOT_EV,
                    "source": src,
                }
            )
            used = True
        if used:
            data["source_files"].append(src)


def extract_ncd_instruments(target, data):
    base = os.path.join(ROOT, "docs", "multi_bank_treasury_ncd")
    if not os.path.isdir(base):
        return
    pdf_matches = []
    for fn in sorted(os.listdir(base)):
        if fn.lower().endswith(".pdf") and target_matches_text(fn, target):
            pdf_matches.append(rel(os.path.join(base, fn)))
    for fn in sorted(os.listdir(base)):
        if not (fn.startswith("all_ncds") and fn.lower().endswith(".json")):
            continue
        p = os.path.join(base, fn)
        rows = load_json(p)
        if not isinstance(rows, list):
            continue
        src = rel(p)
        for item in rows:
            bank = item.get("bank") or {}
            isinrec = item.get("isin_record") or {}
            issuer = bank.get("bank_name") or isinrec.get("issuer") or ""
            swift = bank.get("swift_code") or isinrec.get("bank_swift") or ""
            matched = swift and swift.upper() in {
                str(x).upper() for x in target.get("bics") or []
            }
            if not matched:
                matched = target_matches_text(issuer, target)
            if not matched:
                continue
            terms = item.get("terms") or {}
            holder = item.get("holder") or {}
            clearstream = item.get("clearstream") or {}
            escrow = item.get("escrow") or {}
            currency = (
                terms.get("currency")
                or bank.get("currency")
                or isinrec.get("currency")
                or ""
            )
            principal = terms.get("principal") or isinrec.get("principal")
            ids = []
            for x in (
                item.get("ncd_id"),
                item.get("isin"),
                isinrec.get("coreledger_isin"),
                isinrec.get("registration_id"),
                isinrec.get("coreledger_ref"),
                isinrec.get("deposit_reference"),
                item.get("kore_id"),
                item.get("uetr"),
                item.get("vault_id"),
                isinrec.get("blockchain_anchor"),
            ):
                if x and str(x) not in ids:
                    ids.append(str(x))
            lines = [
                "issuer: " + str(issuer or NOT_EV),
                "holder: " + str(holder.get("name") or NOT_EV),
                "principal: " + moneyish(principal, currency),
                "interest rate / term: "
                + str(
                    terms.get("interest_rate_percent")
                    or isinrec.get("additional_data", {}).get("interest_rate")
                    or NOT_EV
                )
                + "% / "
                + str(
                    terms.get("term_years")
                    or isinrec.get("additional_data", {}).get("term_years")
                    or NOT_EV
                )
                + "y",
                "issue / maturity: "
                + str(terms.get("issue_date") or isinrec.get("issue_date") or NOT_EV)
                + " / "
                + str(
                    terms.get("maturity_date") or isinrec.get("maturity_date") or NOT_EV
                ),
                "annual interest / maturity value: "
                + moneyish(terms.get("annual_interest"), currency)
                + " / "
                + moneyish(terms.get("maturity_value"), currency),
                "depository: "
                + str(clearstream.get("depository_name") or NOT_EV)
                + " / "
                + str(clearstream.get("depository_code") or NOT_EV),
                "escrow: "
                + str(escrow.get("escrow_id") or NOT_EV)
                + " / signers "
                + str(escrow.get("required_signers") or NOT_EV)
                + " / roles "
                + join_compact(escrow.get("signer_roles") or []),
                "registry status: "
                + str(isinrec.get("status") or NOT_EV)
                + " / registry "
                + str(isinrec.get("registry") or NOT_EV),
                "structured source: " + src,
            ]
            if pdf_matches:
                lines.append(
                    "certificate/status PDF locators: " + "; ".join(pdf_matches)
                )
            rec = {
                "instrumentContext": "Negotiable Certificate of Deposit (NCD) / bank-issued treasury instrument",
                "bank": issuer,
                "beneficiaryBank": issuer,
                "swift": swift,
                "bic": swift,
                "currency": currency,
                "custodian": clearstream.get("depository_name"),
                "owner": holder.get("name"),
                "vault_id": item.get("vault_id"),
                "account_ref": isinrec.get("deposit_reference"),
                "state": isinrec.get("status"),
                "source": src,
                "sources": [src] + pdf_matches,
                "identifiers": ids,
                "evidenceLines": lines,
                "note": "Structured NCD registry evidence; certificate PDFs are corroborating document locators. Values are registry-evidenced instrument principal/interest, not bank-confirmed cash balances.",
            }
            data["instruments"].append(rec)
            data["source_files"].append(src)
            for pdf in pdf_matches:
                data["source_files"].append(pdf)
            if item.get("vault_id"):
                v = data["vaults"].setdefault(
                    item["vault_id"], {"vaultId": item["vault_id"], "sources": []}
                )
                v["source"] = v.get("source") or src
                v["role"] = v.get("role") or "NCD custody / settlement vault"
                v["evidenceType"] = "structured NCD registry"
                v["currency"] = v.get("currency") or currency
                v.setdefault("sources", []).append(src)


_INSTRUMENT_CORPUS = None


def get_instrument_corpus():
    """Load the small bounded instrument-evidence corpus once per process.

    The bulk config/accounts/correspondents tree is an ISO/BIC directory export, not
    instrument evidence; including it creates false file-level matches because bank
    names in that directory can contain words such as "bond".
    """
    global _INSTRUMENT_CORPUS
    if _INSTRUMENT_CORPUS is not None:
        return _INSTRUMENT_CORPUS
    scan_roots = [
        os.path.join(ROOT, "config", "accounts"),
        os.path.join(ROOT, "config", "vaults"),
        os.path.join(ROOT, "config", "pnr"),
        os.path.join(ROOT, "config", "instruments"),
        os.path.join(ROOT, "config", "beneficiaries"),
        os.path.join(ROOT, "docs", "financial-instruments"),
        os.path.join(ROOT, "docs", "multi_bank_treasury_ncd"),
    ]
    extra = [
        os.path.join(ROOT, "docs", "NOMFC_Investec_Primary_Node.md"),
        os.path.join(ROOT, "docs", "NOMFC_Vault_Account_Inventory.md"),
    ]
    files = []
    for sr in scan_roots:
        if not os.path.isdir(sr):
            continue
        for dp, dn, fn in os.walk(sr):
            dn[:] = [
                x
                for x in dn
                if x not in (".git", "node_modules", "bin", "obj", "correspondents")
            ]
            for f in fn:
                if f.lower().endswith((".yaml", ".yml", ".json", ".md", ".txt")) or (
                    sr.endswith("multi_bank_treasury_ncd")
                    and f.lower().endswith(".pdf")
                ):
                    files.append(os.path.join(dp, f))
    files += [p for p in extra if os.path.exists(p)]
    corpus = []
    for p in files:
        try:
            if os.path.getsize(p) > 900000:
                continue
            # PDF artifacts are retained as locators by filename/path. Their full text is
            # expensive to extract across the corpus and structured YAML/JSON carries the
            # authoritative instrument detail used for matching.
            txt = (
                ""
                if p.lower().endswith(".pdf")
                else open(p, encoding="utf-8", errors="ignore").read()
            )
            corpus.append((p, txt))
        except Exception:
            continue
    _INSTRUMENT_CORPUS = corpus
    return corpus


def extract_4one7_and_instruments(target, data):
    bics = set(target.get("bics") or [])
    # Structured NOMFC / 4one7 foundation allocation rows.
    pnr = os.path.join(ROOT, "config", "pnr", "4one7-infinity-foundation-accounts.yaml")
    if os.path.exists(pnr):
        d = load_yaml(pnr)
        src = rel(pnr)
        for row in d.get("globalFoundationBanks") or []:
            if row.get("swift") in bics:
                q = dict(row)
                q["instrumentContext"] = (
                    "NOMFC / The 4one7 Movement global foundation allocation"
                )
                q["source"] = src
                data["instruments"].append(q)
                data["source_files"].append(src)
                if row.get("corridor_vault_id"):
                    data["vaults"].setdefault(
                        row["corridor_vault_id"],
                        {
                            "vaultId": row["corridor_vault_id"],
                            "source": src,
                            "role": "NOMFC/4one7 corridor vault",
                            "evidenceType": "config/pnr structured allocation",
                        },
                    )
    # Structured 4one7 multi-currency vault cluster rows.
    vc = os.path.join(
        ROOT, "config", "vaults", "4one7-multi-currency-sovereign-vault-cluster.yaml"
    )
    if os.path.exists(vc):
        d = load_yaml(vc)
        src = rel(vc)
        for row in d.get("vaults") or []:
            rowtxt = json.dumps(row, default=str).lower()
            # Structured vault rows are attributed only by exact BIC evidence; a generic
            # name such as HSBC must not pull a different HSBC entity into this bank's schedule.
            if row.get("bic") in bics or any(str(b).lower() in rowtxt for b in bics):
                q = dict(row)
                q["instrumentContext"] = (
                    "4ONE7 multi-currency sovereign vault cluster / corridor item"
                )
                q["source"] = src
                data["instruments"].append(q)
                data["source_files"].append(src)
                if row.get("vault_id"):
                    data["vaults"].setdefault(
                        row["vault_id"],
                        {
                            "vaultId": row["vault_id"],
                            "source": src,
                            "role": row.get("role", NOT_EV),
                            "evidenceType": "4one7 vault cluster",
                            "currency": row.get("currency"),
                            "custodian": row.get("custodian"),
                        },
                    )
    # Broader indexed evidence inventory. This does not infer values; it records matching artifacts and extracted locators/roles.
    inst_re = re.compile(r"(kbond|korebond|k-bond|bond|instrument|nomfc|4one7)", re.I)
    id_re = re.compile(
        r"\b(?:KBOND|KOREBOND|K-BOND|BOND|INSTR|NOMFC|4ONE7)[-A-Z0-9/]{2,}\b", re.I
    )
    acct_re = re.compile(
        r"\b(?:\d{8,20}|[A-Z]{4}[A-Z0-9]{4,7}[-A-Z0-9]{4,}|[A-Z]{2}\d{2}[A-Z0-9]{10,30})\b"
    )
    seen_sources = set((x.get("source") or "") for x in data["instruments"])
    for p, txt in get_instrument_corpus():
        hay = os.path.basename(p) + "\n" + txt
        if not target_matches_text(hay, target) or not inst_re.search(hay):
            continue
        src = rel(p)
        if src in seen_sources:
            continue
        ids = list(dict.fromkeys((id_re.findall(txt) + acct_re.findall(txt))))[:40]
        interesting = []
        for line in txt.splitlines():
            if re.search(
                r"beneficiar|custodian|signer|signator|officer|owner|vault|bic|swift|account|balance|amount",
                line,
                re.I,
            ):
                s = line.strip(" -\t")
                if s and len(interesting) < 18:
                    interesting.append(s[:180])
        data["instruments"].append(
            {
                "instrumentContext": "bank-linked bond/instrument/KBOND/NOMFC/4one7 evidence inventory (file-level evidence; values not inferred)",
                "source": src,
                "identifiers": ids,
                "evidenceLines": interesting,
                "note": "Included regardless of beneficiary/custodian/name where the artifact references this institution.",
            }
        )
        data["source_files"].append(src)
        seen_sources.add(src)


def iso_bic_index():
    """ISO 9362 correspondent-directory BIC lookup bundled in the repository."""
    global _ISO_BIC_INDEX
    if _ISO_BIC_INDEX is not None:
        return _ISO_BIC_INDEX
    with _ISO_BIC_LOCK:
        if _ISO_BIC_INDEX is not None:
            return _ISO_BIC_INDEX
        out = {}
        root = os.path.join(ROOT, "config", "accounts", "correspondents")
        if os.path.isdir(root):
            for fn in sorted(os.listdir(root)):
                if not fn.lower().endswith(".json"):
                    continue
                p = os.path.join(root, fn)
                # Avoid a 30MB JSON parse per run: the ISO export has a stable
                # top-level "BIC": {"bankName": ... shape, so a bounded regex
                # lookup is sufficient for evidence validation.
                try:
                    raw = open(p, encoding="utf-8-sig", errors="ignore").read()
                except Exception:
                    continue
                for m in re.finditer(
                    r'"([A-Z0-9]{8,11})"\s*:\s*\{\s*"bankName"\s*:\s*"([^"]+)"', raw
                ):
                    out[m.group(1).upper()] = {
                        "bankName": m.group(2),
                        "source": "config/accounts/correspondents/" + fn,
                    }
        _ISO_BIC_INDEX = out
        return out


def audit_target_bics(target, data):
    target_bics = set(str(x).upper() for x in target.get("bics") or [])
    iso = iso_bic_index()
    audit = []
    for bic in data.get("bics") or []:
        key = str(bic).upper()
        hit = iso.get(key)
        origin = (
            "generator target list"
            if key in target_bics
            else "USETTL registry / extracted evidence"
        )
        if hit:
            status = "ISO 9362 correspondent directory match: " + str(
                hit.get("bankName") or NOT_EV
            )
            source = hit.get("source")
            if source:
                data["source_files"].append(source)
        else:
            status = (
                "NOT IN ISO 9362 CORRESPONDENT DIRECTORY - retained only because evidenced in "
                + origin
            )
            source = ""
        audit.append({"bic": key, "origin": origin, "status": status, "source": source})
    data["bicAudit"] = audit


def extract_onboarding_docs(target, data):
    """Include repository-resident bank onboarding documentation as readiness evidence.

    These packages deliberately contain placeholders rather than bank identifiers. They
    therefore become bank-profile/readiness evidence only; they must not create account,
    balance, credential, signatory, or payment authorisation rows.
    """
    dirname = ONBOARDING_DOC_DIRS.get(target["slug"])
    if not dirname:
        return
    base = os.path.join(ROOT, "docs", "bank-onboarding", dirname)
    if not os.path.isdir(base):
        return
    files = [
        os.path.join(base, f)
        for f in sorted(os.listdir(base))
        if f.lower().endswith((".md", ".yaml", ".json", ".txt"))
    ]
    if not files:
        return
    texts = {}
    for pth in files:
        try:
            if os.path.getsize(pth) > 500000:
                continue
            txt = open(pth, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        src = rel(pth)
        texts[src] = txt
        data["source_files"].append(src)
    if not texts:
        return
    combined = "\n".join(texts.values())
    if target["slug"] == "us-bank":
        placeholders = []
        for m in re.finditer(r"<(USBANK_[A-Z0-9_]+)>", combined):
            valx = "<" + m.group(1) + ">"
            if valx not in placeholders:
                placeholders.append(valx)
        rails = []
        for label, pattern in [
            ("ACH", r"\bACH\b"),
            ("Fedwire", r"Fedwire"),
            ("CHIPS", r"\bCHIPS\b"),
            ("SWIFT GPI / ISO 20022 pacs.008", r"pacs\.008|SWIFT_GPI"),
            ("ISO 20022 pacs.002 status reporting", r"pacs\.002"),
        ]:
            if re.search(pattern, combined, re.I):
                rails.append(label)
        payment_src = rel(os.path.join(base, "02-payment-rails.md"))
        if payment_src not in texts:
            payment_src = sorted(texts)[0]
        host = (
            "usbank.bank.korenet.cloud"
            if "usbank.bank.korenet.cloud" in combined
            else NOT_EV
        )
        status = (
            "PENDING_ONBOARDING_APPROVAL"
            if "PENDING_ONBOARDING_APPROVAL" in combined
            else NOT_EV
        )
        data["bankProfiles"].append(
            {
                "source": payment_src,
                "profileType": "bank tenant onboarding documentation",
                "bankCode": "USBANK",
                "bankName": target["name"],
                "swiftCode": (target.get("bics") or [NOT_EV])[0],
                "deploymentState": status,
                "productionEnabled": False,
                "baseCurrency": NOT_EV,
                "rails": rails,
                "requiredBankInputs": (
                    ", ".join(placeholders) if placeholders else NOT_EV
                ),
                "notes": "tenant host "
                + host
                + "; documentation states that BIC/ABA/account/API values are placeholders requiring operator and counterparty verification, and that no credentials, accounts, or balances are confirmed",
                "evidenceType": "docs/bank-onboarding readiness package",
            }
        )


def infer_currency_from_keyed_amounts(rec):
    """Use explicit currency-suffixed evidence keys such as balanceUsd as currency evidence."""
    if rec.get("currency"):
        return
    valid = {
        "AED",
        "AUD",
        "CAD",
        "CHF",
        "CNY",
        "EUR",
        "GBP",
        "JPY",
        "KES",
        "NGN",
        "SZL",
        "UGX",
        "USD",
        "ZAR",
    }
    for k in rec.keys():
        m = re.search(r"(?:balance|amount|capacity)([a-z]{3})$", str(k), re.I)
        if m and m.group(1).upper() in valid:
            rec["currency"] = m.group(1).upper()
            return


def normalise_financial_evidence(target, data):
    collections = [
        data.get("accounts", {}).values(),
        data.get("vaults", {}).values(),
        data.get("creditLines", []),
        data.get("pools", []),
        data.get("instruments", []),
    ]
    for coll in collections:
        for rec in coll:
            if isinstance(rec, dict):
                infer_currency_from_keyed_amounts(rec)
    vaults = data.get("vaults", {})
    srcs = set(data.get("source_files") or [])
    has_us_estate = any("omega777-us-nostro-estate" in str(x) for x in srcs)
    if has_us_estate and "SOV-USD-GLOBAL-EST" in vaults:
        data["estateNotice"] = (
            "SOV-USD-GLOBAL-EST and legacy NOSTRO-USD-Gnn locators are shared/historical global-estate evidence. "
            "omega777-us-nostro-estate states that it supersedes SOV-USD-GLOBAL-EST for the 20 re-paired US-member USD vaults; "
            "the global masterBalance is therefore not a bank-specific balance for this institution."
        )
    global_estates = sorted(
        str(vid) for vid in vaults if re.fullmatch(r"SOV-[A-Z]{3}-GLOBAL-EST", str(vid))
    )
    if global_estates and not data.get("estateNotice"):
        data["estateNotice"] = (
            ", ".join(global_estates)
            + " and legacy NOSTRO-CCY-Gnn locators are shared global-estate registry/internal-ledger evidence spanning multiple banks; "
            "the global masterBalance is not a bank-specific balance for this institution."
        )


def extract_onboarding_specs(target, data):
    """Extract structured config/onboarding/specs readiness evidence.

    These specs are onboarding/readiness topology only. PENDING_BANK_ISSUE values are
    preserved as pending inputs and are never promoted to evidenced bank account numbers,
    credentials, balances, or bank confirmations.
    """
    root = os.path.join(ROOT, "config", "onboarding", "specs")
    if not os.path.isdir(root):
        return
    for fn in sorted(os.listdir(root)):
        if not fn.lower().endswith((".yaml", ".yml", ".json")):
            continue
        p = os.path.join(root, fn)
        try:
            raw = open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        if not target_matches_text(fn + "\n" + raw, target):
            continue
        d = load_json(p) if fn.lower().endswith(".json") else load_yaml(p)
        if not isinstance(d, dict):
            continue
        src = rel(p)
        bank = d.get("bank") or {}
        bank_hay = " ".join(
            str(bank.get(k) or "") for k in ("code", "name", "swiftCode", "bic")
        )
        if not target_matches_text(bank_hay, target) and str(
            bank.get("swiftCode") or bank.get("bic") or ""
        ).upper() not in {str(x).upper() for x in target.get("bics") or []}:
            continue
        vault = d.get("vault") or {}
        nostro = d.get("nostro") or {}
        beneficiary = d.get("beneficiary") or {}
        pending = []
        for label, valx in [
            ("nostro account", nostro.get("accountNumber")),
            ("beneficiary account", beneficiary.get("accountNumber")),
        ]:
            if valx not in (None, ""):
                pending.append(label + ": " + str(valx))
        status_bits = []
        if vault.get("status"):
            status_bits.append("vault " + str(vault.get("status")))
        if nostro.get("status"):
            status_bits.append("nostro " + str(nostro.get("status")))
        if beneficiary:
            status_bits.append(
                "beneficiary verified "
                + str(beneficiary.get("verified"))
                + " / trusted "
                + str(beneficiary.get("trusted"))
            )
        if "PENDING_BANK_ISSUE" in raw:
            status_bits.append(
                "bank-side account, IBAN, and API credentials remain pending bank issue; not evidenced"
            )
        data["bankProfiles"].append(
            {
                "source": src,
                "profileType": "bank onboarding specification",
                "bankCode": bank.get("code"),
                "bankName": bank.get("name"),
                "swiftCode": bank.get("swiftCode"),
                "ledgerModelType": bank.get("ledgerModelType"),
                "baseCurrency": bank.get("baseCurrency"),
                "deploymentState": vault.get("status") or nostro.get("status"),
                "prefundingRequired": bank.get("prefundingRequired"),
                "minimumBalance": bank.get("minimumBalance"),
                "rails": join_compact(d.get("rails"), 700),
                "pendingItems": join_compact(pending, 700),
                "notes": "; ".join(status_bits),
                "evidenceType": "config onboarding specification",
            }
        )
        data["source_files"].append(src)


def extract_structured(target):
    data = {
        "slug": target["slug"],
        "name": target["name"],
        "bics": list(target.get("bics") or []),
        "accounts": {},
        "creditLines": [],
        "vaults": {},
        "pools": [],
        "instruments": [],
        "edgeArtifacts": [],
        "signatories": [],
        "bankProfiles": [],
        "source_files": [],
        "warnings": [],
        "evidenceIndex": {},
        "bicAudit": [],
    }
    extract_pairing(target, data)
    extract_config_accounts(target, data)
    extract_config_vaults(target, data)
    extract_global_nostro_accounts(target, data)
    extract_onboarding_specs(target, data)
    extract_structured_artifacts(target, data)
    extract_bank_edge(target, data)
    extract_beneficiary_evidence(target, data)
    extract_ncd_instruments(target, data)
    extract_4one7_and_instruments(target, data)
    extract_onboarding_docs(target, data)
    # Dedupe signatories while retaining source references.
    sg = {}
    for s in data["signatories"]:
        key = (
            s.get("kind"),
            s.get("name"),
            s.get("title"),
            s.get("role"),
            s.get("signatureId"),
        )
        if key not in sg:
            q = dict(s)
            q["sources"] = []
            sg[key] = q
        sg[key]["sources"].append(s.get("source"))
    data["signatories"] = list(sg.values())
    # Add account officers/managers as signatory-adjacent evidence rows.
    existing = set(
        (s.get("kind"), s.get("name"), s.get("role")) for s in data["signatories"]
    )
    for a in data["accounts"].values():
        for key, kind in (
            ("relationshipManager", "relationship manager"),
            ("bankOfficer", "bank officer"),
        ):
            nm = a.get(key)
            if (
                nm
                and nm != NOT_EV
                and (kind, nm, "bank evidenced contact") not in existing
            ):
                data["signatories"].append(
                    {
                        "kind": kind,
                        "name": nm,
                        "title": NOT_EV,
                        "role": "bank evidenced contact",
                        "signatureId": NOT_EV,
                        "sources": a.get("sources") or [],
                    }
                )
                existing.add((kind, nm, "bank evidenced contact"))
    # Dedupe credit lines on the facility identity rather than the source JSON so
    # repeated config/profile representations do not appear as multiple facilities.
    clout, seen = [], set()
    for c in data["creditLines"]:
        key = tuple(
            str(c.get(k) or "")
            for k in (
                "accountNumber",
                "accountId",
                "currency",
                "creditLineAmount",
                "overdraftLimit",
                "vaultId",
                "creditLineType",
            )
        )
        if key not in seen:
            seen.add(key)
            clout.append(c)
    data["creditLines"] = clout
    iout, seen = [], set()
    for x in data["instruments"]:
        key = json.dumps(x, sort_keys=True, default=str)
        if key not in seen:
            seen.add(key)
            iout.append(x)
    data["instruments"] = iout
    bpout, seen = [], set()
    for x in data["bankProfiles"]:
        key = json.dumps(x, sort_keys=True, default=str)
        if key not in seen:
            seen.add(key)
            bpout.append(x)
    data["bankProfiles"] = bpout
    normalise_financial_evidence(target, data)
    audit_target_bics(target, data)
    data["source_files"] = list(dict.fromkeys(data["source_files"]))
    return data


def para(s, style):
    return Paragraph(esc(s), style)


def make_table(rows, widths, ss, tiny=False, header=True):
    style = ss["Micro"] if tiny else ss["Cell"]
    conv = []
    for ri, row in enumerate(rows):
        rowstyle = ss["CellBold"] if header and ri == 0 else style
        conv.append(
            [
                para(
                    c,
                    (
                        ss["CellSmall"]
                        if str(c) == NOT_EV and not (header and ri == 0)
                        else rowstyle
                    ),
                )
                for c in row
            ]
        )
    t = Table(
        conv,
        colWidths=widths,
        repeatRows=1 if header else 0,
        hAlign="LEFT",
        splitByRow=1,
    )
    st = [
        ("GRID", (0, 0), (-1, -1), 0.3, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
        ("TOPPADDING", (0, 0), (-1, -1), 2.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
    ]
    if header:
        st += [
            ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEAD),
            ("TEXTCOLOR", (0, 0), (-1, 0), INK),
        ]
    t.setStyle(TableStyle(st))
    return t


def kv_table(rows, ss, widths=(43 * mm, 117 * mm), header=True):
    body = []
    if header:
        body.append([para("Field", ss["CellBold"]), para("Value", ss["CellBold"])])
    body.extend([[para(k, ss["Cell"]), para(v, ss["Cell"])] for k, v in rows])
    t = Table(body, colWidths=widths, hAlign="LEFT", repeatRows=1 if header else 0)
    st = [
        ("GRID", (0, 0), (-1, -1), 0.3, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
    ]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), TABLE_HEAD))
    t.setStyle(TableStyle(st))
    return t


def draw_curved_text(
    canvas,
    text,
    cx,
    cy,
    radius,
    start_deg,
    end_deg,
    font_name,
    font_size,
    color,
    flip=False,
):
    import math

    if not text:
        return
    canvas.saveState()
    canvas.setFont(font_name, font_size)
    canvas.setFillColor(color)
    n = len(text)
    for i, ch in enumerate(text):
        ang = (
            (start_deg + end_deg) / 2.0
            if n == 1
            else start_deg + (end_deg - start_deg) * (float(i) / (n - 1))
        )
        rad = math.radians(ang)
        x = cx + radius * math.cos(rad)
        y = cy + radius * math.sin(rad)
        canvas.saveState()
        canvas.translate(x, y)
        canvas.rotate(ang + (90 if flip else -90))
        canvas.drawCentredString(0, 0, ch)
        canvas.restoreState()
    canvas.restoreState()


def draw_usettl_vector_seal(canvas, cx, cy, radius, docref, entity="USETTL"):
    """Vector reproduction of the circular gold USETTL seal in the canonical Deutsche register."""
    canvas.saveState()
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(2.2)
    canvas.circle(cx, cy, radius, stroke=1, fill=0)
    canvas.setLineWidth(0.75)
    canvas.circle(cx, cy, radius - 7.5, stroke=1, fill=0)
    canvas.setFillColor(PALE_GOLD)
    canvas.circle(cx, cy, radius * 0.43, stroke=0, fill=1)
    ring_text = (
        "KORENET USETTL CONSORTIUM " + chr(183) + " " + str(entity).upper() + " "
    )
    draw_curved_text(
        canvas, ring_text, cx, cy, radius - 7.5, 176, -164, "Georgia", 8.25, GOLD
    )
    canvas.setFillColor(GOLD)
    canvas.setFont("Georgia-Bold", 15.0)
    canvas.drawCentredString(cx, cy + 1.0, "USETTL")
    canvas.setFont("Georgia", 7.5)
    canvas.drawCentredString(cx, cy - 10.5, "SEALED")
    canvas.setFont("TimesNewRoman", 6.0)
    canvas.drawCentredString(cx, cy - 19.0, docref)
    canvas.restoreState()


def on_page(canvas, doc):
    width, height = A4
    canvas.saveState()
    # Canonical Deutsche register: a quiet double gold rule, no running masthead,
    # no raster crest, and no footer furniture.
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.75)
    canvas.rect(10.0 * mm, 10.0 * mm, width - 20.0 * mm, height - 20.0 * mm)
    canvas.setLineWidth(0.35)
    canvas.rect(11.2 * mm, 11.2 * mm, width - 22.4 * mm, height - 22.4 * mm)
    canvas.restoreState()


class CanonicalUsettlDocTemplate(SimpleDocTemplate):
    """SimpleDocTemplate with the seal drawn after page content, matching the canonical front overlay."""

    def afterPage(self):
        if self.page == 1:
            width, height = A4
            docref = getattr(self, "_usettl_docref", "USETTL")
            entity = getattr(self, "_usettl_seal_entity", "USETTL")
            draw_usettl_vector_seal(
                self.canv,
                width - 37.5 * mm,
                height - 49.5 * mm,
                18.0 * mm,
                docref,
                entity,
            )


def add_section(story, title, ss):
    story.append(Paragraph(esc(title), ss["Section"]))
    story.append(
        HRFlowable(
            width="100%", thickness=0.65, color=GOLD, spaceBefore=0, spaceAfter=4
        )
    )


def money_config_value(v, currency=""):
    if v in (None, ""):
        return NOT_EV
    try:
        n = float(v)
        return ((currency + " ") if currency else "") + format(n, ",.2f")
    except Exception:
        return str(v)


def make_pdf(data, stamp, issued):
    os.makedirs(OUTDIR, exist_ok=True)
    fn = (
        "USETTL_"
        + data["slug"].upper().replace("-", "_")
        + "_UNIFIED_STATEMENT_"
        + stamp
        + ".pdf"
    )
    out = os.path.join(OUTDIR, fn)
    ss = getSampleStyleSheet()
    ss.add(
        ParagraphStyle(
            name="CanonTitle",
            parent=ss["Title"],
            alignment=TA_CENTER,
            fontName="Georgia-Bold",
            fontSize=15.2,
            leading=18.5,
            textColor=INK,
            spaceAfter=2,
        )
    )
    ss.add(
        ParagraphStyle(
            name="CanonSub",
            parent=ss["Normal"],
            alignment=TA_CENTER,
            fontName="TimesNewRoman",
            fontSize=7.35,
            leading=9.1,
            textColor=MUTED,
            spaceAfter=1,
        )
    )
    ss.add(
        ParagraphStyle(
            name="IssueLine",
            parent=ss["Normal"],
            alignment=TA_CENTER,
            fontName="TimesNewRoman-Bold",
            fontSize=7.25,
            leading=8.8,
            textColor=POSITIVE,
            spaceAfter=1,
        )
    )
    ss.add(
        ParagraphStyle(
            name="BankLine",
            parent=ss["Normal"],
            alignment=TA_CENTER,
            fontName="TimesNewRoman",
            fontSize=7.45,
            leading=9.3,
            textColor=INK,
            spaceAfter=5,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Section",
            parent=ss["Heading2"],
            fontName="Georgia-Bold",
            fontSize=9.7,
            leading=11.8,
            textColor=INK,
            spaceBefore=9,
            spaceAfter=1,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Cell",
            parent=ss["Normal"],
            fontName="TimesNewRoman",
            fontSize=7.35,
            leading=9.3,
            textColor=INK,
        )
    )
    ss.add(
        ParagraphStyle(
            name="CellBold",
            parent=ss["Normal"],
            fontName="TimesNewRoman-Bold",
            fontSize=7.35,
            leading=9.3,
            textColor=INK,
        )
    )
    ss.add(
        ParagraphStyle(
            name="CellSmall",
            parent=ss["Normal"],
            fontName="TimesNewRoman",
            fontSize=6.2,
            leading=8.0,
            textColor=INK,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Micro",
            parent=ss["Normal"],
            fontName="Consolas",
            fontSize=5.9,
            leading=7.1,
            textColor=INK,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Notice",
            parent=ss["Normal"],
            fontName="TimesNewRoman",
            fontSize=7.0,
            leading=8.8,
            textColor=MUTED,
            spaceBefore=3,
            spaceAfter=4,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Provenance",
            parent=ss["Normal"],
            fontName="Consolas",
            fontSize=5.5,
            leading=6.8,
            textColor=MUTED,
            spaceBefore=3,
            spaceAfter=4,
        )
    )
    ss.add(
        ParagraphStyle(
            name="Stamp",
            parent=ss["Normal"],
            alignment=TA_CENTER,
            fontName="Georgia-Bold",
            fontSize=11.5,
            leading=14,
            textColor=GOLD,
        )
    )

    doc = CanonicalUsettlDocTemplate(
        out,
        pagesize=A4,
        rightMargin=24 * mm,
        leftMargin=24 * mm,
        topMargin=24 * mm,
        bottomMargin=17 * mm,
        title="USETTL Unified Bank Statement - " + data["name"],
        author="Kore Collective (Pty) Ltd",
    )
    bank_doc_code = (
        "USBANK" if data["slug"] == "us-bank" else data["slug"].split("-")[0].upper()
    )
    docref = "UST-" + bank_doc_code + "-ACCTS-" + stamp[:8]
    doc._usettl_docref = docref
    doc._usettl_seal_entity = (
        bank_doc_code
        if data["slug"] == "us-bank"
        else re.sub(r"[^A-Z0-9]+", "", data["name"].split()[0].upper())
    )
    story = []

    p = data.get("pairing", {}) or {}
    accounts = sorted(
        data["accounts"].values(), key=lambda a: str(a.get("accountNumber", ""))
    )
    vaults = sorted(data["vaults"].values(), key=lambda v: str(v.get("vaultId", "")))

    def evrefs(obj):
        return refs_for(data, obj.get("sources") or [obj.get("source")])

    def money_or_ne(v, currency=""):
        x = amount_display(v, currency or "")
        return x if x else NOT_EV

    def compact_join(items, sep=" / "):
        vals = []
        for x in items:
            if x in (None, "", NOT_EV):
                continue
            sx = str(x)
            if sx and sx not in vals:
                vals.append(sx)
        return sep.join(vals) if vals else NOT_EV

    def clean_declared(x):
        if not x:
            return ""
        y = str(x)
        y = re.sub(
            r"\s*\((?:artifact-declared|declared entitlement|not bank-confirmed)[^)]*\)",
            "",
            y,
            flags=re.I,
        )
        return strip_amount_source_label(y).replace(
            "; callable facility:", " · callable facility:"
        )

    story.append(Paragraph("KORENET USETTL CONSORTIUM", ss["CanonTitle"]))
    story.append(
        Paragraph(
            esc(
                "ACCOUNT & VAULT REGISTER — SOVEREIGN-VAULT BASED · DOC-REF "
                + docref
                + " · FRESH"
            ),
            ss["CanonSub"],
        )
    )
    story.append(
        Paragraph(
            esc(
                "ISSUE — supersedes prior statements · accts %d · vaults %d · credit %d · instr %d"
                % (
                    len(accounts),
                    len(vaults),
                    len(data["creditLines"]),
                    len(data["instruments"]),
                )
            ),
            ss["IssueLine"],
        )
    )
    node_desks = data["slug"]
    if data["slug"] == "deutsche-bank":
        node_desks = "deutsche-bank + deutsche-bank-deutdeff"
    story.append(
        Paragraph(
            esc(
                data["name"]
                + " · node desks "
                + node_desks
                + " · BIC "
                + (data["bics"][0] if data["bics"] else NOT_EV)
                + " · issued "
                + issued[:16].replace(" ", "T")
                + "Z"
            ),
            ss["BankLine"],
        )
    )

    def callout(lines):
        rows = [[Paragraph(esc(x), ss["Cell"])] for x in lines]
        t = Table(rows, colWidths=[160 * mm], hAlign="LEFT")
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), PALE_GOLD),
                    ("BOX", (0, 0), (-1, -1), 0.75, GOLD),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, 0), 5),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 5),
                    ("TOPPADDING", (0, 1), (-1, -1), 1.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -2), 1.5),
                ]
            )
        )
        return t

    add_section(story, "1 · SOVEREIGN VAULT BASE", ss)

    def is_sovereign(v):
        txt = " ".join(
            str(v.get(k) or "")
            for k in ("vaultId", "vaultType", "role", "status", "evidenceType")
        )
        return bool(re.search(r"sovereign|perpetual", txt, re.I))

    base_vaults = [v for v in vaults if is_sovereign(v)] or vaults[:2]
    base_lines = []
    for v in base_vaults[:2]:
        vid = v.get("vaultId") or v.get("vault_id") or NOT_EV
        vtype = compact_join(
            [v.get("vaultType"), v.get("role"), v.get("evidenceType")], " · "
        )
        base_label = "Sovereign vault" if is_sovereign(v) else "Vault base evidence"
        base_lines.append(base_label + " — " + str(vid) + " · type " + str(vtype))
        bal = clean_declared(v.get("declaredBalance"))
        if not bal and (v.get("totalBalance") or v.get("totalCapacity")):
            bal = money_or_ne(
                v.get("totalBalance") or v.get("totalCapacity"), v.get("currency") or ""
            )
        if bal:
            base_lines.append("Balance: " + bal)
    credit_accounts = [a for a in accounts if a.get("creditLine")]
    for a in credit_accounts[:2]:
        cur = a.get("currency") or ""
        acct = a.get("accountNumber") or a.get("accountId") or NOT_EV
        base_lines.append(
            "Corporate account "
            + str(acct)
            + " · credit line "
            + money_or_ne(a.get("creditLine"), cur)
            + " · pairing "
            + str(a.get("pairingId") or p.get("pairingId") or NOT_EV)
        )
    if base_vaults:
        srcs = []
        for v in base_vaults[:2]:
            for sx in v.get("sources") or [v.get("source")]:
                if sx and sx not in srcs:
                    srcs.append(sx)
        if srcs:
            base_lines.append("Source: " + " · ".join(str(x) for x in srcs[:3]))
    if not base_lines:
        base_lines = [
            "Sovereign vault base — NOT EVIDENCED in the inspected structured evidence."
        ]
    story.append(callout(base_lines))

    def is_nostro(a):
        txt = " ".join(
            str(a.get(k) or "")
            for k in (
                "accountNumber",
                "accountId",
                "accountType",
                "role",
                "accountClass",
                "category",
                "nostro",
            )
        )
        return bool(re.search(r"nostro|vostro", txt, re.I))

    treasury_accounts = [a for a in accounts if not is_nostro(a)]
    nostro_accounts = [a for a in accounts if is_nostro(a)]

    add_section(story, "2 · TREASURY ACCOUNTS", ss)
    rows = [["Account / Vault", "Type", "CCY", "Balance", "Basis"]]
    for a in treasury_accounts:
        typ = compact_join(
            [
                a.get("accountType"),
                a.get("role"),
                a.get("accountClass"),
                a.get("category"),
            ]
        )
        balparts = []
        bal = (
            a.get("currentBalance")
            or a.get("confirmedBalance")
            or a.get("declaredBalance")
        )
        avail = a.get("totalAvailable") or a.get("availableBalance")
        if bal:
            balparts.append("balance " + amount_display(bal, a.get("currency") or ""))
        if avail:
            balparts.append(
                "available " + amount_display(avail, a.get("currency") or "")
            )
        if a.get("creditLine"):
            balparts.append(
                "credit line "
                + money_or_ne(a.get("creditLine"), a.get("currency") or "")
            )
        baltxt = " · ".join(balparts) if balparts else NOT_EV
        basis = compact_join(
            [
                a.get("vaultId") or a.get("corridorVaultId"),
                a.get("pairingId"),
                a.get("evidenceType"),
                evrefs(a),
            ],
            " · ",
        )
        rows.append(
            [
                a.get("accountNumber")
                or a.get("hostAccountNumber")
                or a.get("accountId"),
                typ,
                a.get("currency"),
                baltxt,
                basis,
            ]
        )
    if len(rows) == 1:
        rows.append([NOT_EV, NOT_EV, NOT_EV, NOT_EV, NOT_EV])
    story.append(
        make_table(rows, [40 * mm, 25 * mm, 21 * mm, 37 * mm, 37 * mm], ss, False)
    )

    add_section(story, "3 · NOSTRO ACCOUNTS", ss)
    rows = [["Nostro", "Rail / Correspondent", "CCY", "Facility / Balance"]]
    for a in nostro_accounts:
        rail = compact_join(
            [
                a.get("bank"),
                a.get("swift"),
                a.get("pairing"),
                a.get("estatePairingId"),
                a.get("smbcPairingId"),
                a.get("pairingId"),
                a.get("edgeNodeId"),
            ],
            " · ",
        )
        fac = []
        for label, key in (
            ("balance", "currentBalance"),
            ("available", "availableBalance"),
            ("credit line", "creditLine"),
        ):
            if a.get(key):
                fac.append(
                    label + " " + money_or_ne(a.get(key), a.get("currency") or "")
                )
        if isinstance(a.get("declaredBalance"), dict):
            fac.append(
                "declared balance "
                + money_or_ne(a.get("declaredBalance"), a.get("currency") or "")
            )
        consumed_balance_keys = {"currentbalance", "availablebalance", "creditline"}
        all_balance_keys = [
            re.sub(r"[^a-z0-9]", "", str(bk).lower()) for bk, bv in balance_fields(a)
        ]
        has_source_balance_key = any(k != "declaredbalance" for k in all_balance_keys)
        for bk, bv in balance_fields(a):
            norm_key = re.sub(r"[^a-z0-9]", "", str(bk).lower())
            if norm_key in consumed_balance_keys:
                continue
            if norm_key == "declaredbalance" and has_source_balance_key:
                continue
            amount_txt = money_or_ne(bv, a.get("currency") or "")
            registry_balance_key = bool(
                re.fullmatch(r"balance[a-z]{3}", norm_key)
            ) or norm_key.startswith(
                ("hydratedbalance", "seededbalance", "masterbalance")
            )
            if registry_balance_key and "not bank-confirmed" not in amount_txt.lower():
                amount_txt += " (registry-declared/seeded amount; not bank-confirmed)"
            fac.append(humanize_balance_label(bk) + " " + amount_txt)
        if not fac:
            fac.append(str(a.get("evidenceType") or NOT_EV) + " · " + evrefs(a))
        rows.append(
            [
                a.get("accountNumber") or a.get("nostro") or a.get("accountId"),
                rail,
                a.get("currency"),
                " · ".join(fac),
            ]
        )
    if len(rows) == 1:
        rows.append([NOT_EV, NOT_EV, NOT_EV, NOT_EV])
    story.append(make_table(rows, [30 * mm, 58 * mm, 20 * mm, 52 * mm], ss, False))

    add_section(story, "4 · VAULT INVENTORY", ss)
    rows = [["Vault Id", "Type / custody", "Currency", "Balance", "Pairing state"]]
    for v in vaults:
        vid = v.get("vaultId") or v.get("vault_id") or NOT_EV
        custody = compact_join(
            [
                v.get("vaultType"),
                v.get("role"),
                "custodian " + str(v.get("custodian")) if v.get("custodian") else "",
            ]
        )
        bal = clean_declared(v.get("declaredBalance"))
        if not bal:
            bal = money_or_ne(
                v.get("totalBalance") or v.get("totalCapacity"), v.get("currency") or ""
            )
        state = compact_join(
            [
                v.get("status") or v.get("state"),
                v.get("estatePairingId"),
                v.get("pairingId"),
                evrefs(v),
            ],
            " · ",
        )
        rows.append([vid, custody, v.get("currency"), bal, state])
    for pool in data["pools"]:
        rows.append(
            [
                pool.get("poolId") or pool.get("poolName"),
                "liquidity pool / " + str(pool.get("evidenceType") or NOT_EV),
                pool.get("currency"),
                money_or_ne(pool.get("totalCapacity"), pool.get("currency") or ""),
                compact_join(
                    [pool.get("status"), refs_for(data, [pool.get("source")])], " · "
                ),
            ]
        )
    if len(rows) == 1:
        rows.append([NOT_EV, NOT_EV, NOT_EV, NOT_EV, NOT_EV])
    story.append(
        make_table(rows, [38 * mm, 40 * mm, 20 * mm, 32 * mm, 30 * mm], ss, False)
    )
    if data.get("estateNotice"):
        story.append(Paragraph(esc(data.get("estateNotice")), ss["Notice"]))

    add_section(story, "5 · ACCOUNT & DEPOSITING LOCATORS", ss)
    rows = [
        [
            "Account",
            "Ledger account",
            "Host / branch / routing",
            "Officer / pairing",
            "Evidence",
        ]
    ]
    for a in accounts:
        host = []
        if a.get("hostAccountNumber"):
            host.append("host " + str(a.get("hostAccountNumber")))
        if a.get("iban"):
            host.append("IBAN " + str(a.get("iban")))
        if a.get("branch") or a.get("branchCode"):
            host.append("branch " + str(a.get("branch") or a.get("branchCode")))
        if a.get("routingNumber") or a.get("wireRouting") or a.get("achRouting"):
            host.append(
                "routing "
                + compact_join(
                    [a.get("routingNumber"), a.get("wireRouting"), a.get("achRouting")],
                    " / ",
                )
            )
        officer = compact_join(
            [
                "officer " + str(a.get("bankOfficer")) if a.get("bankOfficer") else "",
                (
                    "manager " + str(a.get("relationshipManager"))
                    if a.get("relationshipManager")
                    else ""
                ),
                a.get("estatePairingId"),
                a.get("pairingId"),
            ],
            " · ",
        )
        rows.append(
            [
                a.get("accountNumber")
                or a.get("hostAccountNumber")
                or a.get("accountId"),
                a.get("accountId"),
                " · ".join(host) if host else NOT_EV,
                officer,
                evrefs(a),
            ]
        )
    if len(rows) == 1:
        rows.append([NOT_EV, NOT_EV, NOT_EV, NOT_EV, NOT_EV])
    story.append(
        make_table(rows, [28 * mm, 34 * mm, 44 * mm, 36 * mm, 18 * mm], ss, False)
    )

    add_section(story, "6 · CREDIT LINES & BANK-ISSUED FACILITIES", ss)
    rows = [
        ["Account", "Ledger account", "CCY", "Credit line", "Vault / pairing", "Status"]
    ]
    for c in data["creditLines"]:
        cur = c.get("currency") or ""
        amount = c.get("creditLineAmount")
        amount = (
            money_config_value(amount, cur)
            if amount not in (None, "", NOT_EV)
            else NOT_EV
        )
        od = c.get("overdraftLimit")
        odtxt = (
            ""
            if od in (None, "", NOT_EV)
            else " · overdraft " + money_config_value(od, cur)
        )
        rows.append(
            [
                c.get("accountNumber"),
                c.get("accountId"),
                cur,
                amount + odtxt,
                compact_join([c.get("vaultId"), c.get("pairingId")], " · "),
                compact_join(
                    [c.get("status"), evidence_ref(data, c.get("source"))], " · "
                ),
            ]
        )
    if len(rows) == 1:
        rows.append([NOT_EV, NOT_EV, NOT_EV, NOT_EV, NOT_EV, NOT_EV])
    story.append(
        make_table(
            rows, [28 * mm, 34 * mm, 19 * mm, 34 * mm, 23 * mm, 22 * mm], ss, False
        )
    )

    add_section(story, "7 · INSTRUMENTS · KBOND · NOMFC · 4ONE7", ss)
    key_ids = []
    for xi in data["instruments"]:
        for ident in xi.get("identifiers") or []:
            ident = str(ident)
            if len(ident) >= 12 and ident not in key_ids:
                key_ids.append(ident)
    if key_ids:
        story.append(Paragraph("KEY INSTRUMENT IDENTIFIERS", ss["CellBold"]))
        for zi in range(0, min(len(key_ids), 24), 3):
            story.append(Paragraph(esc(" · ".join(key_ids[zi : zi + 3])), ss["Cell"]))
        story.append(Spacer(1, 1.5 * mm))
    rows = [
        [
            "Context / item",
            "Bank / beneficiary / custodian evidence",
            "Identifiers",
            "Evidence",
        ]
    ]
    for x in data["instruments"]:
        bankfields = []
        for k in (
            "bank",
            "bank_name",
            "beneficiary_name",
            "beneficiaryBank",
            "institution_context",
            "custodian",
            "custodianId",
            "owner",
            "ownership",
            "swift",
            "bic",
            "currency",
            "iban",
            "delivery_channel",
            "corridor_vault_id",
            "vault_id",
            "ssi_ref",
            "account_ref",
            "role",
            "state",
        ):
            if x.get(k):
                bankfields.append(str(k) + ": " + str(x.get(k)))
        if x.get("evidenceLines"):
            bankfields += x.get("evidenceLines")[:8]
        if x.get("note"):
            bankfields.append(x.get("note"))
        btxt = " | ".join(bankfields) if bankfields else NOT_EV
        if len(btxt) > 1400:
            btxt = btxt[:1397] + "..."
        ids = x.get("identifiers") or []
        rows.append(
            [
                x.get("instrumentContext"),
                btxt,
                ", ".join(map(str, ids)) if ids else NOT_EV,
                refs_for(data, x.get("sources") or [x.get("source")]),
            ]
        )
    if len(rows) == 1:
        rows.append(
            [
                "NO BANK-LINKED BOND/KBOND/NOMFC/4ONE7 INSTRUMENT ARTIFACT FOUND IN INDEXED SOURCES",
                NOT_EV,
                NOT_EV,
                NOT_EV,
            ]
        )
    story.append(make_table(rows, [36 * mm, 78 * mm, 32 * mm, 14 * mm], ss, False))

    if data.get("bankProfiles"):
        add_section(story, "7A \u00b7 BANK PROFILE & RAIL READINESS", ss)
        rows = [
            [
                "Bank / code / BIC",
                "Ledger / currency",
                "Rails evidenced",
                "Overdraft / prefunding",
                "Readiness / required bank inputs",
                "Evidence",
            ]
        ]
        for bp in data.get("bankProfiles") or []:
            readiness_parts = []
            for rk in (
                "deploymentState",
                "nostroStatus",
                "pendingItems",
                "requiredBankInputs",
                "notes",
            ):
                rv = bp.get(rk)
                if isinstance(rv, (list, dict)):
                    rv = join_compact(rv, limit=280)
                if rv not in (None, "", NOT_EV) and str(rv) not in readiness_parts:
                    readiness_parts.append(str(rv))
            rows.append(
                [
                    compact_join(
                        [bp.get("bankName"), bp.get("bankCode"), bp.get("swiftCode")],
                        " / ",
                    ),
                    compact_join(
                        [
                            bp.get("ledgerModelType"),
                            bp.get("baseCurrency"),
                            (
                                "recon " + str(bp.get("reconciliationMode"))
                                if bp.get("reconciliationMode")
                                else ""
                            ),
                        ],
                        " / ",
                    ),
                    join_compact(bp.get("rails"), limit=360) or NOT_EV,
                    "overdraft "
                    + str(bp.get("overdraftAllowed") or NOT_EV)
                    + " limit "
                    + money_config_value(
                        bp.get("overdraftLimit"), bp.get("baseCurrency") or ""
                    )
                    + " / prefund "
                    + str(bp.get("prefundingRequired") or NOT_EV),
                    " · ".join(readiness_parts)[:420] or NOT_EV,
                    evidence_ref(data, bp.get("source")),
                ]
            )
        story.append(
            make_table(
                rows, [29 * mm, 24 * mm, 36 * mm, 25 * mm, 36 * mm, 10 * mm], ss, True
            )
        )
        story.append(
            Paragraph(
                "Config bank profiles are readiness/configuration evidence only. Pending bank inputs are not treated as evidenced account numbers, credentials, balances, or bank confirmation.",
                ss["Notice"],
            )
        )

    add_section(story, "8 · NODE DESK & MEMBERSHIP", ss)
    rows = [
        (
            "USETTL membership",
            compact_join(
                [p.get("membership"), p.get("evidence"), p.get("admittedAt")], " · "
            ),
        ),
        ("ledger capabilities", p.get("ledgerFlags")),
        (
            "posting endpoint / contract",
            compact_join([p.get("postingEndpoint"), p.get("postingContract")], " · "),
        ),
        (
            "posting account / paired vaults",
            compact_join([p.get("postingAccount"), p.get("pairedVaults")], " · "),
        ),
        ("routes", p.get("routes")),
        ("membership/pairing sources", refs_for(data, p.get("sources") or [])),
    ]
    story.append(kv_table(rows, ss))

    add_section(story, "9 · USETTL PAIRING MANIFEST", ss)
    rows = [(k, p.get(k)) for k in PAIR_KEYS]
    rows.append(("alternate pairing identifiers", p.get("alternatePairingIds")))
    rows.append(("pairingCertificate / certificate", p.get("pairingCertificate")))
    rows.append(
        (
            "issue / expiry",
            str(p.get("issuedAt") or NOT_EV)
            + " / "
            + str(p.get("expiresAt") or NOT_EV),
        )
    )
    rows.append(("bank authorized officer", p.get("bankAuthorizedOfficer")))
    rows.append(("Kore authorized officer", p.get("koreAuthorizedOfficer")))
    story.append(kv_table(rows, ss))

    if p.get("additionalPairings"):
        add_section(story, "9A · ADDITIONAL USETTL PAIRING MANIFESTS", ss)
        extra_rows = [
            [
                "Node / source",
                "Pairing ID",
                "Bank node",
                "Membership",
                "Certificate",
                "Issue / expiry",
                "Evidence",
            ]
        ]
        for extra in p.get("additionalPairings") or []:
            extra_rows.append(
                [
                    str(extra.get("nodeSlug") or NOT_EV)
                    + " / "
                    + str(extra.get("source") or NOT_EV),
                    extra.get("pairingId"),
                    extra.get("bankNodeId"),
                    extra.get("membership"),
                    extra.get("pairingCertificate"),
                    str(extra.get("issuedAt") or NOT_EV)
                    + " / "
                    + str(extra.get("expiresAt") or NOT_EV),
                    (
                        refs_for(
                            data,
                            [
                                x.strip()
                                for x in str(extra.get("source") or "").split(";")
                                if x.strip()
                            ],
                        )
                        if extra.get("source")
                        else NOT_EV
                    ),
                ]
            )
        story.append(
            make_table(
                extra_rows,
                [27 * mm, 30 * mm, 22 * mm, 18 * mm, 31 * mm, 22 * mm, 10 * mm],
                ss,
                True,
            )
        )

    add_section(story, "10 · PERMITTED SCOPES & OUTSTANDING ITEMS", ss)
    rows = [["Scope class", "Permitted values evidenced"]]
    for label, key in (
        ("Allowed operations", "allowedOperations"),
        ("Allowed message types", "allowedMessageTypes"),
        ("Allowed ledger scopes", "allowedLedgerScopes"),
        ("Allowed settlement scopes", "allowedSettlementScopes"),
        ("Allowed communication scopes", "allowedCommunicationScopes"),
    ):
        rows.append([label, p.get(key)])
    story.append(make_table(rows, [43 * mm, 117 * mm], ss, False))
    rows = [["Item", "Status / obligation exactly as evidenced"]]
    for x in p.get("outstandingItems") or []:
        rows.append([x.get("item"), x.get("status")])
    if len(rows) == 1:
        rows.append(
            [
                "ALL OUTSTANDING ITEMS",
                NOT_EV + " — no canonical USETTL outstanding-items schedule located",
            ]
        )
    rows.append(["Release obligation", p.get("releaseObligation")])
    story.append(Spacer(1, 2 * mm))
    story.append(make_table(rows, [48 * mm, 112 * mm], ss, False))

    add_section(story, "11 · SIGNATORIES · OFFICERS · COUNTERSIGNATURES", ss)
    rows = [
        [
            "Kind",
            "Name / counterparty",
            "Title / role",
            "Signature / seal / certificate evidence",
            "Evidence",
        ]
    ]
    for sgn in data["signatories"]:
        sig = []
        if sgn.get("signatureId") and sgn.get("signatureId") != NOT_EV:
            sig.append("signatureId: " + str(sgn.get("signatureId")))
        if sgn.get("sealId"):
            sig.append("seal: " + str(sgn.get("sealId")))
        rows.append(
            [
                sgn.get("kind"),
                sgn.get("name"),
                str(sgn.get("title") or NOT_EV)
                + " / "
                + str(sgn.get("role") or NOT_EV),
                " | ".join(sig) if sig else NOT_EV,
                refs_for(data, sgn.get("sources") or [sgn.get("source")]),
            ]
        )
    for e in data["edgeArtifacts"]:
        if (
            e.get("sealId")
            or e.get("sovereignSealId")
            or e.get("authorizedBy")
            or e.get("mtlsCertificateId")
        ):
            rows.append(
                [
                    "bank-edge seal / authentication",
                    e.get("authorizedBy") or e.get("bank") or data["name"],
                    e.get("kind"),
                    "seal: "
                    + str(e.get("sealId") or e.get("sovereignSealId") or NOT_EV)
                    + " | mTLS cert: "
                    + str(e.get("mtlsCertificateId") or NOT_EV)
                    + " | multi-sig: "
                    + str(e.get("multiSignature") or NOT_EV),
                    evidence_ref(data, e.get("source")),
                ]
            )
    rows.append(
        [
            "USETTL bank authorized officer",
            p.get("bankAuthorizedOfficer"),
            "pairing-manifest signature block",
            "NOT EVIDENCED unless separately signed artifact is supplied",
            refs_for(data, p.get("sources") or []),
        ]
    )
    rows.append(
        [
            "USETTL Kore authorized officer",
            p.get("koreAuthorizedOfficer"),
            "pairing-manifest signature block",
            "NOT EVIDENCED unless separately signed artifact is supplied",
            refs_for(data, p.get("sources") or []),
        ]
    )
    story.append(
        make_table(rows, [26 * mm, 36 * mm, 43 * mm, 41 * mm, 14 * mm], ss, False)
    )

    add_section(story, "12 · VERIFICATION EVIDENCE LOCATORS", ss)
    rows = [
        [
            "Artifact / account",
            "Stamp reference",
            "Verification code (evidence locator only)",
            "Document hash / response",
            "Evidence",
        ]
    ]
    for e in data["edgeArtifacts"]:
        rows.append(
            [
                str(e.get("kind") or NOT_EV)
                + " / "
                + str(e.get("accountNumber") or e.get("vaultId") or NOT_EV),
                e.get("stampReference"),
                e.get("verificationCode"),
                (
                    str(e.get("documentHash") or NOT_EV)
                    + " / "
                    + str(e.get("responseStatus") or NOT_EV)
                ),
                evidence_ref(data, e.get("source")),
            ]
        )
    if len(rows) == 1:
        rows.append(
            [
                "NO BANK-EDGE PDF ARTIFACT EVIDENCED FOR THIS INSTITUTION",
                NOT_EV,
                NOT_EV,
                NOT_EV,
                NOT_EV,
            ]
        )
    story.append(
        make_table(rows, [44 * mm, 38 * mm, 37 * mm, 29 * mm, 12 * mm], ss, False)
    )
    story.append(
        Paragraph(
            "Verification codes are document/evidence locators only. They do not authorise payment, release, clearing, settlement, debit, credit, redemption, or access to funds.",
            ss["Notice"],
        )
    )

    payload_hash = sha_obj({k: v for k, v in data.items() if k != "evidenceIndex"})
    add_section(story, "13 · STATEMENT CONTROL & BIC EVIDENCE", ss)
    rows = [
        ("Statement ID", "USETTL-STMT-" + data["slug"].upper() + "-" + stamp),
        ("Issued", issued),
        ("Payload SHA-256", payload_hash),
        (
            "BIC evidence audit",
            "; ".join(
                str(x.get("bic")) + ": " + str(x.get("status"))
                for x in data.get("bicAudit") or []
            )
            or NOT_EV,
        ),
        (
            "Evidence posture",
            "Consolidated evidence locator only; fabricated=false; missing fields are explicitly marked NOT EVIDENCED.",
        ),
    ]
    story.append(kv_table(rows, ss))

    add_section(story, "14 · SOURCE EVIDENCE REGISTER", ss)
    for src in data.get("pairing", {}).get("sources") or []:
        evidence_ref(data, src)
    for src in data.get("source_files") or []:
        if src:
            evidence_ref(data, src)
    rows = [["Ref", "Source artifact"]]
    inverse = sorted(data.get("evidenceIndex", {}).items(), key=lambda kv: kv[1])
    for src, ref in inverse:
        rows.append([ref, src])
    if len(rows) == 1:
        rows.append([NOT_EV, "No source artifact located"])
    story.append(make_table(rows, [13 * mm, 147 * mm], ss, False))

    add_section(story, "15 · CERTIFICATION & PROVENANCE", ss)
    cert = "This unified statement consolidates repository-resident USETTL membership, pairing, account, ledger, vault, credit-line, instrument and bank-edge evidence for locating accounts signed off on the KoreNet/USETTL ledger. It is an evidence register only. It is not a bank statement substitute, payment instruction, bank confirmation, settlement-finality certificate, funds-release demand, or authorisation to move funds. Fields marked NOT EVIDENCED were not found in the inspected evidence and have not been inferred. Verification references are evidence locators only, not payment authorisation or clearing codes."
    story.append(Paragraph(esc(cert), ss["Cell"]))
    prov = (
        "PROVENANCE: balances and facilities are reproduced only where present in structured repository, bank-edge, vault, NCD, nostro, or operation artifacts. Registry assertions and locally declared vault operations are not represented as bank-side finality. Account numbers shown are evidence locators, not newly invented bank-confirmed IBANs. Issued "
        + issued
        + ". Payload SHA-256 "
        + payload_hash
        + "."
    )
    story.append(Paragraph(esc(prov), ss["Provenance"]))
    story.append(Spacer(1, 6 * mm))
    sig = Table(
        [
            [
                Paragraph("KORENET USETTL Registrar", ss["Cell"]),
                Paragraph("Authorized signatory", ss["Cell"]),
                Paragraph("Bank-side countersignature", ss["Cell"]),
            ],
            [
                Paragraph(esc("consortium seal applied " + issued), ss["Cell"]),
                Paragraph("________________________________", ss["Cell"]),
                Paragraph("________________________________", ss["Cell"]),
            ],
            [
                Paragraph("", ss["Cell"]),
                Paragraph(esc("Kore Collective (Pty) Ltd"), ss["Cell"]),
                Paragraph(esc(data["name"] + " node desk"), ss["Cell"]),
            ],
        ],
        colWidths=[53 * mm, 53 * mm, 54 * mm],
        hAlign="LEFT",
    )
    sig.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("LINEABOVE", (0, 0), (-1, 0), 0.7, INK),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(sig)
    stampbox = Table(
        [[Paragraph("SEALED · USETTL", ss["Stamp"])]],
        colWidths=[54 * mm],
        rowHeights=[12 * mm],
        hAlign="LEFT",
    )
    stampbox.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.05, GOLD),
                ("BACKGROUND", (0, 0), (-1, -1), PALE_GOLD),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(Spacer(1, 3 * mm))
    story.append(stampbox)

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    with open(out, "rb") as fh:
        pdf_hash = hashlib.sha256(fh.read()).hexdigest()
    return {
        "bank": data["name"],
        "slug": data["slug"],
        "pdf": out,
        "bytes": os.path.getsize(out),
        "hash": pdf_hash,
        "counts": {
            "accounts": len(accounts),
            "credit_lines": len(data["creditLines"]),
            "vaults": len(data["vaults"]),
            "pools": len(data["pools"]),
            "instruments": len(data["instruments"]),
            "edge_artifacts": len(data["edgeArtifacts"]),
            "bank_profiles": len(data.get("bankProfiles", [])),
            "sources": len(data.get("evidenceIndex", {})),
        },
    }


def worker(target):
    data = extract_structured(target)
    now = datetime.now(timezone.utc)
    return make_pdf(
        data, now.strftime("%Y%m%d_%H%M%S"), now.strftime("%Y-%m-%d %H:%M:%S UTC")
    )


def clean_previous_outputs():
    os.makedirs(OUTDIR, exist_ok=True)
    locked = []
    for f in os.listdir(OUTDIR):
        if not (
            f.lower().endswith(".pdf")
            and (f.startswith("USETTL_") or f.startswith("USETTL-"))
        ):
            continue
        path = os.path.join(OUTDIR, f)
        for _ in range(6):
            try:
                os.remove(path)
                break
            except OSError:
                time.sleep(0.5)
        if os.path.exists(path):
            locked.append(path)
    if locked:
        print(
            json.dumps(
                {
                    "severity": "WARNING",
                    "message": "stale generated PDFs could not be removed because they are open in another process",
                    "locked": locked,
                }
            )
        )


if __name__ == "__main__":
    clean_previous_outputs()
    # Load the bounded instrument corpus once rather than letting every parallel
    # bank worker rescan and reread the same repository evidence tree.
    get_instrument_corpus()
    edge_bankdirs()
    iso_bic_index()
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(worker, TARGETS))
    manifest = os.path.join(OUTDIR, "USETTL_UNIFIED_STATEMENTS_MANIFEST.json")
    with open(manifest, "w") as fh:
        json.dump(
            {
                "generatedUtc": datetime.now(timezone.utc).isoformat(),
                "generator": "Scripts/generate_usettl_unified_bank_statements.py",
                "parallelWorkers": 10,
                "pdftotext": PDFTOTEXT,
                "verificationCodesAreEvidenceLocatorsOnly": True,
                "results": results,
            },
            fh,
            indent=2,
        )
    print(
        json.dumps(
            {
                "generated": len(results),
                "outdir": OUTDIR,
                "manifest": manifest,
                "results": results,
            },
            indent=2,
        )
    )
