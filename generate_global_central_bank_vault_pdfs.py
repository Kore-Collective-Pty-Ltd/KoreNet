#!/usr/bin/env python3
"""
Generate Comprehensive Vault PDF Documentation for ALL Central Banks Worldwide.

Produces ONE consolidated PDF per central bank vault, grouped by region,
then packages everything into a ZIP file.

Each PDF is a complete "country binder" containing 11 sections:
- Surety Bond Certificate (50B USD equivalent in local currency)
- Bank Issued Certificate
- KoreNation Certificate with Crest and Seal
- Vault Summary (including location and access details)
- Basic Ops Handbook
- Black Screen (CoreLedger terminal view)
- Official Customer Copy PACS.008 with barcode
- Sovereign Grant Certificate (15% cost of capital: 5% perpetual trade, 5% KC margin, 5% local partners)
- Kore Nation Invitation Letter (addressed to country, with onboarding link)
- Kore Nation Manifesto (branded and sealed)
- Kore Nation Charter (branded and sealed)

All documents are Kore Nation branded with real crest, seal, logo watermark,
and "Kore Collective Signed & Dated" stamp on every page.
"""

import hashlib
import logging
import os
import json
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# We re-use the core PDF generation logic from the Bidvest/BCA script.
# Import everything we need by adjusting sys.path if necessary.
# ---------------------------------------------------------------------------

# Since the main script uses module-level timestamps, we import its functions
# after it has been loaded. We'll dynamically override BANK_CONFIGS.
import sys

TIMESTAMP = datetime.now(timezone.utc)
TS_STR = TIMESTAMP.strftime("%Y%m%d_%H%M%S")
TS_DISPLAY = TIMESTAMP.strftime("%Y-%m-%d %H:%M:%S UTC")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# COMPREHENSIVE CENTRAL BANK DATABASE - Every central bank in the world
# grouped by region, with SWIFT codes, addresses, local currency, and
# approximate USD exchange rates for surety bond conversion.
#
# Base: 50B USD equivalent per central bank (as a sovereign grant)
# Each bank gets surety_amount_local = 50B USD * local_per_usd rate
# Cost of capital: 15% (5% perpetual trade, 5% KC margin, 5% local partners)
# ---------------------------------------------------------------------------

