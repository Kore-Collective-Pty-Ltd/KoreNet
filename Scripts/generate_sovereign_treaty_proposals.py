#!/usr/bin/env python3
"""KoreNation Sovereign Cooperation Proposal generator.

Produces one polished, institutional, KoreNation-branded PDF proposal per
country. The proposal invites the country into a multilateral cooperation
framework — anchored by the Republic of South Africa and African partner
states — covering four pillars:

    1. Commodities & resource trade
    2. Shipping & logistics corridors
    3. Settlement & payment corridors
    4. Trade facilitation & finance

IMPORTANT — this is a *proposal / policy document only*. It makes NO assertion
of any settled funds, grant, transfer, proof of payment, UETR, or ledger
record. It does not move money. KoreNet is presented strictly as a technology
and settlement-infrastructure provider operating in an observability / shadow
posture; live money movement always remains gated to the counterparties' own
authorised banking rails.

Facts (central banks, currencies, ports, commodities, blocs, real regional
settlement systems, and heads-of-state / central-bank-head titles) are curated
per country and intended to be accurate and correctly termed.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Branding palette
# ---------------------------------------------------------------------------
NAVY = colors.HexColor("#0B1F3A")
NAVY_LIGHT = colors.HexColor("#16335C")
GOLD = colors.HexColor("#C6A15B")
GOLD_LIGHT = colors.HexColor("#E4D2A6")
INK = colors.HexColor("#1A1A1A")
SLATE = colors.HexColor("#4A5568")
PAPER = colors.HexColor("#FBFAF6")
LINE = colors.HexColor("#D8D2C2")

ORG = "Kore Collective (Pty) Ltd"
ORG_REG = "Reg 2020/118214/07"
BRAND = "KoreNation"
CONTACT = "operations@korenet.cloud"
ANCHOR = "the Republic of South Africa and African partner states"

TODAY = datetime.now(timezone.utc).strftime("%d %B %Y")
YEAR = datetime.now(timezone.utc).strftime("%Y")


# ---------------------------------------------------------------------------
# Curated, per-country facts. Fields intended to be accurate + correctly termed.
#   hos_title      : how the head(s) of state / government are correctly styled
#   cb             : central bank (correct legal name)
#   cb_head        : correct title of the central bank's head
#   currency       : "CODE — Name"
#   ports          : key seaports / logistics gateways (or landlocked gateways)
#   commodities    : principal traded commodities / sectors
#   blocs          : regional / economic blocs
#   settlement     : real domestic + regional settlement / payment systems
#   csd            : securities settlement / ICSD hook (optional)
#   role           : one tailored sentence on the country's role in the framework
# ---------------------------------------------------------------------------
COUNTRIES: dict[str, dict] = {
    "netherlands": {
        "official": "Kingdom of the Netherlands",
        "demonym": "Netherlands",
        "capital": "Amsterdam (seat of government: The Hague)",
        "hos_title": "His Majesty the King and the Government of the Kingdom of the Netherlands",
        "cb": "De Nederlandsche Bank (DNB)",
        "cb_head": "President of De Nederlandsche Bank",
        "currency": "EUR — euro",
        "ports": "Port of Rotterdam (largest seaport in Europe), Port of Amsterdam",
        "commodities": "refined petroleum and petrochemicals, machinery, agri-food and horticulture, high-value re-exports",
        "blocs": "European Union; euro area",
        "settlement": "TARGET2 / T2 and TIPS via the Eurosystem, SEPA credit transfer and instant payments, ISO 20022",
        "csd": "Euroclear Nederland; the Netherlands sits alongside the Euroclear (Brussels) and Clearstream (Luxembourg) ICSDs",
        "role": "the principal European trade-and-logistics gateway for the framework, via the Port of Rotterdam",
        "regulator": "prudential supervision by DNB; conduct supervision by the Netherlands Authority for the Financial Markets (AFM)",
    },
    "united-kingdom": {
        "official": "United Kingdom of Great Britain and Northern Ireland",
        "demonym": "United Kingdom",
        "capital": "London",
        "hos_title": "His Majesty the King and the Government of the United Kingdom",
        "cb": "the Bank of England",
        "cb_head": "Governor of the Bank of England",
        "currency": "GBP — pound sterling",
        "ports": "Port of Felixstowe, London Gateway, Port of Southampton",
        "commodities": "machinery and vehicles, pharmaceuticals, precision instruments, financial and professional services",
        "blocs": "G7; G20; Commonwealth of Nations",
        "settlement": "CHAPS (high-value RTGS), Faster Payments, Bacs, ISO 20022",
        "csd": "CREST, operated by Euroclear UK & International",
        "role": "a global financial-services and trade-finance hub for the framework",
        "regulator": "the Prudential Regulation Authority (PRA) and the Financial Conduct Authority (FCA)",
    },
    "philippines": {
        "official": "Republic of the Philippines",
        "demonym": "Philippines",
        "capital": "Manila",
        "hos_title": "the President and the Government of the Republic of the Philippines",
        "cb": "the Bangko Sentral ng Pilipinas (BSP)",
        "cb_head": "Governor of the Bangko Sentral ng Pilipinas",
        "currency": "PHP — Philippine peso",
        "ports": "Port of Manila, Batangas, Port of Cebu",
        "commodities": "electronics and semiconductors, nickel and mineral ores, coconut and agri products, business-process services",
        "blocs": "ASEAN",
        "settlement": "PhilPaSS (RTGS), PESONet and InstaPay under the National Retail Payment System, ISO 20022",
        "csd": None,
        "role": "an ASEAN manufacturing and maritime-services partner in the eastern corridor",
        "regulator": "the Bangko Sentral ng Pilipinas",
    },
    "uganda": {
        "official": "Republic of Uganda",
        "demonym": "Uganda",
        "capital": "Kampala",
        "hos_title": "the President and the Government of the Republic of Uganda",
        "cb": "the Bank of Uganda",
        "cb_head": "Governor of the Bank of Uganda",
        "currency": "UGX — Ugandan shilling",
        "ports": "landlocked; served by the ports of Mombasa (Kenya) and Dar es Salaam (Tanzania) and the inland port of Jinja on Lake Victoria",
        "commodities": "coffee, gold, fish, tea, and increasingly refined petroleum",
        "blocs": "East African Community (EAC); COMESA",
        "settlement": "the Uganda National Interbank Settlement System (UNISS, RTGS); the East African Payment System (EAPS); PAPSS",
        "csd": None,
        "role": "an East African Community production and transit partner",
        "regulator": "the Bank of Uganda",
    },
    "south-africa": {
        "official": "Republic of South Africa",
        "demonym": "South Africa",
        "capital": "Pretoria (executive), Cape Town (legislative), Bloemfontein (judicial)",
        "hos_title": "the President and the Government of the Republic of South Africa",
        "cb": "the South African Reserve Bank (SARB)",
        "cb_head": "Governor of the South African Reserve Bank",
        "currency": "ZAR — South African rand",
        "ports": "Port of Durban, Port of Cape Town, Richards Bay, Ngqura, Saldanha Bay",
        "commodities": "gold, platinum-group metals, coal, iron ore, manganese, diamonds, agri products",
        "blocs": "SADC; SACU; African Union; BRICS; G20",
        "settlement": "SAMOS (RTGS), PayShap (rapid payments); the SADC-RTGS regional settlement system operated on behalf of SADC; PAPSS",
        "csd": "Strate (South Africa's central securities depository)",
        "role": "the convening anchor state and southern-African logistics and settlement hub",
        "regulator": "the South African Reserve Bank and the Financial Sector Conduct Authority (FSCA)",
    },
    "namibia": {
        "official": "Republic of Namibia",
        "demonym": "Namibia",
        "capital": "Windhoek",
        "hos_title": "the President and the Government of the Republic of Namibia",
        "cb": "the Bank of Namibia",
        "cb_head": "Governor of the Bank of Namibia",
        "currency": "NAD — Namibian dollar (at par with, and circulating alongside, the South African rand under the Common Monetary Area)",
        "ports": "Port of Walvis Bay, Port of Lüderitz",
        "commodities": "diamonds, uranium, gold, zinc, marine fisheries, beef",
        "blocs": "SADC; SACU; Common Monetary Area",
        "settlement": "the Namibia Inter-bank Settlement System (NISS, RTGS); the SADC-RTGS; PAPSS",
        "csd": None,
        "role": "a western-seaboard gateway via the deep-water Port of Walvis Bay",
        "regulator": "the Bank of Namibia",
    },
    "botswana": {
        "official": "Republic of Botswana",
        "demonym": "Botswana",
        "capital": "Gaborone",
        "hos_title": "the President and the Government of the Republic of Botswana",
        "cb": "the Bank of Botswana",
        "cb_head": "Governor of the Bank of Botswana",
        "currency": "BWP — Botswana pula",
        "ports": "landlocked; served by the ports of Walvis Bay (Namibia) and Durban (South Africa)",
        "commodities": "diamonds (via Debswana), copper, coal, beef",
        "blocs": "SADC; SACU",
        "settlement": "the Botswana Interbank Settlement System (BISS, RTGS); the SADC-RTGS; PAPSS",
        "csd": None,
        "role": "a diamond-beneficiation and mineral partner in the southern corridor",
        "regulator": "the Bank of Botswana",
    },
    "egypt": {
        "official": "Arab Republic of Egypt",
        "demonym": "Egypt",
        "capital": "Cairo",
        "hos_title": "the President and the Government of the Arab Republic of Egypt",
        "cb": "the Central Bank of Egypt (CBE)",
        "cb_head": "Governor of the Central Bank of Egypt",
        "currency": "EGP — Egyptian pound",
        "ports": "the Suez Canal (a critical global shipping artery), Port Said, Alexandria, Damietta",
        "commodities": "petroleum and natural gas, gold, textiles, agri products, petrochemicals",
        "blocs": "African Union; COMESA; Arab League",
        "settlement": "the RTGS operated by the Central Bank of Egypt; Instant Payment Network (IPN); Buna (the Arab regional payment system); PAPSS",
        "csd": None,
        "role": "the Mediterranean–Red Sea maritime hinge of the framework via the Suez Canal",
        "regulator": "the Central Bank of Egypt",
    },
    "uae": {
        "official": "United Arab Emirates",
        "demonym": "United Arab Emirates",
        "capital": "Abu Dhabi",
        "hos_title": "the President and the Government of the United Arab Emirates",
        "cb": "the Central Bank of the UAE (CBUAE)",
        "cb_head": "Governor of the Central Bank of the UAE",
        "currency": "AED — UAE dirham",
        "ports": "Jebel Ali Port (Dubai), Khalifa Port (Abu Dhabi)",
        "commodities": "crude oil and natural gas, gold and precious metals, aluminium, high-value re-exports",
        "blocs": "Gulf Cooperation Council (GCC)",
        "settlement": "the UAE Funds Transfer System (UAEFTS); AFAQ (the GCC RTGS); Buna (the Arab regional payment system)",
        "csd": None,
        "role": "the Gulf trade, gold-market and re-export hub of the framework",
        "regulator": "the Central Bank of the UAE",
    },
    "kenya": {
        "official": "Republic of Kenya",
        "demonym": "Kenya",
        "capital": "Nairobi",
        "hos_title": "the President and the Government of the Republic of Kenya",
        "cb": "the Central Bank of Kenya (CBK)",
        "cb_head": "Governor of the Central Bank of Kenya",
        "currency": "KES — Kenyan shilling",
        "ports": "Port of Mombasa (the principal gateway for East Africa), Port of Lamu",
        "commodities": "tea, coffee, horticulture and cut flowers, refined-petroleum re-exports",
        "blocs": "East African Community (EAC); COMESA",
        "settlement": "the Kenya Electronic Payment and Settlement System (KEPSS, RTGS); PesaLink; the East African Payment System (EAPS); PAPSS",
        "csd": None,
        "role": "the East African maritime gateway via the Port of Mombasa",
        "regulator": "the Central Bank of Kenya",
    },
    "drc": {
        "official": "Democratic Republic of the Congo",
        "demonym": "Democratic Republic of the Congo",
        "capital": "Kinshasa",
        "hos_title": "the President and the Government of the Democratic Republic of the Congo",
        "cb": "the Banque Centrale du Congo (BCC)",
        "cb_head": "Governor of the Banque Centrale du Congo",
        "currency": "CDF — Congolese franc",
        "ports": "Port of Matadi and Port of Boma (Atlantic); eastern trade served via Dar es Salaam (Tanzania)",
        "commodities": "cobalt (the world's largest reserves), copper, gold, diamonds, tantalum (coltan), tin",
        "blocs": "SADC; COMESA; ECCAS",
        "settlement": "the RTGS operated by the Banque Centrale du Congo; the SADC-RTGS; PAPSS",
        "csd": None,
        "role": "the critical-minerals cornerstone of the framework (cobalt and copper)",
        "regulator": "the Banque Centrale du Congo",
    },
    "malawi": {
        "official": "Republic of Malawi",
        "demonym": "Malawi",
        "capital": "Lilongwe",
        "hos_title": "the President and the Government of the Republic of Malawi",
        "cb": "the Reserve Bank of Malawi (RBM)",
        "cb_head": "Governor of the Reserve Bank of Malawi",
        "currency": "MWK — Malawian kwacha",
        "ports": "landlocked; served by the ports of Nacala and Beira (Mozambique) and Dar es Salaam (Tanzania)",
        "commodities": "tobacco, tea, sugar, pulses, and emerging mineral resources",
        "blocs": "SADC; COMESA",
        "settlement": "the Malawi Interbank Transfer and Settlement System (MITASS, RTGS); the SADC-RTGS; PAPSS",
        "csd": None,
        "role": "an agricultural-produce partner on the Nacala corridor",
        "regulator": "the Reserve Bank of Malawi",
    },
    "zimbabwe": {
        "official": "Republic of Zimbabwe",
        "demonym": "Zimbabwe",
        "capital": "Harare",
        "hos_title": "the President and the Government of the Republic of Zimbabwe",
        "cb": "the Reserve Bank of Zimbabwe (RBZ)",
        "cb_head": "Governor of the Reserve Bank of Zimbabwe",
        "currency": "ZiG — Zimbabwe Gold (the gold-backed currency introduced in 2024)",
        "ports": "landlocked; served by the ports of Beira (Mozambique) and Durban (South Africa)",
        "commodities": "gold, platinum-group metals, lithium, tobacco, ferrochrome",
        "blocs": "SADC; COMESA",
        "settlement": "the Zimbabwe Electronic Transfer and Settlement System (ZETSS, RTGS); the SADC-RTGS; PAPSS",
        "csd": None,
        "role": "a mineral and agricultural partner, notably in lithium and platinum",
        "regulator": "the Reserve Bank of Zimbabwe",
    },
    "zambia": {
        "official": "Republic of Zambia",
        "demonym": "Zambia",
        "capital": "Lusaka",
        "hos_title": "the President and the Government of the Republic of Zambia",
        "cb": "the Bank of Zambia",
        "cb_head": "Governor of the Bank of Zambia",
        "currency": "ZMW — Zambian kwacha",
        "ports": "landlocked; served by Dar es Salaam (via the TAZARA corridor), Walvis Bay, Durban and Beira",
        "commodities": "copper (a leading global producer), cobalt, emeralds, agri products",
        "blocs": "SADC; COMESA",
        "settlement": "the Zambian Interbank Payment and Settlement System (ZIPSS, RTGS); the SADC-RTGS; PAPSS",
        "csd": None,
        "role": "a copper-belt minerals partner and Copperbelt logistics node",
        "regulator": "the Bank of Zambia",
    },
    "mozambique": {
        "official": "Republic of Mozambique",
        "demonym": "Mozambique",
        "capital": "Maputo",
        "hos_title": "the President and the Government of the Republic of Mozambique",
        "cb": "the Banco de Moçambique",
        "cb_head": "Governor of the Banco de Moçambique",
        "currency": "MZN — Mozambican metical",
        "ports": "Port of Maputo, Port of Beira, Port of Nacala (key transit gateways for landlocked neighbours)",
        "commodities": "liquefied natural gas, coal, aluminium (via Mozal), cashew, prawns and seafood",
        "blocs": "SADC",
        "settlement": "the Mozambique RTGS (operated by the Banco de Moçambique); the SADC-RTGS; PAPSS",
        "csd": None,
        "role": "the eastern-seaboard transit gateway (Maputo, Beira and Nacala corridors) and an LNG partner",
        "regulator": "the Banco de Moçambique",
    },
    "congo-brazzaville": {
        "official": "Republic of the Congo",
        "demonym": "Republic of the Congo",
        "capital": "Brazzaville",
        "hos_title": "the President and the Government of the Republic of the Congo",
        "cb": "the Bank of Central African States (BEAC), the common central bank of the CEMAC monetary union",
        "cb_head": "National Directorate of the BEAC for the Republic of the Congo",
        "currency": "XAF — Central African CFA franc",
        "ports": "Port of Pointe-Noire (a deep-water Atlantic port)",
        "commodities": "crude oil, timber and forestry products, potash",
        "blocs": "CEMAC; ECCAS; African Union",
        "settlement": "the CEMAC regional RTGS operated by the BEAC (SYGMA / SYSTAC); PAPSS",
        "csd": None,
        "role": "a Central African energy and Atlantic-port partner via Pointe-Noire",
        "regulator": "the Bank of Central African States (BEAC) and the regional COBAC supervisor",
    },
    "mauritius": {
        "official": "Republic of Mauritius",
        "demonym": "Mauritius",
        "capital": "Port Louis",
        "hos_title": "the President and the Government of the Republic of Mauritius",
        "cb": "the Bank of Mauritius",
        "cb_head": "Governor of the Bank of Mauritius",
        "currency": "MUR — Mauritian rupee",
        "ports": "Port Louis (the island's principal harbour and a regional transhipment point)",
        "commodities": "international financial services, refined sugar, textiles and apparel, seafood, tourism",
        "blocs": "SADC; COMESA; Indian Ocean Commission",
        "settlement": "the Mauritius Automated Clearing and Settlement System (MACSS, RTGS); PAPSS",
        "csd": "the Central Depository & Settlement Co. (CDS)",
        "role": "the Indian Ocean international-financial-centre and structuring partner",
        "regulator": "the Bank of Mauritius and the Financial Services Commission (FSC)",
    },
    "comoros": {
        "official": "Union of the Comoros",
        "demonym": "Comoros",
        "capital": "Moroni",
        "hos_title": "the President and the Government of the Union of the Comoros",
        "cb": "the Banque Centrale des Comores",
        "cb_head": "Governor of the Banque Centrale des Comores",
        "currency": "KMF — Comorian franc (pegged to the euro)",
        "ports": "Port of Moroni and Port of Mutsamudu (Anjouan)",
        "commodities": "vanilla, cloves, and ylang-ylang essence (of which Comoros is a leading global producer)",
        "blocs": "COMESA; Arab League; Indian Ocean Commission",
        "settlement": "the national payment infrastructure of the Banque Centrale des Comores; PAPSS",
        "csd": None,
        "role": "a specialty-agriculture (spices and essential oils) partner in the Indian Ocean corridor",
        "regulator": "the Banque Centrale des Comores",
    },
    "ghana": {
        "official": "Republic of Ghana",
        "demonym": "Ghana",
        "capital": "Accra",
        "hos_title": "the President and the Government of the Republic of Ghana",
        "cb": "the Bank of Ghana",
        "cb_head": "Governor of the Bank of Ghana",
        "currency": "GHS — Ghanaian cedi",
        "ports": "Port of Tema, Port of Takoradi",
        "commodities": "gold (a leading African producer), cocoa (a leading global producer), crude oil",
        "blocs": "ECOWAS; African Union",
        "settlement": "the Ghana Interbank Settlement (GIS, RTGS) and GhIPSS instant pay; PAPSS — whose secretariat and the AfCFTA Secretariat are both hosted in Accra",
        "csd": "the Central Securities Depository (Ghana)",
        "role": "the West African anchor and host of the AfCFTA and PAPSS secretariats",
        "regulator": "the Bank of Ghana",
    },
    "burkina-faso": {
        "official": "Burkina Faso",
        "demonym": "Burkina Faso",
        "capital": "Ouagadougou",
        "hos_title": "the Head of State and the Government of Burkina Faso",
        "cb": "the Central Bank of West African States (BCEAO), the common central bank of the WAEMU monetary union",
        "cb_head": "National Directorate of the BCEAO for Burkina Faso",
        "currency": "XOF — West African CFA franc",
        "ports": "landlocked; served by the ports of Abidjan (Côte d'Ivoire), Tema (Ghana) and Lomé (Togo)",
        "commodities": "gold, cotton, livestock, sesame",
        "blocs": "WAEMU; ECOWAS",
        "settlement": "the WAEMU regional RTGS operated by the BCEAO (STAR-UEMOA); PAPSS",
        "csd": None,
        "role": "a Sahelian gold and cotton partner in the West African corridor",
        "regulator": "the Central Bank of West African States (BCEAO)",
    },
    "maldives": {
        "official": "Republic of Maldives",
        "demonym": "Maldives",
        "capital": "Malé",
        "hos_title": "the President and the Government of the Republic of Maldives",
        "cb": "the Maldives Monetary Authority (MMA)",
        "cb_head": "Governor of the Maldives Monetary Authority",
        "currency": "MVR — Maldivian rufiyaa",
        "ports": "Port of Malé (the principal commercial port on strategic Indian Ocean shipping lanes)",
        "commodities": "tourism and hospitality, fisheries (notably tuna)",
        "blocs": "SAARC",
        "settlement": "the RTGS and the MaldivesPay instant-payment system operated by the Maldives Monetary Authority",
        "csd": None,
        "role": "an Indian Ocean maritime-lane and blue-economy partner",
        "regulator": "the Maldives Monetary Authority",
    },
    "malaysia": {
        "official": "Malaysia",
        "demonym": "Malaysia",
        "capital": "Kuala Lumpur (administrative centre: Putrajaya)",
        "hos_title": "His Majesty the Yang di-Pertuan Agong and the Government of Malaysia",
        "cb": "Bank Negara Malaysia (BNM)",
        "cb_head": "Governor of Bank Negara Malaysia",
        "currency": "MYR — Malaysian ringgit",
        "ports": "Port Klang, Port of Tanjung Pelepas",
        "commodities": "palm oil, electronics and semiconductors, liquefied natural gas, petroleum, rubber",
        "blocs": "ASEAN",
        "settlement": "RENTAS (RTGS), DuitNow real-time retail payments and the regional ASEAN cross-border QR linkages",
        "csd": None,
        "role": "an ASEAN commodities (palm oil, LNG) and electronics partner",
        "regulator": "Bank Negara Malaysia",
    },
    "indonesia": {
        "official": "Republic of Indonesia",
        "demonym": "Indonesia",
        "capital": "Jakarta (new capital under development: Nusantara)",
        "hos_title": "the President and the Government of the Republic of Indonesia",
        "cb": "Bank Indonesia (BI)",
        "cb_head": "Governor of Bank Indonesia",
        "currency": "IDR — Indonesian rupiah",
        "ports": "Port of Tanjung Priok (Jakarta), Port of Tanjung Perak (Surabaya)",
        "commodities": "coal (a leading global exporter), palm oil, nickel, liquefied natural gas, rubber",
        "blocs": "ASEAN; G20",
        "settlement": "BI-RTGS, BI-FAST real-time payments and QRIS; regional ASEAN cross-border QR linkages",
        "csd": None,
        "role": "an ASEAN energy-transition minerals (nickel) and commodities partner",
        "regulator": "Bank Indonesia and the Financial Services Authority (OJK)",
    },
    "usa": {
        "official": "United States of America",
        "demonym": "United States",
        "capital": "Washington, D.C.",
        "hos_title": "the President and the Government of the United States of America",
        "cb": "the Federal Reserve System",
        "cb_head": "Chair of the Board of Governors of the Federal Reserve System",
        "currency": "USD — United States dollar",
        "ports": "Port of Los Angeles / Long Beach, Port of New York and New Jersey, Port of Savannah, Port of Houston",
        "commodities": "refined petroleum and LNG, machinery and aircraft, technology, agricultural commodities (soybeans, corn)",
        "blocs": "USMCA; G7; G20",
        "settlement": "Fedwire Funds Service (RTGS), CHIPS, FedNow instant payments, the ACH network, ISO 20022",
        "csd": "the Depository Trust & Clearing Corporation (DTCC)",
        "role": "the principal reserve-currency (USD) clearing and trade-finance counterpart",
        "regulator": "the Federal Reserve, OCC and other federal financial regulators",
    },
    "mexico": {
        "official": "United Mexican States",
        "demonym": "Mexico",
        "capital": "Mexico City",
        "hos_title": "the President and the Government of the United Mexican States",
        "cb": "the Banco de México (Banxico)",
        "cb_head": "Governor of the Banco de México",
        "currency": "MXN — Mexican peso",
        "ports": "Port of Manzanillo, Port of Lázaro Cárdenas, Port of Veracruz, Port of Altamira",
        "commodities": "crude oil, vehicles and auto parts, electronics, silver, agricultural produce",
        "blocs": "USMCA; G20",
        "settlement": "SPEI (the interbank electronic payment system operated by Banco de México), ISO 20022",
        "csd": "Indeval (the Mexican central securities depository)",
        "role": "a North American manufacturing and Pacific-Atlantic logistics partner",
        "regulator": "the Banco de México and the CNBV",
    },
    "luxembourg": {
        "official": "Grand Duchy of Luxembourg",
        "demonym": "Luxembourg",
        "capital": "Luxembourg City",
        "hos_title": "His Royal Highness the Grand Duke and the Government of the Grand Duchy of Luxembourg",
        "cb": "the Banque centrale du Luxembourg (BCL)",
        "cb_head": "Governor of the Banque centrale du Luxembourg",
        "currency": "EUR — euro",
        "ports": "landlocked; served by the Port of Rotterdam and the Port of Antwerp-Bruges, and by the river port of Mertert on the Moselle",
        "commodities": "international investment-fund administration, private banking, steel, and financial services",
        "blocs": "European Union; euro area; Benelux",
        "settlement": "TARGET2 / T2 and TIPS via the Eurosystem, SEPA, ISO 20022",
        "csd": "Clearstream Banking S.A. — a leading international central securities depository (ICSD) domiciled in Luxembourg",
        "role": "the framework's cross-border fund-domicile and securities-settlement (ICSD) partner",
        "regulator": "the BCL and the Commission de Surveillance du Secteur Financier (CSSF)",
    },
    "liechtenstein": {
        "official": "Principality of Liechtenstein",
        "demonym": "Liechtenstein",
        "capital": "Vaduz",
        "hos_title": "His Serene Highness the Reigning Prince and the Government of the Principality of Liechtenstein",
        "cb": "no national central bank; Liechtenstein is in a customs and monetary union with Switzerland and uses the Swiss franc",
        "cb_head": "the Government of the Principality and the Financial Market Authority (FMA) Liechtenstein",
        "currency": "CHF — Swiss franc (under the customs and monetary union with Switzerland)",
        "ports": "landlocked; served by the Rhine port of Basel (Switzerland) and the Port of Rotterdam",
        "commodities": "private banking and wealth structuring, precision manufacturing, dental and specialty products",
        "blocs": "European Economic Area (EEA); EFTA",
        "settlement": "the Swiss Interbank Clearing (SIC) system, shared with Switzerland; SEPA reachability via the EEA",
        "csd": None,
        "role": "a private-banking and wealth-structuring partner within the EEA",
        "regulator": "the Financial Market Authority (FMA) Liechtenstein",
    },
    "switzerland": {
        "official": "Swiss Confederation",
        "demonym": "Switzerland",
        "capital": "Bern (federal city)",
        "hos_title": "the Federal Council of the Swiss Confederation",
        "cb": "the Swiss National Bank (SNB)",
        "cb_head": "Chairman of the Governing Board of the Swiss National Bank",
        "currency": "CHF — Swiss franc",
        "ports": "landlocked; served by the Rhine ports of Basel and by Rotterdam, Antwerp and Genoa",
        "commodities": "pharmaceuticals, precision instruments and watches, machinery, gold refining, and global commodity trading (Geneva and Zug)",
        "blocs": "EFTA",
        "settlement": "the Swiss Interbank Clearing (SIC) system operated for the SNB, ISO 20022",
        "csd": "SIX SIS (the Swiss central securities depository)",
        "role": "the framework's gold-refining, commodity-trading and wealth-management hub",
        "regulator": "the Swiss Financial Market Supervisory Authority (FINMA)",
    },
    "belgium": {
        "official": "Kingdom of Belgium",
        "demonym": "Belgium",
        "capital": "Brussels",
        "hos_title": "His Majesty the King and the Government of the Kingdom of Belgium",
        "cb": "the National Bank of Belgium (NBB)",
        "cb_head": "Governor of the National Bank of Belgium",
        "currency": "EUR — euro",
        "ports": "the Port of Antwerp-Bruges (one of Europe's largest, and a leading petrochemical cluster), Port of Zeebrugge",
        "commodities": "chemicals and pharmaceuticals, diamonds (via the Antwerp diamond trade), vehicles, machinery",
        "blocs": "European Union; euro area; Benelux",
        "settlement": "TARGET2 / T2 and TIPS via the Eurosystem, SEPA, ISO 20022",
        "csd": "Euroclear Bank — a leading international central securities depository (ICSD) domiciled in Brussels",
        "role": "a European port, diamond-trade (Antwerp) and securities-settlement (ICSD) gateway; host of the EU institutions",
        "regulator": "the National Bank of Belgium and the FSMA",
    },
}

# User-requested order.
ORDER = [
    "netherlands", "united-kingdom", "philippines", "uganda", "south-africa",
    "namibia", "botswana", "egypt", "uae", "kenya", "drc", "malawi",
    "zimbabwe", "zambia", "mozambique", "congo-brazzaville", "mauritius",
    "comoros", "ghana", "burkina-faso", "maldives", "malaysia", "indonesia",
    "usa", "mexico", "luxembourg", "liechtenstein", "switzerland", "belgium",
]


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    s: dict[str, ParagraphStyle] = {}
    s["cover_brand"] = ParagraphStyle(
        "cover_brand", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=30, textColor=GOLD, alignment=TA_CENTER, leading=34, spaceAfter=4)
    s["cover_sub"] = ParagraphStyle(
        "cover_sub", parent=base["Normal"], fontName="Helvetica", fontSize=11,
        textColor=colors.white, alignment=TA_CENTER, leading=16, spaceAfter=2)
    s["cover_title"] = ParagraphStyle(
        "cover_title", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=22, textColor=colors.white, alignment=TA_CENTER, leading=27)
    s["cover_country"] = ParagraphStyle(
        "cover_country", parent=base["Normal"], fontName="Helvetica-Bold",
        fontSize=17, textColor=GOLD_LIGHT, alignment=TA_CENTER, leading=21)
    s["h1"] = ParagraphStyle(
        "h1", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=14,
        textColor=NAVY, leading=18, spaceBefore=14, spaceAfter=6)
    s["h2"] = ParagraphStyle(
        "h2", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=11.5,
        textColor=NAVY_LIGHT, leading=15, spaceBefore=10, spaceAfter=4)
    s["body"] = ParagraphStyle(
        "body", parent=base["Normal"], fontName="Helvetica", fontSize=10,
        textColor=INK, leading=15, alignment=TA_JUSTIFY, spaceAfter=6)
    s["bullet"] = ParagraphStyle(
        "bullet", parent=s["body"], leftIndent=14, bulletIndent=2, spaceAfter=3)
    s["addr"] = ParagraphStyle(
        "addr", parent=s["body"], alignment=TA_LEFT, spaceAfter=2)
    s["small"] = ParagraphStyle(
        "small", parent=base["Normal"], fontName="Helvetica", fontSize=8,
        textColor=SLATE, leading=11)
    s["cell"] = ParagraphStyle(
        "cell", parent=base["Normal"], fontName="Helvetica", fontSize=9,
        textColor=INK, leading=12)
    s["cell_h"] = ParagraphStyle(
        "cell_h", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=9,
        textColor=colors.white, leading=12)
    return s


ST = _styles()


# ---------------------------------------------------------------------------
# Page furniture
# ---------------------------------------------------------------------------
def _cover_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, 0, w, h, stroke=0, fill=1)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 6 * mm, w, 6 * mm, stroke=0, fill=1)
    canvas.rect(0, 0, w, 6 * mm, stroke=0, fill=1)
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.7)
    canvas.rect(16 * mm, 16 * mm, w - 32 * mm, h - 32 * mm, stroke=1, fill=0)
    canvas.restoreState()


def _content_bg(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, stroke=0, fill=1)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 16.8 * mm, w, 0.8 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 10)
    canvas.drawString(18 * mm, h - 11 * mm, f"{BRAND}  \u2022  Sovereign Cooperation Proposal")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GOLD_LIGHT)
    canvas.drawRightString(w - 18 * mm, h - 11 * mm, doc._country_label)
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, w - 18 * mm, 14 * mm)
    canvas.setFillColor(SLATE)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(18 * mm, 9.5 * mm,
                      f"CONFIDENTIAL \u2014 {ORG} ({ORG_REG}). Proposal document; not a financial instrument, "
                      f"grant, or proof of payment.")
    canvas.drawRightString(w - 18 * mm, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _table(rows: list[tuple[str, str]]) -> Table:
    data = [[Paragraph(k, ST["cell_h"]), Paragraph(v, ST["cell"])] for k, v in rows]
    t = Table(data, colWidths=[45 * mm, 122 * mm])
    style = [
        ("BACKGROUND", (0, 0), (0, -1), NAVY_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [PAPER, colors.white]),
    ]
    t.setStyle(TableStyle(style))
    return t


def _bullets(items: list[str]) -> list:
    return [Paragraph(f"\u2022&nbsp;&nbsp;{it}", ST["bullet"]) for it in items]


def _ref(slug: str) -> str:
    return f"KN-SCP-{slug.upper().replace('-', '')[:10]}-{YEAR}"


# ---------------------------------------------------------------------------
# Document build
# ---------------------------------------------------------------------------
def build(slug: str, out_dir: str) -> str:
    c = COUNTRIES[slug]
    demonym = c["demonym"]
    is_anchor = slug == "south-africa"

    path = os.path.join(out_dir, f"KoreNation_Sovereign_Cooperation_Proposal_{slug}.pdf")
    doc = BaseDocTemplate(
        path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=22 * mm, bottomMargin=18 * mm,
        title=f"KoreNation Sovereign Cooperation Proposal — {c['official']}",
        author=ORG, subject="Commodities, Shipping, Settlement & Payment Corridors",
    )
    doc._country_label = c["official"]
    frame_cover = Frame(0, 0, *A4, id="cover", leftPadding=30 * mm,
                        rightPadding=30 * mm, topPadding=40 * mm, bottomPadding=40 * mm)
    frame_body = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame_cover], onPage=_cover_bg),
        PageTemplate(id="body", frames=[frame_body], onPage=_content_bg),
    ])

    story: list = []

    # ---- Cover ----
    story += [
        Spacer(1, 6 * mm),
        Paragraph(BRAND, ST["cover_brand"]),
        Paragraph("Sovereign &amp; Institutional Affairs", ST["cover_sub"]),
        Spacer(1, 20 * mm),
        Paragraph("SOVEREIGN COOPERATION PROPOSAL", ST["cover_title"]),
        Spacer(1, 5 * mm),
        Paragraph("Commodities &nbsp;\u2022&nbsp; Shipping &nbsp;\u2022&nbsp; Settlement &amp; Payment Corridors",
                  ST["cover_sub"]),
        Spacer(1, 16 * mm),
        Paragraph("Presented to", ST["cover_sub"]),
        Spacer(1, 3 * mm),
        Paragraph(c["official"], ST["cover_country"]),
        Spacer(1, 30 * mm),
        Paragraph(f"Reference: {_ref(slug)}", ST["cover_sub"]),
        Paragraph(f"Date: {TODAY}", ST["cover_sub"]),
        Spacer(1, 3 * mm),
        Paragraph("CONFIDENTIAL", ST["cover_sub"]),
        Paragraph(f"{ORG} \u2022 {ORG_REG}", ST["cover_sub"]),
    ]
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # ---- Addressed-to / preamble ----
    story.append(Paragraph("Addressed to", ST["h1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6))
    story.append(Paragraph(c["hos_title"] + ",", ST["addr"]))
    if "Financial Market Authority" not in c["cb_head"] and "Government of the Principality" not in c["cb_head"]:
        story.append(Paragraph(f"and the {c['cb_head']}.", ST["addr"]))
    else:
        story.append(Paragraph(f"and {c['cb_head']}.", ST["addr"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(f"Date: {TODAY}", ST["addr"]))
    story.append(Paragraph(f"From: {ORG} ({ORG_REG}), on behalf of the {BRAND} framework", ST["addr"]))
    story.append(Paragraph(f"Reference: {_ref(slug)}", ST["addr"]))
    story.append(Spacer(1, 4 * mm))

    # ---- Executive summary ----
    story.append(Paragraph("1. Executive summary", ST["h1"]))
    if is_anchor:
        summ = (
            f"{ORG}, through the {BRAND} framework, respectfully sets out this proposal for the "
            f"{c['official']} to serve as the convening anchor state of a multilateral cooperation "
            f"framework among African partner states and selected European, Gulf, Asian and American "
            f"counterparts. The framework is organised around four practical pillars: commodities and "
            f"resource trade; shipping and logistics corridors; settlement and payment corridors; and "
            f"trade facilitation and finance. Its purpose is to shorten the distance \u2014 physical, "
            f"financial and procedural \u2014 between African producers and global markets, on transparent, "
            f"auditable and sovereign-respecting terms."
        )
    else:
        summ = (
            f"{ORG}, through the {BRAND} framework, respectfully invites the {c['official']} to join a "
            f"multilateral cooperation framework anchored by {ANCHOR}. Within this framework the "
            f"{demonym} is proposed as {c['role']}. Cooperation is organised around four practical "
            f"pillars: commodities and resource trade; shipping and logistics corridors; settlement and "
            f"payment corridors; and trade facilitation and finance \u2014 all on transparent, auditable "
            f"and sovereign-respecting terms, using each party's own duly authorised financial rails."
        )
    story.append(Paragraph(summ, ST["body"]))

    # ---- Country profile ----
    story.append(Paragraph(f"2. {demonym} at a glance", ST["h1"]))
    story.append(_table([
        ("Official name", c["official"]),
        ("Capital", c["capital"]),
        ("Central bank", c["cb"]),
        ("Currency", c["currency"]),
        ("Ports &amp; logistics", c["ports"]),
        ("Principal commodities", c["commodities"]),
        ("Regional / economic blocs", c["blocs"]),
        ("Payment &amp; settlement", c["settlement"]),
    ] + ([("Securities settlement", c["csd"])] if c.get("csd") else [])
      + [("Financial supervision", c["regulator"])]))
    story.append(Spacer(1, 3 * mm))

    # ---- Strategic rationale ----
    story.append(Paragraph("3. Strategic rationale", ST["h1"]))
    story.append(Paragraph(
        f"African economies produce a disproportionate share of the world's critical minerals, energy, "
        f"and agricultural commodities, yet capture a modest share of the final value because trade, "
        f"logistics and settlement frictions are borne domestically. Anchored by {ANCHOR}, this framework "
        f"aligns willing partners around common corridor standards so that value is retained closer to "
        f"source, payments settle faster and more cheaply, and every leg is auditable end to end. The "
        f"role proposed for the {demonym} \u2014 {c['role']} \u2014 is central to that design.",
        ST["body"]))

    # ---- Pillars ----
    story.append(Paragraph("4. Proposed cooperation pillars", ST["h1"]))

    story.append(Paragraph("4.1 Commodities &amp; resource trade", ST["h2"]))
    story.append(Paragraph(
        f"Structured, transparent trade in {c['commodities']}, with standardised contracts, independent "
        f"quality assay and price referencing, and provenance tracking from source to delivery. The "
        f"objective is fair price discovery and beneficiation closer to source, not merely raw export.",
        ST["body"]))

    story.append(Paragraph("4.2 Shipping &amp; logistics corridors", ST["h2"]))
    eu_gateway = slug in ("netherlands", "belgium", "luxembourg", "switzerland", "liechtenstein", "united-kingdom")
    gateway_clause = (
        "" if eu_gateway else
        " \u2014 with the Port of Rotterdam and the Port of Antwerp-Bruges as principal European gateways \u2014"
    )
    story.append(Paragraph(
        f"Coordinated maritime and inland corridors linking {c['ports']} to partner gateways{gateway_clause}, "
        f"using harmonised customs documentation, electronic bills of lading, and agreed Incoterms to reduce "
        f"dwell time and cost.",
        ST["body"]))

    story.append(Paragraph("4.3 Settlement &amp; payment corridors", ST["h2"]))
    story.append(Paragraph(
        f"Interoperable cross-border payment corridors built on real-time gross settlement (RTGS) and the "
        f"ISO 20022 messaging standard, connecting the domestic systems of the {demonym} \u2014 "
        f"{c['settlement']} \u2014 to partner systems. The design uses established correspondent banking "
        f"and, where available, regional settlement rails such as the Pan-African Payment and Settlement "
        f"System (PAPSS), the SADC-RTGS, and Buna, with payment-versus-payment (PvP) risk reduction, "
        f"bilateral and multilateral netting, and clear settlement finality. All money movement remains on "
        f"the counterparties' own authorised banking rails under their own central-bank oversight.",
        ST["body"]))
    if c.get("csd"):
        story.append(Paragraph(
            f"For securities and collateral, settlement can be aligned with {c['csd']} on a "
            f"delivery-versus-payment (DvP) basis.",
            ST["body"]))

    story.append(Paragraph("4.4 Trade facilitation &amp; finance", ST["h2"]))
    story.append(Paragraph(
        "Trade instruments \u2014 letters of credit, documentary collections, guarantees and supply-chain "
        "finance \u2014 aligned with the African Continental Free Trade Area (AfCFTA) where applicable, and "
        "with recognised international rules (UCP 600, URDG). The aim is to make legitimate trade finance "
        "faster to originate and cheaper to insure.",
        ST["body"]))

    # ---- Governance ----
    story.append(Paragraph("5. Governance, compliance &amp; sovereignty", ST["h1"]))
    for b in _bullets([
        "Sovereignty first: each state retains full control of its own currency, central bank, rails and law. "
        "The framework proposes standards and connectivity, never supervision or substitution.",
        "Compliance by design: KYC, AML/CFT and sanctions screening aligned with FATF standards and each "
        "jurisdiction's regulations; data handled under applicable data-protection law.",
        "Auditability: every corridor transaction is traceable end to end with a correlation reference; "
        "records are immutable and independently reviewable.",
        "Fail-closed operations: the technology layer operates in an observability and diagnostics posture; "
        "it does not execute or reverse payments, which remain with the parties' authorised banks.",
        "Dispute resolution: a defined framework, with recourse to neutral arbitration under mutually "
        "agreed rules.",
    ]):
        story.append(b)

    # ---- KoreNet role ----
    story.append(Paragraph("6. Institutional architecture (the role of KoreNet)", ST["h1"]))
    story.append(Paragraph(
        "KoreNet is proposed strictly as a neutral technology and settlement-infrastructure layer: corridor "
        "orchestration, ISO 20022 messaging, reconciliation, and real-time observability across the "
        "connectivity and settlement tiers. It holds no depositor funds, issues no currency, and moves no "
        "money of its own. Value always flows through the counterparties' regulated banks and central-bank "
        "settlement systems. This separation is deliberate: the parties keep sovereignty and control; the "
        "platform provides transparency, speed and audit.",
        ST["body"]))

    # ---- Roadmap ----
    story.append(Paragraph("7. Proposed roadmap", ST["h1"]))
    story.append(_table([
        ("Phase 1 \u2014 Memorandum", "Non-binding memorandum of understanding: shared objectives, working "
                                      "group, and confidentiality."),
        ("Phase 2 \u2014 Design", "Joint corridor design with the central bank and relevant ministries; "
                                  "legal, compliance and technical scoping."),
        ("Phase 3 \u2014 Pilot", "Limited, supervised technical pilot on a single commodity and a single "
                                 "payment corridor, in a controlled (shadow) posture."),
        ("Phase 4 \u2014 Go-live", "Phased, gated activation of live corridors under the parties' own "
                                   "authorised rails, with full audit and reporting."),
    ]))

    # ---- Invitation ----
    story.append(Paragraph("8. Invitation &amp; next steps", ST["h1"]))
    story.append(Paragraph(
        f"We would be honoured to present this proposal in person to the {c['cb_head']} and to the relevant "
        f"ministries, and to agree a Phase 1 memorandum of understanding. Correspondence may be directed to "
        f"{ORG} at {CONTACT}.",
        ST["body"]))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Respectfully submitted,", ST["body"]))
    story.append(Paragraph(f"{ORG}", ST["h2"]))
    story.append(Paragraph(f"On behalf of the {BRAND} framework \u2014 {ORG_REG}", ST["small"]))
    story.append(Paragraph(
        "This document is a proposal for discussion only. It does not constitute an offer of finance, a "
        "grant, a security, a proof of payment, or a binding commitment, and creates no legal obligation "
        "until reduced to a signed agreement between the parties.",
        ST["small"]))

    doc.build(story)
    return path


def main() -> None:
    import sys
    out_dir = "sovereign_cooperation_proposals_output"
    os.makedirs(out_dir, exist_ok=True)
    which = sys.argv[1:] if len(sys.argv) > 1 else ORDER
    print("=" * 72)
    print(f"{BRAND} SOVEREIGN COOPERATION PROPOSAL GENERATOR")
    print("=" * 72)
    made = []
    for slug in which:
        if slug not in COUNTRIES:
            print(f"  ! unknown country slug: {slug}")
            continue
        p = build(slug, out_dir)
        size = os.path.getsize(p)
        made.append((slug, p, size))
        print(f"  \u2713 {COUNTRIES[slug]['official']:<45} {os.path.basename(p)} ({size:,} bytes)")
    print("-" * 72)
    print(f"Generated {len(made)} proposal(s) into ./{out_dir}/")


if __name__ == "__main__":
    main()