REGIONS = {
    "AFRICA": [
        {"key": "SARB", "bank_name": "South African Reserve Bank", "short_name": "SARB", "swift_code": "RESRZAJJ", "branch_code": "0001", "branch_name": "SARB Head Office", "bank_address": "370 Helen Joseph Street, Pretoria, 0002, South Africa", "brand_color": "#003366", "currency": "ZAR", "country": "South Africa", "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "South African Reserve Bank (SARB)", "compliance_authority": "Financial Intelligence Centre (FIC)", "city": "Pretoria"},
        {"key": "CBN", "bank_name": "Central Bank of Nigeria", "short_name": "CBN", "swift_code": "ABORNGLA", "branch_code": "0001", "branch_name": "CBN Head Office", "bank_address": "Central Business District, Garki, Abuja, Nigeria", "brand_color": "#006633", "currency": "NGN", "country": "Nigeria", "country_code": "NG", "local_per_usd": 1550.0, "regulatory_authority": "Central Bank of Nigeria (CBN)", "compliance_authority": "Nigeria Financial Intelligence Unit (NFIU)", "city": "Abuja"},
        {"key": "CBK", "bank_name": "Central Bank of Kenya", "short_name": "CBK", "swift_code": "CBKEKENA", "branch_code": "0001", "branch_name": "CBK Head Office", "bank_address": "Haile Selassie Avenue, Nairobi, Kenya", "brand_color": "#006600", "currency": "KES", "country": "Kenya", "country_code": "KE", "local_per_usd": 154.0, "regulatory_authority": "Central Bank of Kenya (CBK)", "compliance_authority": "Financial Reporting Centre (FRC)", "city": "Nairobi"},
        {"key": "CBE_ET", "bank_name": "National Bank of Ethiopia", "short_name": "NBE", "swift_code": "NABORETH", "branch_code": "0001", "branch_name": "NBE Head Office", "bank_address": "Africa Avenue, Addis Ababa, Ethiopia", "brand_color": "#009933", "currency": "ETB", "country": "Ethiopia", "country_code": "ET", "local_per_usd": 57.0, "regulatory_authority": "National Bank of Ethiopia (NBE)", "compliance_authority": "Financial Intelligence Centre (FIC)", "city": "Addis Ababa"},
        {"key": "BOG", "bank_name": "Bank of Ghana", "short_name": "BOG", "swift_code": "BAGHGHAC", "branch_code": "0001", "branch_name": "BOG Head Office", "bank_address": "1 Thorpe Road, Accra, Ghana", "brand_color": "#003399", "currency": "GHS", "country": "Ghana", "country_code": "GH", "local_per_usd": 15.0, "regulatory_authority": "Bank of Ghana (BOG)", "compliance_authority": "Financial Intelligence Centre (FIC)", "city": "Accra"},
        {"key": "BOU", "bank_name": "Bank of Uganda", "short_name": "BOU", "swift_code": "BOROUGKA", "branch_code": "0001", "branch_name": "BOU Head Office", "bank_address": "37/43 Kampala Road, Kampala, Uganda", "brand_color": "#003366", "currency": "UGX", "country": "Uganda", "country_code": "UG", "local_per_usd": 3780.0, "regulatory_authority": "Bank of Uganda (BOU)", "compliance_authority": "Financial Intelligence Authority (FIA)", "city": "Kampala"},
        {"key": "BOT", "bank_name": "Bank of Tanzania", "short_name": "BOT", "swift_code": "BKTZTZTZ", "branch_code": "0001", "branch_name": "BOT Head Office", "bank_address": "10 Mirambo Street, Dar es Salaam, Tanzania", "brand_color": "#006633", "currency": "TZS", "country": "Tanzania", "country_code": "TZ", "local_per_usd": 2630.0, "regulatory_authority": "Bank of Tanzania (BOT)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Dar es Salaam"},
        {"key": "RBZ", "bank_name": "Reserve Bank of Zimbabwe", "short_name": "RBZ", "swift_code": "RBZWZWHX", "branch_code": "0001", "branch_name": "RBZ Head Office", "bank_address": "80 Samora Machel Avenue, Harare, Zimbabwe", "brand_color": "#006600", "currency": "ZWL", "country": "Zimbabwe", "country_code": "ZW", "local_per_usd": 6400.0, "regulatory_authority": "Reserve Bank of Zimbabwe (RBZ)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Harare"},
        {"key": "BRB", "bank_name": "Bank of the Republic of Burundi", "short_name": "BRB", "swift_code": "BKRBBIDI", "branch_code": "0001", "branch_name": "BRB Head Office", "bank_address": "Boulevard de la Liberté, Bujumbura, Burundi", "brand_color": "#003366", "currency": "BIF", "country": "Burundi", "country_code": "BI", "local_per_usd": 2860.0, "regulatory_authority": "Banque de la République du Burundi", "compliance_authority": "CENAREF", "city": "Bujumbura"},
        {"key": "BNR", "bank_name": "National Bank of Rwanda", "short_name": "BNR", "swift_code": "ABORWKIG", "branch_code": "0001", "branch_name": "BNR Head Office", "bank_address": "KN 6 Avenue, Kigali, Rwanda", "brand_color": "#003399", "currency": "RWF", "country": "Rwanda", "country_code": "RW", "local_per_usd": 1350.0, "regulatory_authority": "National Bank of Rwanda (BNR)", "compliance_authority": "Financial Investigation Unit (FIU)", "city": "Kigali"},
        {"key": "CBE_EG", "bank_name": "Central Bank of Egypt", "short_name": "CBE", "swift_code": "CBEGEGCX", "branch_code": "0001", "branch_name": "CBE Head Office", "bank_address": "54 El Gomhoreya Street, Cairo, Egypt", "brand_color": "#003366", "currency": "EGP", "country": "Egypt", "country_code": "EG", "local_per_usd": 50.0, "regulatory_authority": "Central Bank of Egypt (CBE)", "compliance_authority": "Anti-Money Laundering Unit (AMLU)", "city": "Cairo"},
        {"key": "BAM", "bank_name": "Bank Al-Maghrib", "short_name": "BAM", "swift_code": "BKAMMAMC", "branch_code": "0001", "branch_name": "BAM Head Office", "bank_address": "277 Avenue Mohammed V, Rabat, Morocco", "brand_color": "#006633", "currency": "MAD", "country": "Morocco", "country_code": "MA", "local_per_usd": 10.0, "regulatory_authority": "Bank Al-Maghrib (BAM)", "compliance_authority": "UTRF", "city": "Rabat"},
        {"key": "BCT", "bank_name": "Central Bank of Tunisia", "short_name": "BCT", "swift_code": "BCTUTNTT", "branch_code": "0001", "branch_name": "BCT Head Office", "bank_address": "25 Rue Hédi Nouira, Tunis, Tunisia", "brand_color": "#CC0000", "currency": "TND", "country": "Tunisia", "country_code": "TN", "local_per_usd": 3.1, "regulatory_authority": "Banque Centrale de Tunisie (BCT)", "compliance_authority": "CTAF", "city": "Tunis"},
        {"key": "BA", "bank_name": "Bank of Algeria", "short_name": "BA", "swift_code": "ABCODZZD", "branch_code": "0001", "branch_name": "BA Head Office", "bank_address": "38 Avenue Franklin Roosevelt, Algiers, Algeria", "brand_color": "#006633", "currency": "DZD", "country": "Algeria", "country_code": "DZ", "local_per_usd": 135.0, "regulatory_authority": "Banque d'Algérie (BA)", "compliance_authority": "CTRF", "city": "Algiers"},
        {"key": "BCEAO", "bank_name": "Central Bank of West African States", "short_name": "BCEAO", "swift_code": "BABORSNB", "branch_code": "0001", "branch_name": "BCEAO Head Office", "bank_address": "Avenue Abdoulaye Fadiga, Dakar, Senegal", "brand_color": "#003366", "currency": "XOF", "country": "Senegal (WAEMU)", "country_code": "SN", "local_per_usd": 610.0, "regulatory_authority": "BCEAO", "compliance_authority": "CENTIF", "city": "Dakar"},
        {"key": "BEAC", "bank_name": "Bank of Central African States", "short_name": "BEAC", "swift_code": "BEABORYA", "branch_code": "0001", "branch_name": "BEAC Head Office", "bank_address": "736 Avenue Monseigneur Vogt, Yaoundé, Cameroon", "brand_color": "#006633", "currency": "XAF", "country": "Cameroon (CEMAC)", "country_code": "CM", "local_per_usd": 610.0, "regulatory_authority": "BEAC", "compliance_authority": "ANIF", "city": "Yaoundé"},
        {"key": "BOM_MZ", "bank_name": "Bank of Mozambique", "short_name": "BOM", "swift_code": "BQCMMZMX", "branch_code": "0001", "branch_name": "BOM Head Office", "bank_address": "Av. 25 de Setembro 1695, Maputo, Mozambique", "brand_color": "#CC0000", "currency": "MZN", "country": "Mozambique", "country_code": "MZ", "local_per_usd": 63.0, "regulatory_authority": "Banco de Moçambique", "compliance_authority": "GIFIM", "city": "Maputo"},
        {"key": "BNA", "bank_name": "National Bank of Angola", "short_name": "BNA", "swift_code": "BABORLUA", "branch_code": "0001", "branch_name": "BNA Head Office", "bank_address": "Av. 4 de Fevereiro 151, Luanda, Angola", "brand_color": "#003366", "currency": "AOA", "country": "Angola", "country_code": "AO", "local_per_usd": 840.0, "regulatory_authority": "Banco Nacional de Angola (BNA)", "compliance_authority": "UIF", "city": "Luanda"},
        {"key": "BOZ", "bank_name": "Bank of Zambia", "short_name": "BOZ", "swift_code": "BKZAZMLX", "branch_code": "0001", "branch_name": "BOZ Head Office", "bank_address": "Bank Square, Cairo Road, Lusaka, Zambia", "brand_color": "#006633", "currency": "ZMW", "country": "Zambia", "country_code": "ZM", "local_per_usd": 27.0, "regulatory_authority": "Bank of Zambia (BOZ)", "compliance_authority": "Financial Intelligence Centre (FIC)", "city": "Lusaka"},
        {"key": "RBMW", "bank_name": "Reserve Bank of Malawi", "short_name": "RBM", "swift_code": "RBMAMWMW", "branch_code": "0001", "branch_name": "RBM Head Office", "bank_address": "Convention Drive, Lilongwe, Malawi", "brand_color": "#CC0000", "currency": "MWK", "country": "Malawi", "country_code": "MW", "local_per_usd": 1740.0, "regulatory_authority": "Reserve Bank of Malawi (RBM)", "compliance_authority": "Financial Intelligence Authority (FIA)", "city": "Lilongwe"},
        {"key": "BOB_BW", "bank_name": "Bank of Botswana", "short_name": "BOB", "swift_code": "BOBRBWGX", "branch_code": "0001", "branch_name": "BOB Head Office", "bank_address": "17938 Khama Crescent, Gaborone, Botswana", "brand_color": "#003366", "currency": "BWP", "country": "Botswana", "country_code": "BW", "local_per_usd": 13.6, "regulatory_authority": "Bank of Botswana (BOB)", "compliance_authority": "Financial Intelligence Agency (FIA)", "city": "Gaborone"},
        {"key": "BOM_MU", "bank_name": "Bank of Mauritius", "short_name": "BOM", "swift_code": "BABORMU2", "branch_code": "0001", "branch_name": "BOM Head Office", "bank_address": "Sir William Newton Street, Port Louis, Mauritius", "brand_color": "#003366", "currency": "MUR", "country": "Mauritius", "country_code": "MU", "local_per_usd": 46.0, "regulatory_authority": "Bank of Mauritius (BOM)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Port Louis"},
        {"key": "CBL", "bank_name": "Central Bank of Liberia", "short_name": "CBL", "swift_code": "ABORLDMO", "branch_code": "0001", "branch_name": "CBL Head Office", "bank_address": "Corner of Warren & Carey Streets, Monrovia, Liberia", "brand_color": "#003366", "currency": "LRD", "country": "Liberia", "country_code": "LR", "local_per_usd": 192.0, "regulatory_authority": "Central Bank of Liberia (CBL)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Monrovia"},
        {"key": "BSL", "bank_name": "Bank of Sierra Leone", "short_name": "BSL", "swift_code": "ABORSLFR", "branch_code": "0001", "branch_name": "BSL Head Office", "bank_address": "Siaka Stevens Street, Freetown, Sierra Leone", "brand_color": "#006633", "currency": "SLE", "country": "Sierra Leone", "country_code": "SL", "local_per_usd": 22.5, "regulatory_authority": "Bank of Sierra Leone (BSL)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Freetown"},
        {"key": "BON", "bank_name": "Bank of Namibia", "short_name": "BON", "swift_code": "BABORNAN", "branch_code": "0001", "branch_name": "BON Head Office", "bank_address": "71 Robert Mugabe Avenue, Windhoek, Namibia", "brand_color": "#003366", "currency": "NAD", "country": "Namibia", "country_code": "NA", "local_per_usd": 18.18, "regulatory_authority": "Bank of Namibia (BON)", "compliance_authority": "Financial Intelligence Centre (FIC)", "city": "Windhoek"},
        {"key": "CBS_SC", "bank_name": "Central Bank of Seychelles", "short_name": "CBS", "swift_code": "CBSETRSC", "branch_code": "0001", "branch_name": "CBS Head Office", "bank_address": "Independence Avenue, Victoria, Seychelles", "brand_color": "#003366", "currency": "SCR", "country": "Seychelles", "country_code": "SC", "local_per_usd": 14.0, "regulatory_authority": "Central Bank of Seychelles (CBS)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Victoria"},
        {"key": "CBE_SZ", "bank_name": "Central Bank of Eswatini", "short_name": "CBE", "swift_code": "CBORSZM2", "branch_code": "0001", "branch_name": "CBE Head Office", "bank_address": "Mahlokohla Street, Mbabane, Eswatini", "brand_color": "#003366", "currency": "SZL", "country": "Eswatini", "country_code": "SZ", "local_per_usd": 18.18, "regulatory_authority": "Central Bank of Eswatini (CBE)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Mbabane"},
        {"key": "CBL_LS", "bank_name": "Central Bank of Lesotho", "short_name": "CBL", "swift_code": "ABORLSMA", "branch_code": "0001", "branch_name": "CBL Head Office", "bank_address": "Corner Airport & Moshoeshoe Roads, Maseru, Lesotho", "brand_color": "#003366", "currency": "LSL", "country": "Lesotho", "country_code": "LS", "local_per_usd": 18.18, "regulatory_authority": "Central Bank of Lesotho (CBL)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Maseru"},
        {"key": "BCC_CD", "bank_name": "Central Bank of Congo", "short_name": "BCC", "swift_code": "ABORCDZZ", "branch_code": "0001", "branch_name": "BCC Head Office", "bank_address": "Boulevard Colonel Tshatshi, Kinshasa, DR Congo", "brand_color": "#003366", "currency": "CDF", "country": "DR Congo", "country_code": "CD", "local_per_usd": 2780.0, "regulatory_authority": "Banque Centrale du Congo (BCC)", "compliance_authority": "CENAREF", "city": "Kinshasa"},
        {"key": "CBS_SO", "bank_name": "Central Bank of Somalia", "short_name": "CBS", "swift_code": "ABORSOMO", "branch_code": "0001", "branch_name": "CBS Head Office", "bank_address": "Corso Somalia, Mogadishu, Somalia", "brand_color": "#003399", "currency": "SOS", "country": "Somalia", "country_code": "SO", "local_per_usd": 571.0, "regulatory_authority": "Central Bank of Somalia", "compliance_authority": "Financial Reporting Center (FRC)", "city": "Mogadishu"},
        {"key": "BBS", "bank_name": "Central Bank of South Sudan", "short_name": "BOSS", "swift_code": "ABORSSJB", "branch_code": "0001", "branch_name": "BOSS Head Office", "bank_address": "Juba, South Sudan", "brand_color": "#003366", "currency": "SSP", "country": "South Sudan", "country_code": "SS", "local_per_usd": 1300.0, "regulatory_authority": "Bank of South Sudan (BOSS)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Juba"},
    ],
    "ASIA_PACIFIC": [
        {"key": "PBOC", "bank_name": "People's Bank of China", "short_name": "PBOC", "swift_code": "BKCHCNBJ", "branch_code": "0001", "branch_name": "PBOC Head Office", "bank_address": "32 Chengfang Street, Xicheng District, Beijing, China", "brand_color": "#CC0000", "currency": "CNY", "country": "China", "country_code": "CN", "local_per_usd": 7.25, "regulatory_authority": "People's Bank of China (PBOC)", "compliance_authority": "China Anti-Money Laundering Monitoring and Analysis Center", "city": "Beijing"},
        {"key": "BOJ", "bank_name": "Bank of Japan", "short_name": "BOJ", "swift_code": "BOJPJPJT", "branch_code": "0001", "branch_name": "BOJ Head Office", "bank_address": "2-1-1 Nihonbashi-Hongokucho, Chuo-ku, Tokyo, Japan", "brand_color": "#003366", "currency": "JPY", "country": "Japan", "country_code": "JP", "local_per_usd": 150.0, "regulatory_authority": "Bank of Japan (BOJ)", "compliance_authority": "Japan Financial Intelligence Center (JAFIC)", "city": "Tokyo"},
        {"key": "BOK", "bank_name": "Bank of Korea", "short_name": "BOK", "swift_code": "BOKRKRSE", "branch_code": "0001", "branch_name": "BOK Head Office", "bank_address": "67 Sejong-daero, Jung-gu, Seoul, South Korea", "brand_color": "#003366", "currency": "KRW", "country": "South Korea", "country_code": "KR", "local_per_usd": 1350.0, "regulatory_authority": "Bank of Korea (BOK)", "compliance_authority": "Korea Financial Intelligence Unit (KoFIU)", "city": "Seoul"},
        {"key": "RBI", "bank_name": "Reserve Bank of India", "short_name": "RBI", "swift_code": "RBININBB", "branch_code": "0001", "branch_name": "RBI Head Office", "bank_address": "Shahid Bhagat Singh Road, Fort, Mumbai, India", "brand_color": "#003366", "currency": "INR", "country": "India", "country_code": "IN", "local_per_usd": 83.0, "regulatory_authority": "Reserve Bank of India (RBI)", "compliance_authority": "Financial Intelligence Unit-India (FIU-IND)", "city": "Mumbai"},
        {"key": "BI_ID", "bank_name": "Bank Indonesia", "short_name": "BI", "swift_code": "BEIKIDJX", "branch_code": "0001", "branch_name": "BI Head Office", "bank_address": "Jl. M.H. Thamrin No. 2, Jakarta, Indonesia", "brand_color": "#003DA5", "currency": "IDR", "country": "Indonesia", "country_code": "ID", "local_per_usd": 15800.0, "regulatory_authority": "Bank Indonesia (BI)", "compliance_authority": "Otoritas Jasa Keuangan (OJK)", "city": "Jakarta", "usd_override": 75_000_000_000.00},
        {"key": "BSP", "bank_name": "Bangko Sentral ng Pilipinas", "short_name": "BSP", "swift_code": "BSPPPHM1", "branch_code": "0001", "branch_name": "BSP Head Office", "bank_address": "A. Mabini Street, Malate, Manila, Philippines", "brand_color": "#003366", "currency": "PHP", "country": "Philippines", "country_code": "PH", "local_per_usd": 56.0, "regulatory_authority": "Bangko Sentral ng Pilipinas (BSP)", "compliance_authority": "Anti-Money Laundering Council (AMLC)", "city": "Manila"},
        {"key": "BOT_TH", "bank_name": "Bank of Thailand", "short_name": "BOT", "swift_code": "BOTHTXBK", "branch_code": "0001", "branch_name": "BOT Head Office", "bank_address": "273 Samsen Road, Phra Nakhon, Bangkok, Thailand", "brand_color": "#003366", "currency": "THB", "country": "Thailand", "country_code": "TH", "local_per_usd": 35.0, "regulatory_authority": "Bank of Thailand (BOT)", "compliance_authority": "Anti-Money Laundering Office (AMLO)", "city": "Bangkok"},
        {"key": "SBV", "bank_name": "State Bank of Vietnam", "short_name": "SBV", "swift_code": "SBVNVNVX", "branch_code": "0001", "branch_name": "SBV Head Office", "bank_address": "49 Ly Thai To Street, Hoan Kiem, Hanoi, Vietnam", "brand_color": "#CC0000", "currency": "VND", "country": "Vietnam", "country_code": "VN", "local_per_usd": 25400.0, "regulatory_authority": "State Bank of Vietnam (SBV)", "compliance_authority": "Anti-Money Laundering Department (AMLD)", "city": "Hanoi"},
        {"key": "BNM", "bank_name": "Bank Negara Malaysia", "short_name": "BNM", "swift_code": "BNMAMYKL", "branch_code": "0001", "branch_name": "BNM Head Office", "bank_address": "Jalan Dato' Onn, Kuala Lumpur, Malaysia", "brand_color": "#003366", "currency": "MYR", "country": "Malaysia", "country_code": "MY", "local_per_usd": 4.7, "regulatory_authority": "Bank Negara Malaysia (BNM)", "compliance_authority": "Financial Intelligence and Enforcement Department", "city": "Kuala Lumpur"},
        {"key": "MAS", "bank_name": "Monetary Authority of Singapore", "short_name": "MAS", "swift_code": "MAABORSG", "branch_code": "0001", "branch_name": "MAS Head Office", "bank_address": "10 Shenton Way, Singapore", "brand_color": "#003366", "currency": "SGD", "country": "Singapore", "country_code": "SG", "local_per_usd": 1.35, "regulatory_authority": "Monetary Authority of Singapore (MAS)", "compliance_authority": "Suspicious Transaction Reporting Office (STRO)", "city": "Singapore"},
        {"key": "HKMA", "bank_name": "Hong Kong Monetary Authority", "short_name": "HKMA", "swift_code": "HKMAAEAH", "branch_code": "0001", "branch_name": "HKMA Head Office", "bank_address": "55th Floor, Two International Finance Centre, Hong Kong", "brand_color": "#003366", "currency": "HKD", "country": "Hong Kong SAR", "country_code": "HK", "local_per_usd": 7.8, "regulatory_authority": "Hong Kong Monetary Authority (HKMA)", "compliance_authority": "Joint Financial Intelligence Unit (JFIU)", "city": "Hong Kong"},
        {"key": "CBC_TW", "bank_name": "Central Bank of the Republic of China (Taiwan)", "short_name": "CBC", "swift_code": "CBCTTWTP", "branch_code": "0001", "branch_name": "CBC Head Office", "bank_address": "2 Roosevelt Road, Sec. 1, Taipei, Taiwan", "brand_color": "#003366", "currency": "TWD", "country": "Taiwan", "country_code": "TW", "local_per_usd": 32.0, "regulatory_authority": "Central Bank of the Republic of China", "compliance_authority": "Anti-Money Laundering Division (AMLD)", "city": "Taipei"},
        {"key": "RBA", "bank_name": "Reserve Bank of Australia", "short_name": "RBA", "swift_code": "RABORAU2", "branch_code": "0001", "branch_name": "RBA Head Office", "bank_address": "65 Martin Place, Sydney, NSW 2000, Australia", "brand_color": "#003366", "currency": "AUD", "country": "Australia", "country_code": "AU", "local_per_usd": 1.55, "regulatory_authority": "Reserve Bank of Australia (RBA)", "compliance_authority": "Australian Transaction Reports and Analysis Centre (AUSTRAC)", "city": "Sydney"},
        {"key": "RBNZ", "bank_name": "Reserve Bank of New Zealand", "short_name": "RBNZ", "swift_code": "RBNZNZ22", "branch_code": "0001", "branch_name": "RBNZ Head Office", "bank_address": "2 The Terrace, Wellington, New Zealand", "brand_color": "#003366", "currency": "NZD", "country": "New Zealand", "country_code": "NZ", "local_per_usd": 1.68, "regulatory_authority": "Reserve Bank of New Zealand (RBNZ)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Wellington"},
        {"key": "SBP", "bank_name": "State Bank of Pakistan", "short_name": "SBP", "swift_code": "SBPAPKKA", "branch_code": "0001", "branch_name": "SBP Head Office", "bank_address": "I.I. Chundrigar Road, Karachi, Pakistan", "brand_color": "#006633", "currency": "PKR", "country": "Pakistan", "country_code": "PK", "local_per_usd": 278.0, "regulatory_authority": "State Bank of Pakistan (SBP)", "compliance_authority": "Financial Monitoring Unit (FMU)", "city": "Karachi"},
        {"key": "CBSL", "bank_name": "Central Bank of Sri Lanka", "short_name": "CBSL", "swift_code": "CBCXLKLX", "branch_code": "0001", "branch_name": "CBSL Head Office", "bank_address": "30 Janadhipathi Mawatha, Colombo, Sri Lanka", "brand_color": "#003366", "currency": "LKR", "country": "Sri Lanka", "country_code": "LK", "local_per_usd": 310.0, "regulatory_authority": "Central Bank of Sri Lanka (CBSL)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Colombo"},
        {"key": "BB_BD", "bank_name": "Bangladesh Bank", "short_name": "BB", "swift_code": "BBABORDD", "branch_code": "0001", "branch_name": "BB Head Office", "bank_address": "Motijheel, Dhaka, Bangladesh", "brand_color": "#006633", "currency": "BDT", "country": "Bangladesh", "country_code": "BD", "local_per_usd": 110.0, "regulatory_authority": "Bangladesh Bank (BB)", "compliance_authority": "Bangladesh Financial Intelligence Unit (BFIU)", "city": "Dhaka"},
        {"key": "NRB", "bank_name": "Nepal Rastra Bank", "short_name": "NRB", "swift_code": "NABORKTM", "branch_code": "0001", "branch_name": "NRB Head Office", "bank_address": "Baluwatar, Kathmandu, Nepal", "brand_color": "#003366", "currency": "NPR", "country": "Nepal", "country_code": "NP", "local_per_usd": 133.0, "regulatory_authority": "Nepal Rastra Bank (NRB)", "compliance_authority": "Financial Information Unit (FIU)", "city": "Kathmandu"},
        {"key": "RMA", "bank_name": "Royal Monetary Authority of Bhutan", "short_name": "RMA", "swift_code": "RMABBTTH", "branch_code": "0001", "branch_name": "RMA Head Office", "bank_address": "Thimphu, Bhutan", "brand_color": "#FF6600", "currency": "BTN", "country": "Bhutan", "country_code": "BT", "local_per_usd": 83.0, "regulatory_authority": "Royal Monetary Authority of Bhutan (RMA)", "compliance_authority": "Financial Intelligence Department", "city": "Thimphu"},
        {"key": "NBC", "bank_name": "National Bank of Cambodia", "short_name": "NBC", "swift_code": "BABORKHP", "branch_code": "0001", "branch_name": "NBC Head Office", "bank_address": "22-24 Preah Norodom Boulevard, Phnom Penh, Cambodia", "brand_color": "#003366", "currency": "KHR", "country": "Cambodia", "country_code": "KH", "local_per_usd": 4100.0, "regulatory_authority": "National Bank of Cambodia (NBC)", "compliance_authority": "Cambodia Financial Intelligence Unit (CAFIU)", "city": "Phnom Penh"},
        {"key": "BOL_LA", "bank_name": "Bank of the Lao PDR", "short_name": "BOL", "swift_code": "BABORLAV", "branch_code": "0001", "branch_name": "BOL Head Office", "bank_address": "Yonnet Road, Vientiane, Lao PDR", "brand_color": "#CC0000", "currency": "LAK", "country": "Laos", "country_code": "LA", "local_per_usd": 21000.0, "regulatory_authority": "Bank of the Lao PDR (BOL)", "compliance_authority": "Anti-Money Laundering Intelligence Office (AMLIO)", "city": "Vientiane"},
        {"key": "CBM_MM", "bank_name": "Central Bank of Myanmar", "short_name": "CBM", "swift_code": "CBMMMMRG", "branch_code": "0001", "branch_name": "CBM Head Office", "bank_address": "Naypyidaw, Myanmar", "brand_color": "#006633", "currency": "MMK", "country": "Myanmar", "country_code": "MM", "local_per_usd": 2100.0, "regulatory_authority": "Central Bank of Myanmar (CBM)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Naypyidaw"},
        {"key": "BOM_MN", "bank_name": "Bank of Mongolia", "short_name": "BOM", "swift_code": "BABORMNUB", "branch_code": "0001", "branch_name": "BOM Head Office", "bank_address": "Baga toiruu 9, Ulaanbaatar, Mongolia", "brand_color": "#003366", "currency": "MNT", "country": "Mongolia", "country_code": "MN", "local_per_usd": 3450.0, "regulatory_authority": "Bank of Mongolia (BOM)", "compliance_authority": "Financial Information Unit (FIU)", "city": "Ulaanbaatar"},
        {"key": "RBFJ", "bank_name": "Reserve Bank of Fiji", "short_name": "RBF", "swift_code": "RBFBFJFJ", "branch_code": "0001", "branch_name": "RBF Head Office", "bank_address": "Pratt Street, Suva, Fiji", "brand_color": "#003366", "currency": "FJD", "country": "Fiji", "country_code": "FJ", "local_per_usd": 2.25, "regulatory_authority": "Reserve Bank of Fiji (RBF)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Suva"},
        {"key": "NRBT", "bank_name": "National Reserve Bank of Tonga", "short_name": "NRBT", "swift_code": "NRBTORTO", "branch_code": "0001", "branch_name": "NRBT Head Office", "bank_address": "Salote Road, Nuku'alofa, Tonga", "brand_color": "#CC0000", "currency": "TOP", "country": "Tonga", "country_code": "TO", "local_per_usd": 2.35, "regulatory_authority": "National Reserve Bank of Tonga (NRBT)", "compliance_authority": "Transaction Reporting Authority", "city": "Nuku'alofa"},
        {"key": "CBS_WS", "bank_name": "Central Bank of Samoa", "short_name": "CBS", "swift_code": "ABORWSAP", "branch_code": "0001", "branch_name": "CBS Head Office", "bank_address": "Apia, Samoa", "brand_color": "#003366", "currency": "WST", "country": "Samoa", "country_code": "WS", "local_per_usd": 2.75, "regulatory_authority": "Central Bank of Samoa (CBS)", "compliance_authority": "Money Laundering Prevention Authority", "city": "Apia"},
        {"key": "RBVN", "bank_name": "Reserve Bank of Vanuatu", "short_name": "RBV", "swift_code": "RBVNVUVU", "branch_code": "0001", "branch_name": "RBV Head Office", "bank_address": "Port Vila, Vanuatu", "brand_color": "#006633", "currency": "VUV", "country": "Vanuatu", "country_code": "VU", "local_per_usd": 120.0, "regulatory_authority": "Reserve Bank of Vanuatu (RBV)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Port Vila"},
        {"key": "BPNG", "bank_name": "Bank of Papua New Guinea", "short_name": "BPNG", "swift_code": "BKPGPGPM", "branch_code": "0001", "branch_name": "BPNG Head Office", "bank_address": "Douglas Street, Port Moresby, Papua New Guinea", "brand_color": "#CC0000", "currency": "PGK", "country": "Papua New Guinea", "country_code": "PG", "local_per_usd": 3.8, "regulatory_authority": "Bank of Papua New Guinea (BPNG)", "compliance_authority": "Financial Analysis and Supervision Unit (FASU)", "city": "Port Moresby"},
    ],
    "EUROPE": [
        {"key": "ECB", "bank_name": "European Central Bank", "short_name": "ECB", "swift_code": "ECBFDEFF", "branch_code": "0001", "branch_name": "ECB Head Office", "bank_address": "Sonnemannstrasse 20, 60314 Frankfurt am Main, Germany", "brand_color": "#003399", "currency": "EUR", "country": "Eurozone (EU)", "country_code": "EU", "local_per_usd": 0.92, "regulatory_authority": "European Central Bank (ECB)", "compliance_authority": "European Banking Authority (EBA)", "city": "Frankfurt"},
        {"key": "BUBA", "bank_name": "Deutsche Bundesbank", "short_name": "Bundesbank", "swift_code": "MARKDEFF", "branch_code": "0001", "branch_name": "Bundesbank Head Office", "bank_address": "Wilhelm-Epstein-Strasse 14, 60431 Frankfurt am Main, Germany", "brand_color": "#003366", "currency": "EUR", "country": "Germany", "country_code": "DE", "local_per_usd": 0.92, "regulatory_authority": "Deutsche Bundesbank / BaFin", "compliance_authority": "Financial Intelligence Unit (FIU) Germany", "city": "Frankfurt", "usd_override": 200_000_000_000.00},
        {"key": "DNB_NL", "bank_name": "De Nederlandsche Bank", "short_name": "DNB", "swift_code": "DNBANLAA", "branch_code": "0001", "branch_name": "DNB Head Office", "bank_address": "Westeinde 1, 1017 ZN Amsterdam, Netherlands", "brand_color": "#003366", "currency": "EUR", "country": "Netherlands", "country_code": "NL", "local_per_usd": 0.92, "regulatory_authority": "De Nederlandsche Bank (DNB)", "compliance_authority": "Financial Intelligence Unit Netherlands (FIU-NL)", "city": "Amsterdam", "usd_override": 100_000_000_000.00},
        {"key": "BOE", "bank_name": "Bank of England", "short_name": "BOE", "swift_code": "BKENGB2L", "branch_code": "0001", "branch_name": "BOE Head Office", "bank_address": "Threadneedle Street, London EC2R 8AH, United Kingdom", "brand_color": "#003366", "currency": "GBP", "country": "United Kingdom", "country_code": "GB", "local_per_usd": 0.79, "regulatory_authority": "Bank of England (BOE)", "compliance_authority": "Financial Conduct Authority (FCA)", "city": "London", "usd_override": 200_000_000_000.00},
        {"key": "SNB", "bank_name": "Swiss National Bank", "short_name": "SNB", "swift_code": "SNBZCHZZ", "branch_code": "0001", "branch_name": "SNB Head Office", "bank_address": "Bundesplatz 1, 3003 Bern, Switzerland", "brand_color": "#CC0000", "currency": "CHF", "country": "Switzerland", "country_code": "CH", "local_per_usd": 0.88, "regulatory_authority": "Swiss National Bank (SNB)", "compliance_authority": "FINMA", "city": "Bern"},
        {"key": "RIKSBANK", "bank_name": "Sveriges Riksbank", "short_name": "Riksbank", "swift_code": "RIKSSESS", "branch_code": "0001", "branch_name": "Riksbank Head Office", "bank_address": "Brunkebergstorg 11, Stockholm, Sweden", "brand_color": "#003366", "currency": "SEK", "country": "Sweden", "country_code": "SE", "local_per_usd": 10.5, "regulatory_authority": "Sveriges Riksbank", "compliance_authority": "Finansinspektionen", "city": "Stockholm"},
        {"key": "NORGES", "bank_name": "Norges Bank", "short_name": "NB", "swift_code": "NBORNOKK", "branch_code": "0001", "branch_name": "NB Head Office", "bank_address": "Bankplassen 2, Oslo, Norway", "brand_color": "#003366", "currency": "NOK", "country": "Norway", "country_code": "NO", "local_per_usd": 10.8, "regulatory_authority": "Norges Bank", "compliance_authority": "Finanstilsynet", "city": "Oslo"},
        {"key": "DNB", "bank_name": "Danmarks Nationalbank", "short_name": "DNB", "swift_code": "DABORDK2", "branch_code": "0001", "branch_name": "DNB Head Office", "bank_address": "Havnegade 5, Copenhagen, Denmark", "brand_color": "#003366", "currency": "DKK", "country": "Denmark", "country_code": "DK", "local_per_usd": 6.9, "regulatory_authority": "Danmarks Nationalbank", "compliance_authority": "Finanstilsynet", "city": "Copenhagen"},
        {"key": "NBP", "bank_name": "National Bank of Poland", "short_name": "NBP", "swift_code": "NBPLPLPW", "branch_code": "0001", "branch_name": "NBP Head Office", "bank_address": "ul. Świętokrzyska 11/21, Warsaw, Poland", "brand_color": "#003366", "currency": "PLN", "country": "Poland", "country_code": "PL", "local_per_usd": 4.0, "regulatory_authority": "National Bank of Poland (NBP)", "compliance_authority": "General Inspector of Financial Information", "city": "Warsaw"},
        {"key": "CNB", "bank_name": "Czech National Bank", "short_name": "CNB", "swift_code": "CNBOCZPP", "branch_code": "0001", "branch_name": "CNB Head Office", "bank_address": "Na Příkopě 28, Prague, Czech Republic", "brand_color": "#003366", "currency": "CZK", "country": "Czech Republic", "country_code": "CZ", "local_per_usd": 23.0, "regulatory_authority": "Czech National Bank (CNB)", "compliance_authority": "Financial Analytical Office (FAU)", "city": "Prague"},
        {"key": "MNB", "bank_name": "Magyar Nemzeti Bank", "short_name": "MNB", "swift_code": "MABORHUB", "branch_code": "0001", "branch_name": "MNB Head Office", "bank_address": "Szabadság tér 9, Budapest, Hungary", "brand_color": "#003366", "currency": "HUF", "country": "Hungary", "country_code": "HU", "local_per_usd": 370.0, "regulatory_authority": "Magyar Nemzeti Bank (MNB)", "compliance_authority": "National Tax and Customs Administration", "city": "Budapest"},
        {"key": "NBR", "bank_name": "National Bank of Romania", "short_name": "NBR", "swift_code": "NABORBU2", "branch_code": "0001", "branch_name": "NBR Head Office", "bank_address": "25 Lipscani Street, Bucharest, Romania", "brand_color": "#003366", "currency": "RON", "country": "Romania", "country_code": "RO", "local_per_usd": 4.6, "regulatory_authority": "National Bank of Romania (NBR)", "compliance_authority": "National Office for Prevention and Control of Money Laundering", "city": "Bucharest"},
        {"key": "BNB", "bank_name": "Bulgarian National Bank", "short_name": "BNB", "swift_code": "BNBGBGSD", "branch_code": "0001", "branch_name": "BNB Head Office", "bank_address": "1 Alexander Battenberg Square, Sofia, Bulgaria", "brand_color": "#003366", "currency": "BGN", "country": "Bulgaria", "country_code": "BG", "local_per_usd": 1.8, "regulatory_authority": "Bulgarian National Bank (BNB)", "compliance_authority": "Financial Intelligence Directorate (FID)", "city": "Sofia"},
        {"key": "NBS", "bank_name": "National Bank of Serbia", "short_name": "NBS", "swift_code": "NBSRRSBE", "branch_code": "0001", "branch_name": "NBS Head Office", "bank_address": "Kralja Petra 12, Belgrade, Serbia", "brand_color": "#003366", "currency": "RSD", "country": "Serbia", "country_code": "RS", "local_per_usd": 108.0, "regulatory_authority": "National Bank of Serbia (NBS)", "compliance_authority": "Administration for the Prevention of Money Laundering", "city": "Belgrade"},
        {"key": "HNBU", "bank_name": "Croatian National Bank", "short_name": "HNB", "swift_code": "HNBAHRZG", "branch_code": "0001", "branch_name": "HNB Head Office", "bank_address": "Trg hrvatskih velikana 3, Zagreb, Croatia", "brand_color": "#003399", "currency": "EUR", "country": "Croatia", "country_code": "HR", "local_per_usd": 0.92, "regulatory_authority": "Croatian National Bank (HNB)", "compliance_authority": "Anti-Money Laundering Office", "city": "Zagreb"},
        {"key": "NBU", "bank_name": "National Bank of Ukraine", "short_name": "NBU", "swift_code": "NBORORUA", "branch_code": "0001", "branch_name": "NBU Head Office", "bank_address": "9 Instytutska Street, Kyiv, Ukraine", "brand_color": "#003366", "currency": "UAH", "country": "Ukraine", "country_code": "UA", "local_per_usd": 41.0, "regulatory_authority": "National Bank of Ukraine (NBU)", "compliance_authority": "State Financial Monitoring Service", "city": "Kyiv"},
        {"key": "ISL", "bank_name": "Central Bank of Iceland", "short_name": "CBI", "swift_code": "SEDBISTR", "branch_code": "0001", "branch_name": "CBI Head Office", "bank_address": "Kalkofnsvegur 1, Reykjavik, Iceland", "brand_color": "#003366", "currency": "ISK", "country": "Iceland", "country_code": "IS", "local_per_usd": 138.0, "regulatory_authority": "Central Bank of Iceland (CBI)", "compliance_authority": "Financial Supervisory Authority", "city": "Reykjavik"},
        {"key": "CBRT", "bank_name": "Central Bank of the Republic of Turkey", "short_name": "CBRT", "swift_code": "TCMBTRAX", "branch_code": "0001", "branch_name": "CBRT Head Office", "bank_address": "Anafartalar Mah. İstiklal Cad. No:10, Ankara, Turkey", "brand_color": "#CC0000", "currency": "TRY", "country": "Turkey", "country_code": "TR", "local_per_usd": 32.0, "regulatory_authority": "Central Bank of the Republic of Turkey (CBRT)", "compliance_authority": "Financial Crimes Investigation Board (MASAK)", "city": "Ankara"},
        {"key": "CBR", "bank_name": "Central Bank of Russia", "short_name": "CBR", "swift_code": "CBORRUMM", "branch_code": "0001", "branch_name": "CBR Head Office", "bank_address": "12 Neglinnaya Street, Moscow, Russia", "brand_color": "#003366", "currency": "RUB", "country": "Russia", "country_code": "RU", "local_per_usd": 92.0, "regulatory_authority": "Central Bank of Russia (CBR)", "compliance_authority": "Federal Financial Monitoring Service (Rosfinmonitoring)", "city": "Moscow"},
        {"key": "NBKZ", "bank_name": "National Bank of Kazakhstan", "short_name": "NBK", "swift_code": "NABORKKZ", "branch_code": "0001", "branch_name": "NBK Head Office", "bank_address": "21 Koktem-3, Almaty, Kazakhstan", "brand_color": "#003366", "currency": "KZT", "country": "Kazakhstan", "country_code": "KZ", "local_per_usd": 460.0, "regulatory_authority": "National Bank of Kazakhstan (NBK)", "compliance_authority": "Agency for Financial Monitoring", "city": "Almaty"},
        {"key": "NBGE", "bank_name": "National Bank of Georgia", "short_name": "NBG", "swift_code": "NBGEGEGE", "branch_code": "0001", "branch_name": "NBG Head Office", "bank_address": "2 Sanapiro Street, Tbilisi, Georgia", "brand_color": "#CC0000", "currency": "GEL", "country": "Georgia", "country_code": "GE", "local_per_usd": 2.7, "regulatory_authority": "National Bank of Georgia (NBG)", "compliance_authority": "Financial Monitoring Service", "city": "Tbilisi"},
        {"key": "CBA_AM", "bank_name": "Central Bank of Armenia", "short_name": "CBA", "swift_code": "CBORAMYB", "branch_code": "0001", "branch_name": "CBA Head Office", "bank_address": "6 Vazgen Sargsyan Street, Yerevan, Armenia", "brand_color": "#003366", "currency": "AMD", "country": "Armenia", "country_code": "AM", "local_per_usd": 390.0, "regulatory_authority": "Central Bank of Armenia (CBA)", "compliance_authority": "Financial Monitoring Center", "city": "Yerevan"},
        {"key": "CBAR", "bank_name": "Central Bank of Azerbaijan", "short_name": "CBAR", "swift_code": "NABZAZ2X", "branch_code": "0001", "branch_name": "CBAR Head Office", "bank_address": "32 R. Behbudov Street, Baku, Azerbaijan", "brand_color": "#003366", "currency": "AZN", "country": "Azerbaijan", "country_code": "AZ", "local_per_usd": 1.7, "regulatory_authority": "Central Bank of Azerbaijan (CBAR)", "compliance_authority": "Financial Monitoring Service", "city": "Baku"},
    ],
    "AMERICAS": [
        {"key": "FED", "bank_name": "Federal Reserve System", "short_name": "Fed", "swift_code": "FRNYUS33", "branch_code": "0001", "branch_name": "Federal Reserve Bank of New York", "bank_address": "33 Liberty Street, New York, NY 10045, USA", "brand_color": "#003366", "currency": "USD", "country": "United States", "country_code": "US", "local_per_usd": 1.0, "regulatory_authority": "Federal Reserve System (Fed)", "compliance_authority": "Financial Crimes Enforcement Network (FinCEN)", "city": "New York", "usd_override": 500_000_000_000.00},
        {"key": "BOC", "bank_name": "Bank of Canada", "short_name": "BOC", "swift_code": "BNDCCAMM", "branch_code": "0001", "branch_name": "BOC Head Office", "bank_address": "234 Wellington Street, Ottawa, ON K1A 0G9, Canada", "brand_color": "#CC0000", "currency": "CAD", "country": "Canada", "country_code": "CA", "local_per_usd": 1.36, "regulatory_authority": "Bank of Canada (BOC)", "compliance_authority": "Financial Transactions and Reports Analysis Centre (FINTRAC)", "city": "Ottawa", "usd_override": 150_000_000_000.00},
        {"key": "BANXICO", "bank_name": "Banco de México", "short_name": "Banxico", "swift_code": "BKMXMMMM", "branch_code": "0001", "branch_name": "Banxico Head Office", "bank_address": "Av. 5 de Mayo 2, Centro Histórico, Mexico City, Mexico", "brand_color": "#006633", "currency": "MXN", "country": "Mexico", "country_code": "MX", "local_per_usd": 17.0, "regulatory_authority": "Banco de México (Banxico)", "compliance_authority": "Unidad de Inteligencia Financiera (UIF)", "city": "Mexico City"},
        {"key": "BCB", "bank_name": "Banco Central do Brasil", "short_name": "BCB", "swift_code": "BCBRBRDF", "branch_code": "0001", "branch_name": "BCB Head Office", "bank_address": "SBS Quadra 3 Bloco B, Brasília, Brazil", "brand_color": "#006633", "currency": "BRL", "country": "Brazil", "country_code": "BR", "local_per_usd": 5.0, "regulatory_authority": "Banco Central do Brasil (BCB)", "compliance_authority": "COAF", "city": "Brasília"},
        {"key": "BCRA", "bank_name": "Banco Central de la República Argentina", "short_name": "BCRA", "swift_code": "BCRAARBX", "branch_code": "0001", "branch_name": "BCRA Head Office", "bank_address": "Reconquista 266, Buenos Aires, Argentina", "brand_color": "#003366", "currency": "ARS", "country": "Argentina", "country_code": "AR", "local_per_usd": 900.0, "regulatory_authority": "BCRA", "compliance_authority": "Unidad de Información Financiera (UIF)", "city": "Buenos Aires"},
        {"key": "BCRP", "bank_name": "Banco Central de Reserva del Perú", "short_name": "BCRP", "swift_code": "BCRPLIPA", "branch_code": "0001", "branch_name": "BCRP Head Office", "bank_address": "Jr. Antonio Miró Quesada 441, Lima, Peru", "brand_color": "#CC0000", "currency": "PEN", "country": "Peru", "country_code": "PE", "local_per_usd": 3.75, "regulatory_authority": "BCRP", "compliance_authority": "Superintendencia de Banca, Seguros y AFP (SBS)", "city": "Lima"},
        {"key": "BCC_CL", "bank_name": "Banco Central de Chile", "short_name": "BCC", "swift_code": "BCCXCLRM", "branch_code": "0001", "branch_name": "BCC Head Office", "bank_address": "Agustinas 1180, Santiago, Chile", "brand_color": "#003366", "currency": "CLP", "country": "Chile", "country_code": "CL", "local_per_usd": 950.0, "regulatory_authority": "Banco Central de Chile (BCC)", "compliance_authority": "Unidad de Análisis Financiero (UAF)", "city": "Santiago"},
        {"key": "BCU", "bank_name": "Banco Central del Uruguay", "short_name": "BCU", "swift_code": "BABORUYM", "branch_code": "0001", "branch_name": "BCU Head Office", "bank_address": "Diagonal José Pedro Varela 3482, Montevideo, Uruguay", "brand_color": "#003366", "currency": "UYU", "country": "Uruguay", "country_code": "UY", "local_per_usd": 40.0, "regulatory_authority": "BCU", "compliance_authority": "Unidad de Información y Análisis Financiero (UIAF)", "city": "Montevideo"},
        {"key": "BCP_PY", "bank_name": "Banco Central del Paraguay", "short_name": "BCP", "swift_code": "BCPAPYPA", "branch_code": "0001", "branch_name": "BCP Head Office", "bank_address": "Federación Rusa y Augusto Roa Bastos, Asunción, Paraguay", "brand_color": "#CC0000", "currency": "PYG", "country": "Paraguay", "country_code": "PY", "local_per_usd": 7500.0, "regulatory_authority": "BCP", "compliance_authority": "SEPRELAD", "city": "Asunción"},
        {"key": "BCB_BO", "bank_name": "Banco Central de Bolivia", "short_name": "BCB", "swift_code": "BCBLBOLP", "branch_code": "0001", "branch_name": "BCB Head Office", "bank_address": "Ayacucho esq. Mercado, La Paz, Bolivia", "brand_color": "#006633", "currency": "BOB", "country": "Bolivia", "country_code": "BO", "local_per_usd": 6.91, "regulatory_authority": "BCB", "compliance_authority": "Unidad de Investigaciones Financieras (UIF)", "city": "La Paz"},
        {"key": "BCV", "bank_name": "Banco Central de Venezuela", "short_name": "BCV", "swift_code": "BCVECACS", "branch_code": "0001", "branch_name": "BCV Head Office", "bank_address": "Av. Urdaneta, Caracas, Venezuela", "brand_color": "#003366", "currency": "VES", "country": "Venezuela", "country_code": "VE", "local_per_usd": 36.5, "regulatory_authority": "BCV", "compliance_authority": "UNIF", "city": "Caracas"},
        {"key": "BRC_CO", "bank_name": "Banco de la República de Colombia", "short_name": "BRC", "swift_code": "BRCOCOLB", "branch_code": "0001", "branch_name": "BRC Head Office", "bank_address": "Carrera 7 No. 14-78, Bogotá, Colombia", "brand_color": "#003366", "currency": "COP", "country": "Colombia", "country_code": "CO", "local_per_usd": 4000.0, "regulatory_authority": "Banco de la República", "compliance_authority": "Unidad de Información y Análisis Financiero (UIAF)", "city": "Bogotá"},
        {"key": "BCE", "bank_name": "Banco Central del Ecuador", "short_name": "BCE", "swift_code": "BCENECQU", "branch_code": "0001", "branch_name": "BCE Head Office", "bank_address": "Av. 10 de Agosto, Quito, Ecuador", "brand_color": "#003366", "currency": "USD", "country": "Ecuador", "country_code": "EC", "local_per_usd": 1.0, "regulatory_authority": "BCE", "compliance_authority": "Unidad de Análisis Financiero y Económico (UAFE)", "city": "Quito"},
        {"key": "BCCR", "bank_name": "Banco Central de Costa Rica", "short_name": "BCCR", "swift_code": "BCCRCRSJ", "branch_code": "0001", "branch_name": "BCCR Head Office", "bank_address": "Avenidas Central y Primera, San José, Costa Rica", "brand_color": "#003366", "currency": "CRC", "country": "Costa Rica", "country_code": "CR", "local_per_usd": 520.0, "regulatory_authority": "BCCR", "compliance_authority": "Instituto Costarricense sobre Drogas (ICD)", "city": "San José"},
        {"key": "BCH", "bank_name": "Banco Central de Honduras", "short_name": "BCH", "swift_code": "BCHOHNTE", "branch_code": "0001", "branch_name": "BCH Head Office", "bank_address": "1ra. Avenida, Tegucigalpa, Honduras", "brand_color": "#003366", "currency": "HNL", "country": "Honduras", "country_code": "HN", "local_per_usd": 25.0, "regulatory_authority": "BCH", "compliance_authority": "Comisión Interinstitucional contra el Lavado de Activos", "city": "Tegucigalpa"},
        {"key": "BCR_SV", "bank_name": "Banco Central de Reserva de El Salvador", "short_name": "BCR", "swift_code": "BCRSSVSS", "branch_code": "0001", "branch_name": "BCR Head Office", "bank_address": "Alameda Juan Pablo II, San Salvador, El Salvador", "brand_color": "#003366", "currency": "USD", "country": "El Salvador", "country_code": "SV", "local_per_usd": 1.0, "regulatory_authority": "BCR", "compliance_authority": "Unidad de Investigación Financiera (UIF)", "city": "San Salvador"},
        {"key": "BANGUAT", "bank_name": "Banco de Guatemala", "short_name": "Banguat", "swift_code": "BGUAGTGC", "branch_code": "0001", "branch_name": "Banguat Head Office", "bank_address": "7a Avenida 22-01, Zona 1, Guatemala City, Guatemala", "brand_color": "#003366", "currency": "GTQ", "country": "Guatemala", "country_code": "GT", "local_per_usd": 7.8, "regulatory_authority": "Banguat", "compliance_authority": "Intendencia de Verificación Especial (IVE)", "city": "Guatemala City"},
        {"key": "BCN_NI", "bank_name": "Banco Central de Nicaragua", "short_name": "BCN", "swift_code": "BCNINIMN", "branch_code": "0001", "branch_name": "BCN Head Office", "bank_address": "Km 7 Carretera Sur, Managua, Nicaragua", "brand_color": "#003366", "currency": "NIO", "country": "Nicaragua", "country_code": "NI", "local_per_usd": 36.6, "regulatory_authority": "BCN", "compliance_authority": "Unidad de Análisis Financiero (UAF)", "city": "Managua"},
        {"key": "BNP_PA", "bank_name": "Banco Nacional de Panamá", "short_name": "BNP", "swift_code": "BAPORPAP", "branch_code": "0001", "branch_name": "BNP Head Office", "bank_address": "Via España, Panama City, Panama", "brand_color": "#003366", "currency": "USD", "country": "Panama", "country_code": "PA", "local_per_usd": 1.0, "regulatory_authority": "Superintendencia de Bancos de Panamá", "compliance_authority": "Unidad de Análisis Financiero (UAF)", "city": "Panama City"},
        {"key": "CBOB", "bank_name": "Central Bank of The Bahamas", "short_name": "CBOB", "swift_code": "CBOBBS22", "branch_code": "0001", "branch_name": "CBOB Head Office", "bank_address": "Frederick Street, Nassau, Bahamas", "brand_color": "#003366", "currency": "BSD", "country": "Bahamas", "country_code": "BS", "local_per_usd": 1.0, "regulatory_authority": "Central Bank of The Bahamas (CBOB)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Nassau"},
        {"key": "CBBB", "bank_name": "Central Bank of Barbados", "short_name": "CBB", "swift_code": "CBORBABB", "branch_code": "0001", "branch_name": "CBB Head Office", "bank_address": "Tom Adams Financial Centre, Bridgetown, Barbados", "brand_color": "#003366", "currency": "BBD", "country": "Barbados", "country_code": "BB", "local_per_usd": 2.0, "regulatory_authority": "Central Bank of Barbados (CBB)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Bridgetown"},
        {"key": "CBTT", "bank_name": "Central Bank of Trinidad and Tobago", "short_name": "CBTT", "swift_code": "CBOTTTPS", "branch_code": "0001", "branch_name": "CBTT Head Office", "bank_address": "Eric Williams Plaza, Port of Spain, Trinidad and Tobago", "brand_color": "#003366", "currency": "TTD", "country": "Trinidad and Tobago", "country_code": "TT", "local_per_usd": 6.8, "regulatory_authority": "Central Bank of Trinidad and Tobago (CBTT)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Port of Spain"},
        {"key": "BOJ_JM", "bank_name": "Bank of Jamaica", "short_name": "BOJ", "swift_code": "BKJAJMKN", "branch_code": "0001", "branch_name": "BOJ Head Office", "bank_address": "Nethersole Place, Kingston, Jamaica", "brand_color": "#006633", "currency": "JMD", "country": "Jamaica", "country_code": "JM", "local_per_usd": 155.0, "regulatory_authority": "Bank of Jamaica (BOJ)", "compliance_authority": "Financial Investigations Division (FID)", "city": "Kingston"},
        {"key": "ECCB", "bank_name": "Eastern Caribbean Central Bank", "short_name": "ECCB", "swift_code": "ECABORBA", "branch_code": "0001", "branch_name": "ECCB Head Office", "bank_address": "Bird Rock, Basseterre, St. Kitts and Nevis", "brand_color": "#003366", "currency": "XCD", "country": "Eastern Caribbean", "country_code": "KN", "local_per_usd": 2.7, "regulatory_authority": "Eastern Caribbean Central Bank (ECCB)", "compliance_authority": "Eastern Caribbean Financial Services Commission", "city": "Basseterre"},
        {"key": "BCC_CU", "bank_name": "Banco Central de Cuba", "short_name": "BCC", "swift_code": "BCBORCUH", "branch_code": "0001", "branch_name": "BCC Head Office", "bank_address": "Cuba No. 402, Havana, Cuba", "brand_color": "#003366", "currency": "CUP", "country": "Cuba", "country_code": "CU", "local_per_usd": 24.0, "regulatory_authority": "Banco Central de Cuba (BCC)", "compliance_authority": "Dirección General de Investigación de Operaciones Financieras", "city": "Havana"},
        {"key": "BCRD", "bank_name": "Banco Central de la República Dominicana", "short_name": "BCRD", "swift_code": "BCRDDOMS", "branch_code": "0001", "branch_name": "BCRD Head Office", "bank_address": "Pedro Henríquez Ureña esq. Leopoldo Navarro, Santo Domingo, Dominican Republic", "brand_color": "#003366", "currency": "DOP", "country": "Dominican Republic", "country_code": "DO", "local_per_usd": 58.0, "regulatory_authority": "BCRD", "compliance_authority": "Unidad de Análisis Financiero (UAF)", "city": "Santo Domingo"},
        {"key": "BRH", "bank_name": "Banque de la République d'Haïti", "short_name": "BRH", "swift_code": "BRHAHTHP", "branch_code": "0001", "branch_name": "BRH Head Office", "bank_address": "Rue des Miracles, Port-au-Prince, Haiti", "brand_color": "#003366", "currency": "HTG", "country": "Haiti", "country_code": "HT", "local_per_usd": 132.0, "regulatory_authority": "BRH", "compliance_authority": "Unité Centrale de Renseignements Financiers (UCREF)", "city": "Port-au-Prince"},
        {"key": "BCEAO_GY", "bank_name": "Bank of Guyana", "short_name": "BOG", "swift_code": "BABORGYG", "branch_code": "0001", "branch_name": "BOG Head Office", "bank_address": "1 Church Street, Georgetown, Guyana", "brand_color": "#006633", "currency": "GYD", "country": "Guyana", "country_code": "GY", "local_per_usd": 210.0, "regulatory_authority": "Bank of Guyana (BOG)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Georgetown"},
        {"key": "CBVS", "bank_name": "Centrale Bank van Suriname", "short_name": "CBvS", "swift_code": "CBVSSRPM", "branch_code": "0001", "branch_name": "CBvS Head Office", "bank_address": "Waterkant 20, Paramaribo, Suriname", "brand_color": "#006633", "currency": "SRD", "country": "Suriname", "country_code": "SR", "local_per_usd": 36.0, "regulatory_authority": "Centrale Bank van Suriname (CBvS)", "compliance_authority": "Financial Intelligence Unit Suriname (FIU)", "city": "Paramaribo"},
    ],
    "MIDDLE_EAST": [
        {"key": "CBUAE", "bank_name": "Central Bank of the UAE", "short_name": "CBUAE", "swift_code": "CBAUAEAA", "branch_code": "0001", "branch_name": "CBUAE Head Office", "bank_address": "Hamdan Street, Abu Dhabi, UAE", "brand_color": "#003366", "currency": "AED", "country": "United Arab Emirates", "country_code": "AE", "local_per_usd": 3.67, "regulatory_authority": "Central Bank of the UAE (CBUAE)", "compliance_authority": "Financial Intelligence Unit (goAML)", "city": "Abu Dhabi", "usd_override": 100_000_000_000.00},
        {"key": "SAMA", "bank_name": "Saudi Central Bank", "short_name": "SAMA", "swift_code": "SABORSAJ", "branch_code": "0001", "branch_name": "SAMA Head Office", "bank_address": "King Saud Road, Riyadh, Saudi Arabia", "brand_color": "#006633", "currency": "SAR", "country": "Saudi Arabia", "country_code": "SA", "local_per_usd": 3.75, "regulatory_authority": "Saudi Central Bank (SAMA)", "compliance_authority": "Saudi Financial Intelligence Unit (SAFIU)", "city": "Riyadh"},
        {"key": "CBQ", "bank_name": "Qatar Central Bank", "short_name": "QCB", "swift_code": "QCBQQA22", "branch_code": "0001", "branch_name": "QCB Head Office", "bank_address": "PO Box 1234, Doha, Qatar", "brand_color": "#800020", "currency": "QAR", "country": "Qatar", "country_code": "QA", "local_per_usd": 3.64, "regulatory_authority": "Qatar Central Bank (QCB)", "compliance_authority": "Qatar Financial Information Unit (QFIU)", "city": "Doha"},
        {"key": "CBK_KW", "bank_name": "Central Bank of Kuwait", "short_name": "CBK", "swift_code": "CBKUKWKW", "branch_code": "0001", "branch_name": "CBK Head Office", "bank_address": "Abdullah Al-Salem Street, Kuwait City, Kuwait", "brand_color": "#003366", "currency": "KWD", "country": "Kuwait", "country_code": "KW", "local_per_usd": 0.31, "regulatory_authority": "Central Bank of Kuwait (CBK)", "compliance_authority": "Kuwait Financial Intelligence Unit (KWFIU)", "city": "Kuwait City"},
        {"key": "CBB_BH", "bank_name": "Central Bank of Bahrain", "short_name": "CBB", "swift_code": "CBBBRBHM", "branch_code": "0001", "branch_name": "CBB Head Office", "bank_address": "King Faisal Highway, Manama, Bahrain", "brand_color": "#CC0000", "currency": "BHD", "country": "Bahrain", "country_code": "BH", "local_per_usd": 0.376, "regulatory_authority": "Central Bank of Bahrain (CBB)", "compliance_authority": "Anti-Money Laundering Unit", "city": "Manama"},
        {"key": "CBO_OM", "bank_name": "Central Bank of Oman", "short_name": "CBO", "swift_code": "CBOROMRX", "branch_code": "0001", "branch_name": "CBO Head Office", "bank_address": "Ruwi, Muscat, Oman", "brand_color": "#003366", "currency": "OMR", "country": "Oman", "country_code": "OM", "local_per_usd": 0.385, "regulatory_authority": "Central Bank of Oman (CBO)", "compliance_authority": "National Centre for Financial Information", "city": "Muscat"},
        {"key": "BOI_IL", "bank_name": "Bank of Israel", "short_name": "BOI", "swift_code": "IABORILT", "branch_code": "0001", "branch_name": "BOI Head Office", "bank_address": "Kiryat Ben-Gurion, Jerusalem, Israel", "brand_color": "#003366", "currency": "ILS", "country": "Israel", "country_code": "IL", "local_per_usd": 3.65, "regulatory_authority": "Bank of Israel (BOI)", "compliance_authority": "Israel Money Laundering Prohibition Authority", "city": "Jerusalem"},
        {"key": "CBJ", "bank_name": "Central Bank of Jordan", "short_name": "CBJ", "swift_code": "CBFAJOA1", "branch_code": "0001", "branch_name": "CBJ Head Office", "bank_address": "King Hussein Street, Amman, Jordan", "brand_color": "#003366", "currency": "JOD", "country": "Jordan", "country_code": "JO", "local_per_usd": 0.71, "regulatory_authority": "Central Bank of Jordan (CBJ)", "compliance_authority": "Anti-Money Laundering Unit (AMLU)", "city": "Amman"},
        {"key": "CBI_IQ", "bank_name": "Central Bank of Iraq", "short_name": "CBI", "swift_code": "CBIQIQBA", "branch_code": "0001", "branch_name": "CBI Head Office", "bank_address": "Rashid Street, Baghdad, Iraq", "brand_color": "#006633", "currency": "IQD", "country": "Iraq", "country_code": "IQ", "local_per_usd": 1310.0, "regulatory_authority": "Central Bank of Iraq (CBI)", "compliance_authority": "Anti-Money Laundering Office", "city": "Baghdad"},
        {"key": "BDL", "bank_name": "Banque du Liban", "short_name": "BDL", "swift_code": "BDLELEBX", "branch_code": "0001", "branch_name": "BDL Head Office", "bank_address": "Masraf Lubnan Street, Beirut, Lebanon", "brand_color": "#CC0000", "currency": "LBP", "country": "Lebanon", "country_code": "LB", "local_per_usd": 89500.0, "regulatory_authority": "Banque du Liban (BDL)", "compliance_authority": "Special Investigation Commission (SIC)", "city": "Beirut"},
        {"key": "CBS_SY", "bank_name": "Central Bank of Syria", "short_name": "CBS", "swift_code": "ABORAYDA", "branch_code": "0001", "branch_name": "CBS Head Office", "bank_address": "Sabah Bahrat Square, Damascus, Syria", "brand_color": "#003366", "currency": "SYP", "country": "Syria", "country_code": "SY", "local_per_usd": 13000.0, "regulatory_authority": "Central Bank of Syria", "compliance_authority": "Anti-Money Laundering Commission", "city": "Damascus"},
        {"key": "CBI_IR", "bank_name": "Central Bank of the Islamic Republic of Iran", "short_name": "CBI", "swift_code": "BMJIIRTH", "branch_code": "0001", "branch_name": "CBI Head Office", "bank_address": "Ferdowsi Avenue, Tehran, Iran", "brand_color": "#006633", "currency": "IRR", "country": "Iran", "country_code": "IR", "local_per_usd": 42000.0, "regulatory_authority": "Central Bank of Iran (CBI)", "compliance_authority": "High Council of Anti-Money Laundering", "city": "Tehran"},
        {"key": "CBY", "bank_name": "Central Bank of Yemen", "short_name": "CBY", "swift_code": "CBAYEASA", "branch_code": "0001", "branch_name": "CBY Head Office", "bank_address": "Zubairy Street, Aden, Yemen", "brand_color": "#003366", "currency": "YER", "country": "Yemen", "country_code": "YE", "local_per_usd": 250.0, "regulatory_authority": "Central Bank of Yemen (CBY)", "compliance_authority": "Financial Intelligence Unit (FIU)", "city": "Aden"},
        {"key": "DAB", "bank_name": "Da Afghanistan Bank", "short_name": "DAB", "swift_code": "ABORAFKA", "branch_code": "0001", "branch_name": "DAB Head Office", "bank_address": "Ibne Sina Watt, Kabul, Afghanistan", "brand_color": "#003366", "currency": "AFN", "country": "Afghanistan", "country_code": "AF", "local_per_usd": 70.0, "regulatory_authority": "Da Afghanistan Bank (DAB)", "compliance_authority": "FinTRACA", "city": "Kabul"},
    ],
    # -----------------------------------------------------------------------
    # INTERNATIONAL INSTITUTIONS — Multilateral / Supranational Bodies
    # Grant basis: usd_override applied per institution (50B–500B USD range)
    # -----------------------------------------------------------------------
    "INTERNATIONAL_INSTITUTIONS": [
        {"key": "IMF",      "bank_name": "International Monetary Fund",                                          "short_name": "IMF",        "swift_code": "IMFDUS33", "branch_code": "0001", "branch_name": "IMF HQ",               "bank_address": "700 19th Street NW, Washington DC 20431, USA",              "brand_color": "#003366", "currency": "SDR", "country": "International (IMF)",         "country_code": "INT", "local_per_usd": 0.75,  "regulatory_authority": "IMF Board of Governors",                                    "compliance_authority": "IMF Compliance Program Office",                         "city": "Washington DC",  "usd_override": 500_000_000_000.00},
        {"key": "IBRD",     "bank_name": "World Bank / International Bank for Reconstruction & Development",     "short_name": "World Bank", "swift_code": "IBRDUS33", "branch_code": "0001", "branch_name": "World Bank HQ",        "bank_address": "1818 H Street NW, Washington DC 20433, USA",                "brand_color": "#009FDA", "currency": "USD", "country": "International (World Bank)",   "country_code": "INT", "local_per_usd": 1.0,   "regulatory_authority": "World Bank Board of Governors",                            "compliance_authority": "Integrity Vice Presidency (INT)",                        "city": "Washington DC",  "usd_override": 500_000_000_000.00},
        {"key": "IFC",      "bank_name": "International Finance Corporation",                                    "short_name": "IFC",        "swift_code": "IFCOUS33", "branch_code": "0001", "branch_name": "IFC HQ",               "bank_address": "2121 Pennsylvania Avenue NW, Washington DC 20433, USA",     "brand_color": "#F26522", "currency": "USD", "country": "International (IFC)",         "country_code": "INT", "local_per_usd": 1.0,   "regulatory_authority": "IFC Board of Directors",                                   "compliance_authority": "IFC Compliance Advisor Ombudsman (CAO)",                 "city": "Washington DC",  "usd_override": 200_000_000_000.00},
        {"key": "IDA",      "bank_name": "International Development Association (World Bank Group)",             "short_name": "IDA",        "swift_code": "IDAAUS33", "branch_code": "0001", "branch_name": "IDA HQ",               "bank_address": "1818 H Street NW, Washington DC 20433, USA",                "brand_color": "#009FDA", "currency": "USD", "country": "International (IDA)",         "country_code": "INT", "local_per_usd": 1.0,   "regulatory_authority": "IDA Board of Governors",                                   "compliance_authority": "World Bank Integrity Vice Presidency",                    "city": "Washington DC",  "usd_override": 200_000_000_000.00},
        {"key": "BIS",      "bank_name": "Bank for International Settlements",                                   "short_name": "BIS",        "swift_code": "BISNCHBB", "branch_code": "0001", "branch_name": "BIS Basel HQ",         "bank_address": "Centralbahnplatz 2, CH-4002 Basel, Switzerland",            "brand_color": "#003366", "currency": "CHF", "country": "International (BIS)",         "country_code": "INT", "local_per_usd": 0.88,  "regulatory_authority": "BIS Board of Directors",                                   "compliance_authority": "BIS Compliance & Operational Risk",                      "city": "Basel",          "usd_override": 500_000_000_000.00},
        {"key": "SWIFT_ORG","bank_name": "SWIFT — Society for Worldwide Interbank Financial Telecommunication", "short_name": "SWIFT",      "swift_code": "SWFTBEBB", "branch_code": "0001", "branch_name": "SWIFT HQ",             "bank_address": "Avenue Adèle 1, B-1310 La Hulpe, Belgium",                 "brand_color": "#1A4B8C", "currency": "EUR", "country": "Belgium (SWIFT)",             "country_code": "BE", "local_per_usd": 0.92,  "regulatory_authority": "National Bank of Belgium / G10 Oversight",               "compliance_authority": "SWIFT Compliance Services",                              "city": "La Hulpe",       "usd_override": 50_000_000_000.00},
    ],
    # -----------------------------------------------------------------------
    # DEVELOPMENT BANKS — Regional & Multilateral Development Finance
    # -----------------------------------------------------------------------
    "DEVELOPMENT_BANKS": [
        {"key": "AFDB",     "bank_name": "African Development Bank",                                             "short_name": "AfDB",       "swift_code": "AFDBCIAB", "branch_code": "0001", "branch_name": "AfDB HQ",              "bank_address": "Avenue Joseph Anoma, Plateau, Abidjan, Côte d'Ivoire",      "brand_color": "#006B3F", "currency": "USD", "country": "Côte d'Ivoire (AfDB)",        "country_code": "CI", "local_per_usd": 1.0,   "regulatory_authority": "AfDB Board of Governors",                                  "compliance_authority": "AfDB Office of Integrity and Anti-Corruption (PIAC)",     "city": "Abidjan",        "usd_override": 100_000_000_000.00},
        {"key": "AFREX",    "bank_name": "African Export-Import Bank (Afreximbank)",                             "short_name": "Afreximbank","swift_code": "AFRXEGCA", "branch_code": "0001", "branch_name": "Afreximbank HQ",       "bank_address": "72 Amman Square, Al Ameen District, Cairo, Egypt",          "brand_color": "#005B8E", "currency": "USD", "country": "Egypt (Afreximbank)",         "country_code": "EG", "local_per_usd": 1.0,   "regulatory_authority": "Afreximbank Board of Directors",                           "compliance_authority": "Afreximbank Compliance Office",                          "city": "Cairo",          "usd_override": 50_000_000_000.00},
        {"key": "ADB",      "bank_name": "Asian Development Bank",                                               "short_name": "ADB",        "swift_code": "ADBPPHM1", "branch_code": "0001", "branch_name": "ADB HQ",               "bank_address": "6 ADB Avenue, Mandaluyong City, 1550 Metro Manila, Philippines","brand_color": "#E60026","currency": "USD", "country": "Philippines (ADB)",          "country_code": "PH", "local_per_usd": 1.0,   "regulatory_authority": "ADB Board of Governors",                                   "compliance_authority": "ADB Office of Anticorruption and Integrity (OAI)",        "city": "Manila",         "usd_override": 100_000_000_000.00},
        {"key": "AIIB",     "bank_name": "Asian Infrastructure Investment Bank",                                  "short_name": "AIIB",       "swift_code": "AIIBCNBJ", "branch_code": "0001", "branch_name": "AIIB HQ",              "bank_address": "No. 9 Finance Street, Xicheng District, Beijing 100032, China","brand_color": "#004B87","currency": "USD","country": "China (AIIB)",               "country_code": "CN", "local_per_usd": 1.0,   "regulatory_authority": "AIIB Board of Governors",                                  "compliance_authority": "AIIB Project Compliance Mechanism",                       "city": "Beijing",        "usd_override": 100_000_000_000.00},
        {"key": "IADB",     "bank_name": "Inter-American Development Bank",                                      "short_name": "IDB",        "swift_code": "IADBUSA3", "branch_code": "0001", "branch_name": "IDB HQ",               "bank_address": "1300 New York Avenue NW, Washington DC 20577, USA",         "brand_color": "#003767", "currency": "USD", "country": "United States (IDB)",         "country_code": "US", "local_per_usd": 1.0,   "regulatory_authority": "IDB Board of Governors",                                   "compliance_authority": "IDB Office of Institutional Integrity (OII)",             "city": "Washington DC",  "usd_override": 100_000_000_000.00},
        {"key": "EBRD",     "bank_name": "European Bank for Reconstruction and Development",                     "short_name": "EBRD",       "swift_code": "EBRDGB2L", "branch_code": "0001", "branch_name": "EBRD HQ",              "bank_address": "5 Bank Street, Canary Wharf, London E14 4BG, UK",           "brand_color": "#FFCC00", "currency": "EUR", "country": "United Kingdom (EBRD)",       "country_code": "GB", "local_per_usd": 0.92,  "regulatory_authority": "EBRD Board of Governors",                                  "compliance_authority": "EBRD Project Complaint Mechanism (PCM)",                  "city": "London",         "usd_override": 100_000_000_000.00},
        {"key": "EIB",      "bank_name": "European Investment Bank",                                             "short_name": "EIB",        "swift_code": "EIBLLU2X", "branch_code": "0001", "branch_name": "EIB HQ",               "bank_address": "98-100 Boulevard Konrad Adenauer, L-2950 Luxembourg",       "brand_color": "#FFD600", "currency": "EUR", "country": "Luxembourg (EIB)",            "country_code": "LU", "local_per_usd": 0.92,  "regulatory_authority": "EIB Board of Governors",                                   "compliance_authority": "EIB Complaints Mechanism",                               "city": "Luxembourg",     "usd_override": 200_000_000_000.00},
        {"key": "ISDB",     "bank_name": "Islamic Development Bank",                                             "short_name": "IsDB",       "swift_code": "ISDBJESA", "branch_code": "0001", "branch_name": "IsDB HQ",              "bank_address": "8111 King Khalid St., Al Nuzlah Al Yamania, Jeddah 22332, Saudi Arabia","brand_color": "#006633","currency": "USD","country": "Saudi Arabia (IsDB)",      "country_code": "SA", "local_per_usd": 1.0,   "regulatory_authority": "IsDB Board of Governors",                                  "compliance_authority": "IsDB Accountability Mechanism",                           "city": "Jeddah",         "usd_override": 100_000_000_000.00},
        {"key": "NDB",      "bank_name": "New Development Bank (BRICS Bank)",                                    "short_name": "NDB",        "swift_code": "NDBKCNSH", "branch_code": "0001", "branch_name": "NDB HQ",               "bank_address": "333 Lujiazui Ring Road, Pudong, Shanghai 200120, China",    "brand_color": "#003366", "currency": "USD", "country": "China (NDB)",                 "country_code": "CN", "local_per_usd": 1.0,   "regulatory_authority": "NDB Board of Governors",                                   "compliance_authority": "NDB Independent Accountability Mechanism (IAM)",          "city": "Shanghai",       "usd_override": 100_000_000_000.00},
        {"key": "CAF",      "bank_name": "CAF — Development Bank of Latin America and the Caribbean",           "short_name": "CAF",        "swift_code": "CAFBVECA", "branch_code": "0001", "branch_name": "CAF HQ",               "bank_address": "Av. Luis Roche con 3ra Transversal, Altamira, Caracas, Venezuela","brand_color": "#003DA5","currency": "USD","country": "Venezuela (CAF)",           "country_code": "VE", "local_per_usd": 1.0,   "regulatory_authority": "CAF Board of Directors",                                   "compliance_authority": "CAF Office of Compliance",                               "city": "Caracas",        "usd_override": 50_000_000_000.00},
        {"key": "BLADEX",   "bank_name": "BLADEX — Foreign Trade Bank of Latin America",                        "short_name": "BLADEX",     "swift_code": "BLAXPAPA", "branch_code": "0001", "branch_name": "BLADEX HQ",            "bank_address": "Calle 50, Torre BLADEX, Panama City, Panama",               "brand_color": "#003366", "currency": "USD", "country": "Panama (BLADEX)",             "country_code": "PA", "local_per_usd": 1.0,   "regulatory_authority": "Superintendencia de Bancos de Panamá",                     "compliance_authority": "BLADEX Compliance Division",                             "city": "Panama City",    "usd_override": 10_000_000_000.00},
        {"key": "NIB",      "bank_name": "Nordic Investment Bank",                                               "short_name": "NIB",        "swift_code": "NIBFFIHE", "branch_code": "0001", "branch_name": "NIB HQ",               "bank_address": "Fabianinkatu 34, 00171 Helsinki, Finland",                  "brand_color": "#003DA5", "currency": "EUR", "country": "Finland (NIB)",               "country_code": "FI", "local_per_usd": 0.92,  "regulatory_authority": "NIB Board of Governors",                                   "compliance_authority": "NIB Project Bonds Compliance",                           "city": "Helsinki",       "usd_override": 50_000_000_000.00},
        {"key": "OFID",     "bank_name": "OPEC Fund for International Development",                              "short_name": "OFID",       "swift_code": "OPECAUVX", "branch_code": "0001", "branch_name": "OFID HQ",              "bank_address": "Parkring 8, A-1010 Vienna, Austria",                        "brand_color": "#006633", "currency": "USD", "country": "Austria (OFID)",              "country_code": "AT", "local_per_usd": 1.0,   "regulatory_authority": "OFID Board of Governors",                                  "compliance_authority": "OFID Compliance Officer",                                "city": "Vienna",         "usd_override": 50_000_000_000.00},
        {"key": "EDB",      "bank_name": "Eurasian Development Bank",                                            "short_name": "EDB",        "swift_code": "EDBKKZAL", "branch_code": "0001", "branch_name": "EDB HQ",               "bank_address": "220 Dostyk Avenue, Almaty 050051, Kazakhstan",               "brand_color": "#003366", "currency": "USD", "country": "Kazakhstan (EDB)",            "country_code": "KZ", "local_per_usd": 1.0,   "regulatory_authority": "EDB Council",                                              "compliance_authority": "EDB Risk & Compliance Division",                         "city": "Almaty",         "usd_override": 20_000_000_000.00},
    ],
    # -----------------------------------------------------------------------
    # LOCAL INSTITUTIONS — South African Commercial & Development Finance
    # -----------------------------------------------------------------------
    "LOCAL_INSTITUTIONS": [
        {"key": "SBSA",     "bank_name": "Standard Bank of South Africa",                                       "short_name": "Standard Bank","swift_code": "SBZAZAJJ", "branch_code": "0001", "branch_name": "Standard Bank HQ",     "bank_address": "9 Simmonds Street, Johannesburg, 2001, South Africa",      "brand_color": "#0033A0", "currency": "ZAR", "country": "South Africa",                "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "South African Reserve Bank (SARB) / FSCA",              "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Johannesburg"},
        {"key": "FNB",      "bank_name": "First National Bank (FirstRand Group)",                                "short_name": "FNB",        "swift_code": "FIRNZAJJ", "branch_code": "0001", "branch_name": "FNB Head Office",       "bank_address": "4 First Place, Bank City, Johannesburg, 2001, South Africa","brand_color": "#008000", "currency": "ZAR", "country": "South Africa",                "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "South African Reserve Bank (SARB) / FSCA",              "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Johannesburg"},
        {"key": "NEDBANK",  "bank_name": "Nedbank Group Limited",                                                "short_name": "Nedbank",    "swift_code": "NEDZAJJJ", "branch_code": "0001", "branch_name": "Nedbank HQ",            "bank_address": "135 Rivonia Road, Sandton, Johannesburg, 2196, South Africa","brand_color": "#007A33","currency": "ZAR", "country": "South Africa",                "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "South African Reserve Bank (SARB) / FSCA",              "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Sandton"},
        {"key": "ABSA",     "bank_name": "Absa Bank Limited",                                                    "short_name": "ABSA",       "swift_code": "ABSAZAJJ", "branch_code": "0001", "branch_name": "Absa Towers HQ",        "bank_address": "15 Troye Street, Johannesburg, 2001, South Africa",         "brand_color": "#CC0000", "currency": "ZAR", "country": "South Africa",                "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "South African Reserve Bank (SARB) / FSCA",              "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Johannesburg"},
        {"key": "INVESTEC", "bank_name": "Investec Bank Limited",                                                "short_name": "Investec",   "swift_code": "IVESZAJJ", "branch_code": "0001", "branch_name": "Investec SA HQ",        "bank_address": "100 Grayston Drive, Sandton, Johannesburg, 2196, South Africa","brand_color": "#4D1979","currency": "ZAR","country": "South Africa",               "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "South African Reserve Bank (SARB) / FSCA",              "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Sandton"},
        {"key": "CAPITEC",  "bank_name": "Capitec Bank Holdings Limited",                                        "short_name": "Capitec",    "swift_code": "CAPTZA22", "branch_code": "0001", "branch_name": "Capitec HQ",            "bank_address": "1 Quantum Street, Techno Park, Stellenbosch, 7600, South Africa","brand_color": "#0072CE","currency": "ZAR","country": "South Africa",            "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "South African Reserve Bank (SARB) / FSCA",              "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Stellenbosch"},
        {"key": "BIDVEST",  "bank_name": "Bidvest Bank Limited",                                                 "short_name": "Bidvest Bank","swift_code": "BVBTZAJJ", "branch_code": "0001", "branch_name": "Bidvest Bank HQ",       "bank_address": "Bidvest House, 18 Crescent Drive, Melrose Arch, Johannesburg, 2196, South Africa","brand_color": "#003366","currency": "ZAR","country": "South Africa","country_code": "ZA","local_per_usd": 18.18,"regulatory_authority": "South African Reserve Bank (SARB) / FSCA","compliance_authority": "Financial Intelligence Centre (FIC)","city": "Johannesburg"},
        {"key": "DBSA",     "bank_name": "Development Bank of Southern Africa",                                  "short_name": "DBSA",       "swift_code": "DBSAZAJJ", "branch_code": "0001", "branch_name": "DBSA HQ",               "bank_address": "1258 Lever Road, Headway Hill, Midrand, 1685, South Africa","brand_color": "#005A87", "currency": "ZAR", "country": "South Africa",                "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "DBSA Board / National Treasury",                          "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Midrand"},
        {"key": "IDC",      "bank_name": "Industrial Development Corporation of South Africa",                   "short_name": "IDC",        "swift_code": "IDCOZAJJ", "branch_code": "0001", "branch_name": "IDC HQ",                "bank_address": "19 Fredman Drive, Sandton, 2196, South Africa",             "brand_color": "#E87722", "currency": "ZAR", "country": "South Africa",                "country_code": "ZA", "local_per_usd": 18.18, "regulatory_authority": "IDC Board / Department of Trade & Industry",             "compliance_authority": "Financial Intelligence Centre (FIC)",                    "city": "Sandton"},
        {"key": "LANDBANK", "bank_name": "Land and Agricultural Development Bank of South Africa",               "short_name": "Land Bank",  "swift_code": "LBSAZAJJ", "branch_code": "0001", "branch_name": "Land Bank HQ",          "bank_address": "Block F, Eco Glades 2, 420 Witch-Hazel Ave, Centurion, 0157, South Africa","brand_color": "#006633","currency": "ZAR","country": "South Africa","country_code": "ZA","local_per_usd": 18.18,"regulatory_authority": "Land Bank Board / National Treasury","compliance_authority": "Financial Intelligence Centre (FIC)","city": "Centurion"},
    ],
}

USD_EQUIVALENT = 50_000_000_000.00  # 50B USD per central bank (sovereign grant)


def build_bank_config(bank_info):
    """Convert a bank info dict into a full bank_config compatible with the PDF generator."""
    usd_amount = bank_info.get("usd_override", USD_EQUIVALENT)
    local_amount = usd_amount * bank_info["local_per_usd"]
    vault_id = f"{bank_info['key']}-SOVEREIGN-PERPETUAL-{TIMESTAMP.strftime('%Y%m%d')}"
    account_number = f"{bank_info['branch_code']}{abs(int(hashlib.md5(bank_info['key'].encode()).hexdigest(), 16)) % 10000000000:010d}"

    config = {
        "bank_name": bank_info["bank_name"],
        "short_name": bank_info["short_name"],
        "swift_code": bank_info["swift_code"],
        "branch_code": bank_info["branch_code"],
        "branch_name": bank_info["branch_name"],
        "bank_address": bank_info["bank_address"],
        "brand_color": bank_info["brand_color"],
        "brand_color_secondary": bank_info.get("brand_color_secondary", bank_info["brand_color"]),
        "currency": bank_info["currency"],
        "country": bank_info["country"],
        "country_code": bank_info["country_code"],
        "vault_id": vault_id,
        "account_number": account_number,
        "surety_amount_local": local_amount,
        "surety_currency": bank_info["currency"],
        "surety_amount_usd_equiv": usd_amount,
        "grant_amount_usd": usd_amount,
        "grant_amount_local": local_amount,
        "surety_amount_zar": usd_amount * 18.18,  # ZAR equivalent at ~18.18 ZAR/USD
        "vault_capacity": local_amount,
        "vault_location": f"{bank_info['short_name']} Sovereign Vault Cluster, {bank_info['city']}, {bank_info['country']}",
        "vault_access_portal": f"https://vault.korenet.cloud/{bank_info['key'].lower()}",
        "regulatory_authority": bank_info["regulatory_authority"],
        "compliance_authority": bank_info["compliance_authority"],
        "relationship_manager": {
            "name": f"RM - {bank_info['short_name']}",
            "title": "Senior Relationship Manager",
            "department": "Corporate Banking",
            "email": f"rm@{bank_info['key'].lower()}.korenet.cloud",
            "phone": f"{bank_info['short_name']} Operations Desk",
        },
        "bank_officer": {
            "name": f"Treasury Ops - {bank_info['short_name']}",
            "title": "Treasury Operations Manager",
            "department": "Treasury Services",
            "email": f"treasury@{bank_info['key'].lower()}.korenet.cloud",
            "phone": f"{bank_info['short_name']} Treasury Desk",
        },
        "compliance_officer": {
            "name": f"Compliance - {bank_info['short_name']}",
            "title": "Senior Compliance Officer",
            "department": "Compliance & AML",
            "email": f"compliance@{bank_info['key'].lower()}.korenet.cloud",
            "phone": f"{bank_info['short_name']} Compliance Desk",
        },
        "escrows": [
            {
                "escrow_id": f"ESC-{bank_info['key']}-001-{TIMESTAMP.strftime('%Y%m%d')}",
                "type": "Sovereign Surety Escrow",
                "amount": local_amount,
                "currency": bank_info["currency"],
                "status": "ACTIVE",
                "beneficiary": "Kore Collective Pty Ltd",
            },
        ],
        "paired_accounts": [
            {
                "account_number": account_number,
                "type": "Commercial Treasury",
                "swift": bank_info["swift_code"],
                "status": "ACTIVE",
            },
            {
                "account_number": "1053597150",
                "type": "Operational (Capitec)",
                "swift": "CABLZAJJ",
                "status": "ACTIVE",
            },
        ],
        "paired_wallets": [
            {"wallet_id": f"{bank_info['key']}-BTC-COLD-001", "type": "BTC Cold Storage", "status": "ACTIVE"},
            {"wallet_id": f"{bank_info['key']}-ETH-HOT-001", "type": "ETH Hot Wallet", "status": "ACTIVE"},
            {"wallet_id": f"{bank_info['key']}-USDT-TRC20-001", "type": "USDT TRC-20", "status": "ACTIVE"},
        ],
        "paired_cards": [
            {"card_ref": f"KC-{bank_info['key']}-PLAT-001", "type": "Platinum Corporate", "status": "ACTIVE"},
        ],
        "pacs008_debtor_agent_bic": bank_info["swift_code"],
        "pacs008_creditor_name": "Kore Collective Pty Ltd",
        "pacs008_creditor_account": account_number,
        "pacs008_amount": local_amount,
    }
    return config


WORKERS = 50
_print_lock = threading.Lock()


def _safe_print(*args, **kwargs):
    with _print_lock:
        print(*args, **kwargs)


def _generate_one(task):
    """
    Worker function: generate one bank's PDF.
    task = (pdf_gen, bank_info, region_dir, base_output_dir, idx, total)
    Returns (bank_key, pdf_path_or_None, error_or_None)
    """
    pdf_gen, bank_info, region_dir, base_output_dir, idx, total = task
    bank_key = bank_info["key"]
    bank_config = build_bank_config(bank_info)
    country_slug = bank_config["country"].replace(" ", "_").replace("'", "").replace(",", "").replace("/", "_")
    bank_dir = os.path.join(region_dir, f"{country_slug}_{bank_key}")
    os.makedirs(bank_dir, exist_ok=True)
    _safe_print(f"  [{idx}/{total}] {bank_config['bank_name']} ({bank_config['currency']}) ...")
    try:
        pdf_path = pdf_gen.generate_consolidated_vault_pdf(
            bank_key, bank_config, bank_dir, include_country_binder=True
        )
        _safe_print(f"    ✓ {os.path.basename(pdf_path)}")
        return bank_key, pdf_path, None
    except Exception as exc:
        _safe_print(f"    ✗ ERROR {bank_key}: {exc}")
        logging.exception(f"Failed to generate PDF for {bank_key}")
        return bank_key, None, str(exc)


def main():
    """Generate vault PDFs for every central bank in the world, grouped by region, and ZIP them."""
    # Import the PDF generation functions from the main script
    sys.path.insert(0, SCRIPT_DIR)
    import generate_bidvest_bca_vault_pdfs as pdf_gen

    # Override imported module's timestamps to match this script's values,
    # ensuring consistent dates across vault_id, PDF content, and filenames.
    pdf_gen.TIMESTAMP = TIMESTAMP
    pdf_gen.TS_STR = TS_STR
    pdf_gen.TS_DISPLAY = TS_DISPLAY
    pdf_gen.TS_DATE = TIMESTAMP.strftime("%B %d, %Y")

    print("=" * 80)
    print("KORE NATION  |  GLOBAL CENTRAL BANK VAULT DOCUMENTATION GENERATOR")
    print(f"Timestamp: {TS_DISPLAY}")
    print(f"Parallel workers: {WORKERS}")
    print("=" * 80)

    base_output_dir = os.path.join(os.getcwd(), f"global_central_bank_vault_documents_{TS_STR}")
    os.makedirs(base_output_dir, exist_ok=True)

    total_banks = sum(len(banks) for banks in REGIONS.values())
    generated_count = 0
    failed_count = 0

    # Pre-create all region dirs and build the flat task list, preserving
    # region grouping in the output directory structure.
    tasks = []
    idx = 1
    for region_name, banks in REGIONS.items():
        region_dir = os.path.join(base_output_dir, region_name)
        os.makedirs(region_dir, exist_ok=True)
        for bank_info in banks:
            tasks.append((pdf_gen, bank_info, region_dir, base_output_dir, idx, total_banks))
            idx += 1

    print(f"\nDispatching {total_banks} banks to {WORKERS} workers ...\n")

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {executor.submit(_generate_one, t): t for t in tasks}
        for future in as_completed(futures):
            bank_key, pdf_path, err = future.result()
            if err is None:
                generated_count += 1
            else:
                failed_count += 1

    print(f"\n  Done: {generated_count} generated, {failed_count} failed")

    # Create ZIP file
    zip_filename = f"KoreNation_Global_Central_Bank_Vault_Documents_{TS_STR}.zip"
    zip_path = os.path.join(base_output_dir, zip_filename)

    print(f"\n{'=' * 80}")
    print(f"Creating ZIP archive: {zip_filename}")
    print(f"{'=' * 80}")

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for region_name in REGIONS:
            region_dir = os.path.join(base_output_dir, region_name)
            for root, dirs, files in os.walk(region_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, base_output_dir)
                    zf.write(file_path, arcname)

    # Generate manifest
    manifest = {
        "generator": "Kore Nation Global Central Bank Vault Documentation Generator",
        "timestamp": TS_DISPLAY,
        "format": "Single consolidated PDF per central bank vault",
        "total_regions": len(REGIONS),
        "total_central_banks": total_banks,
        "total_generated": generated_count,
        "zip_file": zip_filename,
        "regions": {},
    }
    for region_name, banks in REGIONS.items():
        manifest["regions"][region_name] = {
            "count": len(banks),
            "banks": [b["bank_name"] for b in banks],
        }

    manifest_path = os.path.join(base_output_dir, f"global_vault_manifest_{TS_STR}.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n{'=' * 80}")
    print("GLOBAL GENERATION COMPLETE")
    print(f"Output directory: {base_output_dir}")
    print(f"ZIP archive: {zip_path}")
    print(f"ZIP size: {os.path.getsize(zip_path) / (1024 * 1024):.1f} MB")
    print(f"Manifest: {manifest_path}")
    print(f"Total regions: {len(REGIONS)}")
    print(f"Total central banks: {total_banks}")
    print(f"Successfully generated: {generated_count}")
    print(f"{'=' * 80}")

    return zip_path


if __name__ == "__main__":
    main()
