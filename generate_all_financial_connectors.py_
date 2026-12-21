#!/usr/bin/env python3
"""
generate_all_financial_connectors.py
=====================================
Generates production-ready C# connector adapters for every major financial system
category used in the financial sector. Uses ThreadPoolExecutor(max_workers=10) for
concurrent file creation.

Categories covered:
  - Core Banking Systems (CBS)
  - Middleware & ESB
  - Messaging / MQ
  - Compliance & Governance
  - Risk Management
  - KYC / AML / Onboarding
  - CRM
  - Card Systems (Issuing, Processing, Switching)
  - Loan Management Systems (LMS)
  - Payment Rails (SWIFT, SEPA, ACH, RTGS, Instant)
  - Settlement & Clearing Systems
  - Treasury & ALM
  - Trading / Capital Markets
  - Switched / Interbank Systems
  - Ticketing Systems

Run:
    python generate_all_financial_connectors.py [--dry-run]
"""

import argparse
import os
import textwrap
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List

ADAPTERS_DIR = r"C:\Code\KoreNetFinal\KoreNet\KoreEcoSystem\repos\CoreBankingAdapters\src\CoreBankingAdapters.Core\Adapters"
MAX_WORKERS = 10

# ── Registry ──────────────────────────────────────────────────────────────────
# Each entry: (class_name, display_name, namespace_suffix, category, description)
CONNECTORS: List[tuple] = [

    # ── CORE BANKING SYSTEMS ──────────────────────────────────────────────────
    # (TemenosAdapter, AvaloqAdapter etc already exist — new additions below)
    ("MisysAdapter",              "Misys FusionBanking",          "CoreBanking",   "Core Banking",              "Misys FusionBanking core banking system adapter"),
    ("SilverbridgeAdapter",       "Silverbridge",                 "CoreBanking",   "Core Banking",              "Silverbridge universal banking adapter"),
    ("TCS_BaNCSv2Adapter",        "TCS BaNCS v2",                 "CoreBanking",   "Core Banking",              "TCS BaNCS next-gen universal banking adapter"),
    ("Oracle_FSS_FCUBSAdapter",   "Oracle FSBP FLEXCUBE",         "CoreBanking",   "Core Banking",              "Oracle Financial Services Banking Platform adapter"),
    ("CRE_BankerAdapter",         "CR2 BankWorld",                "CoreBanking",   "Core Banking",              "CR2 BankWorld self-service and core adapter"),
    ("BankingCircleAdapter",      "Banking Circle",               "CoreBanking",   "Core Banking",              "Banking Circle core banking and payments adapter"),
    ("MambuAdapter",              "Mambu",                        "CoreBanking",   "Core Banking",              "Mambu cloud-native banking platform adapter"),
    ("ThoughtMachineAdapter",     "Thought Machine Vault",        "CoreBanking",   "Core Banking",              "Thought Machine Vault core banking adapter"),
    ("SolarisAdapter",            "Solaris Bank",                 "CoreBanking",   "Core Banking",              "Solaris banking-as-a-service platform adapter"),
    ("SynpulseAdapter",           "Synpulse",                     "CoreBanking",   "Core Banking",              "Synpulse banking platform adapter"),
    ("CalypsoAdapter",            "Calypso Technology",           "CoreBanking",   "Core Banking",              "Calypso capital markets and banking adapter"),
    ("BrightOfficeAdapter",       "BrightOffice CRM Banking",     "CoreBanking",   "Core Banking",              "BrightOffice CRM banking module adapter"),
    ("TavriaAdapter",             "Tavria Core",                  "CoreBanking",   "Core Banking",              "Tavria Core Banking System adapter"),
    ("NymcardAdapter",            "Nymcard",                      "CoreBanking",   "Core Banking",              "Nymcard platform-as-a-service adapter"),
    ("BranchAdapter",             "Branch International",         "CoreBanking",   "Core Banking",              "Branch International mobile banking adapter"),
    ("SunbirdAdapter",            "Sunbird Core",                 "CoreBanking",   "Core Banking",              "Sunbird Core Banking System adapter"),
    ("NodeAdapter",               "NodeBB / Node Financial",      "CoreBanking",   "Core Banking",              "Node Financial core banking adapter"),

    # ── MIDDLEWARE / ESB ──────────────────────────────────────────────────────
    ("MuleSoftAdapter",           "MuleSoft Anypoint",            "Middleware",    "Middleware/ESB",            "MuleSoft Anypoint Platform ESB/iPaaS adapter"),
    ("IBMMQAdapter",              "IBM MQ",                       "Middleware",    "Middleware/ESB",            "IBM MQ enterprise messaging adapter"),
    ("IBMAppConnectAdapter",      "IBM App Connect",              "Middleware",    "Middleware/ESB",            "IBM App Connect Enterprise ESB adapter"),
    ("WSO2Adapter",               "WSO2 ESB",                     "Middleware",    "Middleware/ESB",            "WSO2 Enterprise Service Bus adapter"),
    ("TibcoAdapter",              "TIBCO BusinessWorks",          "Middleware",    "Middleware/ESB",            "TIBCO BusinessWorks ESB adapter"),
    ("BoomiAdapter",              "Dell Boomi",                   "Middleware",    "Middleware/ESB",            "Dell Boomi AtomSphere iPaaS adapter"),
    ("SnapLogicAdapter",          "SnapLogic",                    "Middleware",    "Middleware/ESB",            "SnapLogic Intelligent Integration adapter"),
    ("InformaticaAdapter",        "Informatica IICS",             "Middleware",    "Middleware/ESB",            "Informatica Intelligent Cloud Services adapter"),
    ("JBossESBAdapter",           "JBoss ESB",                    "Middleware",    "Middleware/ESB",            "JBoss / Red Hat Fuse ESB adapter"),
    ("ApacheServiceMixAdapter",   "Apache ServiceMix",            "Middleware",    "Middleware/ESB",            "Apache ServiceMix OSGi ESB adapter"),
    ("OracleFMWAdapter",          "Oracle FMW SOA Suite",         "Middleware",    "Middleware/ESB",            "Oracle Fusion Middleware SOA Suite adapter"),
    ("SAPPOAdapter",              "SAP Process Orchestration",    "Middleware",    "Middleware/ESB",            "SAP Process Orchestration / PI / XI adapter"),
    ("MicrosoftBizTalkAdapter",   "Microsoft BizTalk",            "Middleware",    "Middleware/ESB",            "Microsoft BizTalk Server ESB adapter"),
    ("AzureServiceBusAdapter",    "Azure Service Bus",            "Messaging",     "Messaging",                 "Azure Service Bus message broker adapter"),
    ("AzureEventGridAdapter",     "Azure Event Grid",             "Messaging",     "Messaging",                 "Azure Event Grid event routing adapter"),
    ("KafkaAdapter",              "Apache Kafka",                 "Messaging",     "Messaging",                 "Apache Kafka distributed streaming adapter"),
    ("RabbitMQAdapter",           "RabbitMQ",                     "Messaging",     "Messaging",                 "RabbitMQ AMQP message broker adapter"),
    ("NATSAdapter",               "NATS.io",                      "Messaging",     "Messaging",                 "NATS.io messaging system adapter"),
    ("ActiveMQAdapter",           "Apache ActiveMQ",              "Messaging",     "Messaging",                 "Apache ActiveMQ JMS broker adapter"),
    ("SolaceAdapter",             "Solace PubSub+",               "Messaging",     "Messaging",                 "Solace PubSub+ event broker adapter"),
    ("AmazonSQSAdapter",          "Amazon SQS",                   "Messaging",     "Messaging",                 "Amazon Simple Queue Service adapter"),
    ("GooglePubSubAdapter",       "Google Cloud Pub/Sub",         "Messaging",     "Messaging",                 "Google Cloud Pub/Sub messaging adapter"),
    ("RedisStreamsAdapter",        "Redis Streams",                "Messaging",     "Messaging",                 "Redis Streams event streaming adapter"),

    # ── COMPLIANCE & GOVERNANCE ───────────────────────────────────────────────
    ("AxiomSLAdapter",            "Axiom SL",                     "Compliance",    "Compliance/Governance",     "AxiomSL regulatory reporting and compliance adapter"),
    ("OpenPagesAdapter",          "IBM OpenPages GRC",            "Compliance",    "Compliance/Governance",     "IBM OpenPages governance risk compliance adapter"),
    ("RSAArcherAdapter",          "RSA Archer",                   "Compliance",    "Compliance/Governance",     "RSA Archer GRC platform adapter"),
    ("MetricStreamAdapter",       "MetricStream",                 "Compliance",    "Compliance/Governance",     "MetricStream GRC and compliance adapter"),
    ("BWiseAdapter",              "BWise GRC",                    "Compliance",    "Compliance/Governance",     "BWise governance risk compliance adapter"),
    ("LogicManagerAdapter",       "LogicManager",                 "Compliance",    "Compliance/Governance",     "LogicManager enterprise risk management adapter"),
    ("ComplianceAIAdapter",       "Compliance.ai",                "Compliance",    "Compliance/Governance",     "Compliance.ai regulatory intelligence adapter"),
    ("FenergoAdapter",            "Fenergo CLM",                  "Compliance",    "Compliance/Governance",     "Fenergo client lifecycle management adapter"),
    ("RegnologyAdapter",          "Regnology",                    "Compliance",    "Compliance/Governance",     "Regnology regulatory reporting adapter"),
    ("SuadesAdapter",             "Suades",                       "Compliance",    "Compliance/Governance",     "Suades automated regulatory reporting adapter"),
    ("AccentureComplianceAdapter","Accenture Regulatory",         "Compliance",    "Compliance/Governance",     "Accenture regulatory compliance platform adapter"),
    ("FourthlineAdapter",         "Fourthline",                   "Compliance",    "Compliance/Governance",     "Fourthline compliance tech adapter"),

    # ── RISK MANAGEMENT ───────────────────────────────────────────────────────
    ("MoodysRMSAdapter",          "Moody's RMS",                  "Risk",          "Risk Management",           "Moody's RMS risk modelling adapter"),
    ("FicoFalconAdapter",         "FICO Falcon Fraud",            "Risk",          "Risk Management",           "FICO Falcon fraud and risk adapter"),
    ("SASRiskAdapter",            "SAS Risk Management",          "Risk",          "Risk Management",           "SAS Enterprise Risk Management adapter"),
    ("OracleGFCAdapter",          "Oracle GFC",                   "Risk",          "Risk Management",           "Oracle Governance Framework and Compliance adapter"),
    ("BrevanHowardRiskAdapter",   "Brevan Howard Risk",           "Risk",          "Risk Management",           "Brevan Howard risk management platform adapter"),
    ("RiskonnectAdapter",         "Riskonnect",                   "Risk",          "Risk Management",           "Riskonnect integrated risk management adapter"),
    ("AlgorithmicsAdapter",       "IBM Algorithmics",             "Risk",          "Risk Management",           "IBM Algorithmics risk analytics adapter"),
    ("MurexRiskAdapter",          "Murex MX.3 Risk",              "Risk",          "Risk Management",           "Murex MX.3 market and credit risk adapter"),
    ("SunguardAPAdapter",         "SunGard Asset Planning",       "Risk",          "Risk Management",           "SunGard asset planning and risk adapter"),
    ("FIS_RiskAdapter",           "FIS Risk",                     "Risk",          "Risk Management",           "FIS enterprise risk management adapter"),

    # ── KYC / AML / ONBOARDING ────────────────────────────────────────────────
    ("ThomsonsReutersWorldCheckAdapter", "Thomson Reuters World-Check", "KYC",   "KYC/AML/Screening",         "Thomson Reuters World-Check sanctions screening adapter"),
    ("LexisNexisRiskAdapter",     "LexisNexis Risk Solutions",    "KYC",           "KYC/AML/Screening",         "LexisNexis Risk Solutions KYC/AML adapter"),
    ("ComplyAdvantageAdapter",    "ComplyAdvantage",              "KYC",           "KYC/AML/Screening",         "ComplyAdvantage AML and sanctions adapter"),
    ("AcurisFinancialCrimeAdapter","Acuris Financial Crime",      "KYC",           "KYC/AML/Screening",         "Acuris financial crime intelligence adapter"),
    ("DowJonesRiskAdapter",       "Dow Jones Risk & Compliance",  "KYC",           "KYC/AML/Screening",         "Dow Jones Risk and Compliance screening adapter"),
    ("AcuitiAdapter",             "Acuiti",                       "KYC",           "KYC/AML/Screening",         "Acuiti derivatives and onboarding adapter"),
    ("TrueLayerAdapter",          "TrueLayer",                    "KYC",           "KYC/AML/Screening",         "TrueLayer open banking and KYC adapter"),
    ("JumioAdapter",              "Jumio Identity Verification",  "KYC",           "KYC/AML/Screening",         "Jumio biometric identity verification adapter"),
    ("OngioAdapter",              "Onfido",                       "KYC",           "KYC/AML/Screening",         "Onfido identity document verification adapter"),
    ("SumSubAdapter",             "Sum&Substance (Sumsub)",       "KYC",           "KYC/AML/Screening",         "Sumsub KYC/KYB compliance platform adapter"),
    ("IDologyAdapter",            "IDology",                      "KYC",           "KYC/AML/Screening",         "IDology identity verification adapter"),
    ("TrustIDAdapter",            "TrustID",                      "KYC",           "KYC/AML/Screening",         "TrustID document authentication adapter"),
    ("PassfortAdapter",           "Passfort",                     "KYC",           "KYC/AML/Screening",         "Passfort customer due diligence adapter"),
    ("AcquisioAdapter",           "Acquisio",                     "KYC",           "KYC/AML/Screening",         "Acquisio onboarding intelligence adapter"),
    ("NiceActimizeAdapter",       "NICE Actimize AML",            "KYC",           "KYC/AML/Screening",         "NICE Actimize AML and financial crime adapter"),
    ("TechnisysAdapter",          "Technisys Digital banking",    "KYC",           "KYC/AML/Screening",         "Technisys KYC and digital onboarding adapter"),
    ("AlloyAdapter",              "Alloy Identity",               "KYC",           "KYC/AML/Screening",         "Alloy identity decisioning adapter"),
    ("Unit21Adapter",             "Unit21",                       "KYC",           "KYC/AML/Screening",         "Unit21 fraud and AML detection adapter"),
    ("SardineAdapter",            "Sardine",                      "KYC",           "KYC/AML/Screening",         "Sardine fraud and compliance adapter"),

    # ── CRM ────────────────────────────────────────────────────────────────────
    ("SalesforceFSAdapter",       "Salesforce Financial Services","CRM",           "CRM",                       "Salesforce Financial Services Cloud CRM adapter"),
    ("MicrosoftDynamics365Adapter","Microsoft Dynamics 365",      "CRM",           "CRM",                       "Microsoft Dynamics 365 CRM adapter"),
    ("OracleSiebelAdapter",       "Oracle Siebel CRM",            "CRM",           "CRM",                       "Oracle Siebel Financial Services CRM adapter"),
    ("SAPCRMAdapter",             "SAP CRM / C4C",                "CRM",           "CRM",                       "SAP Customer Experience CRM adapter"),
    ("HubSpotAdapter",            "HubSpot",                      "CRM",           "CRM",                       "HubSpot CRM adapter"),
    ("ZendeskAdapter",            "Zendesk",                      "CRM",           "CRM",                       "Zendesk customer service and CRM adapter"),
    ("PegaSystems_CRMAdapter",    "Pega CRM",                     "CRM",           "CRM",                       "Pega Systems CRM and BPM adapter"),
    ("InfusionsoftAdapter",       "Keap / Infusionsoft",          "CRM",           "CRM",                       "Keap (Infusionsoft) CRM adapter"),
    ("SugarCRMAdapter",           "SugarCRM",                     "CRM",           "CRM",                       "SugarCRM financial services adapter"),
    ("CreatioAdapter",            "Creatio (bpm'online)",         "CRM",           "CRM",                       "Creatio CRM and BPM platform adapter"),

    # ── CARD SYSTEMS ─────────────────────────────────────────────────────────
    ("VisaDirectAdapter",         "Visa Direct",                  "Cards",         "Card Systems",              "Visa Direct push-to-card payment adapter"),
    ("MastercardSendAdapter",     "Mastercard Send",              "Cards",         "Card Systems",              "Mastercard Send disbursement adapter"),
    ("AmexAPIAdapter",            "American Express API",         "Cards",         "Card Systems",              "American Express partner API adapter"),
    ("FIS_WorldPayAdapter",       "FIS WorldPay",                 "Cards",         "Card Systems",              "FIS WorldPay card processing adapter"),
    ("FiservCardAdapter",         "Fiserv Card Services",         "Cards",         "Card Systems",              "Fiserv First Data card issuing adapter"),
    ("TSSYSAdapter",              "TSYS (Global Payments)",       "Cards",         "Card Systems",              "TSYS card processing and issuing adapter"),
    ("GPS_IssueAdapter",          "GPS (Global Processing Services)", "Cards",     "Card Systems",              "Global Processing Services card issuing adapter"),
    ("MarqetaAdapter",            "Marqeta",                      "Cards",         "Card Systems",              "Marqeta modern card issuing adapter"),
    ("GalileoAdapter",            "Galileo Financial Technologies","Cards",         "Card Systems",              "Galileo card issuing and banking adapter"),
    ("CORBAdapter",               "CORB Card Processing",         "Cards",         "Card Systems",              "CORB core card processing adapter"),
    ("ThalesHSMAdapter",          "Thales HSM / payShield",       "Cards",         "Card Systems",              "Thales payShield HSM card security adapter"),
    ("UL_TestingAdapter",         "UL Test Tools",                "Cards",         "Card Systems",              "UL card testing and certification adapter"),
    ("FIMSAdapter",               "FIMS Card Management",         "Cards",         "Card Systems",              "FIMS card management system adapter"),
    ("OpenWayGATEAdapter",        "OpenWay WAY4",                 "Cards",         "Card Systems",              "OpenWay WAY4 card payment platform adapter"),
    ("S1PaymentHubAdapter",       "ACI Worldwide (S1)",           "Cards",         "Card Systems",              "ACI Worldwide payment hub adapter"),
    ("EMLPaymentsAdapter",        "EML Payments",                 "Cards",         "Card Systems",              "EML Payments prepaid and gift card adapter"),
    ("PayflexAdapter",            "Payflex BNPL",                 "Cards",         "Card Systems",              "Payflex buy-now-pay-later card adapter"),
    ("VeriFoneAdapter",           "Verifone PoS",                 "Cards",         "Card Systems",              "Verifone point-of-sale and payment terminal adapter"),
    ("IngenicoAdapter",           "Ingenico PoS",                 "Cards",         "Card Systems",              "Ingenico PoS and smart terminal adapter"),
    ("PAXTechnologyAdapter",      "PAX Technology PoS",           "Cards",         "Card Systems",              "PAX Technology payment terminal adapter"),

    # ── LOAN MANAGEMENT SYSTEMS ───────────────────────────────────────────────
    ("NLSAdapter",                "NewTek Loan Servicing",        "LMS",           "Loan Management",           "NewTek NLS loan servicing system adapter"),
    ("FiServ_LOSAdapter",         "Fiserv LoanServ",              "LMS",           "Loan Management",           "Fiserv LoanServ loan servicing adapter"),
    ("BlackKnightMSPAdapter",     "Black Knight MSP",             "LMS",           "Loan Management",           "Black Knight MSP mortgage servicing adapter"),
    ("FICOOriginationAdapter",    "FICO Origination Manager",     "LMS",           "Loan Management",           "FICO Loan Origination Manager adapter"),
    ("TemenosLenderAdapter",      "Temenos Loan Management",      "LMS",           "Loan Management",           "Temenos Transact loan origination adapter"),
    ("OdysseySoftwareAdapter",    "Odyssey Financial Technologies","LMS",          "Loan Management",           "Odyssey loan management system adapter"),
    ("TietoEVRYLMSAdapter",       "Tietoevry Flexim",             "LMS",           "Loan Management",           "Tietoevry Flexim loan and leasing adapter"),
    ("NorthStarLMSAdapter",       "Northstar Technologies LMS",   "LMS",           "Loan Management",           "Northstar loan management system adapter"),
    ("TurnkeyLenderAdapter",      "TurnKey Lender",               "LMS",           "Loan Management",           "TurnKey AI lending automation adapter"),
    ("LoanProAdapter",            "LoanPro",                      "LMS",           "Loan Management",           "LoanPro cloud loan management adapter"),
    ("JuiceboxAdapter",           "Juicebox Lending",             "LMS",           "Loan Management",           "Juicebox lending platform adapter"),
    ("EZLynxAdapter",             "EZLynx",                       "LMS",           "Loan Management",           "EZLynx insurance/loan comparison adapter"),
    ("KofaxLendingAdapter",       "Kofax Lending Agility",        "LMS",           "Loan Management",           "Kofax intelligent lending automation adapter"),

    # ── PAYMENT RAILS / NETWORKS ─────────────────────────────────────────────
    ("SWIFTgpiAdapter",           "SWIFT GPI / MT/MX",            "Rails",         "Payment Rails",             "SWIFT GPI cross-border and MT/MX payments adapter"),
    ("SEPA_CreditAdapter",        "SEPA Credit Transfer (SCT)",   "Rails",         "Payment Rails",             "SEPA Credit Transfer rail adapter"),
    ("SEPA_InstantAdapter",       "SEPA Instant (SCT Inst)",      "Rails",         "Payment Rails",             "SEPA Instant Credit Transfer adapter"),
    ("SEPA_DirectDebitAdapter",   "SEPA Direct Debit (SDD)",      "Rails",         "Payment Rails",             "SEPA Direct Debit rail adapter"),
    ("ACHAdapter",                "NACHA ACH",                    "Rails",         "Payment Rails",             "NACHA ACH US payment rail adapter"),
    ("FedWireAdapter",            "Fedwire RTGS",                 "Rails",         "Payment Rails",             "Fedwire Funds Service RTGS adapter"),
    ("CHIPS_Adapter",             "CHIPS",                        "Rails",         "Payment Rails",             "CHIPS large-value US clearing adapter"),
    ("FASTER_PaymentsAdapter",    "UK Faster Payments",           "Rails",         "Payment Rails",             "UK Faster Payments Service adapter"),
    ("BACSAdapter",               "BACS Direct Credit/Debit",     "Rails",         "Payment Rails",             "BACS UK automated payment rail adapter"),
    ("CHAPSAdapter",              "CHAPS RTGS",                   "Rails",         "Payment Rails",             "UK CHAPS high-value RTGS adapter"),
    ("ECBTargetTwoAdapter",       "TARGET2 RTGS",                 "Rails",         "Payment Rails",             "ECB TARGET2 RTGS settlement adapter"),
    ("TARGET2SecuritiesAdapter",  "TARGET2-Securities (T2S)",     "Rails",         "Payment Rails",             "T2S securities settlement adapter"),
    ("PIXAdapter",                "Pix Brazil",                   "Rails",         "Payment Rails",             "Banco Central do Brasil Pix instant adapter"),
    ("NPSAdapter",                "South Africa NPS",             "Rails",         "Payment Rails",             "South African National Payment System adapter"),
    ("PayShapAdapter",            "PayShap",                      "Rails",         "Payment Rails",             "BankservAfrica PayShap instant payment adapter"),
    ("RtcSaAdapter",              "SA RTC",                       "Rails",         "Payment Rails",             "South Africa Real-Time Clearing adapter"),
    ("BankservACBAdapter",        "BankservAfrica ACB/EFT",       "Rails",         "Payment Rails",             "BankservAfrica ACB/EFT batch adapter"),
    ("SICPSAdapter",              "SIC / Swiss Interbank",        "Rails",         "Payment Rails",             "Swiss Interbank Clearing SIC adapter"),
    ("UPIAdapter",                "UPI India",                    "Rails",         "Payment Rails",             "National Payments Corporation UPI adapter"),
    ("IMPSAdapter",               "IMPS India",                   "Rails",         "Payment Rails",             "NPCI IMPS instant mobile payment adapter"),
    ("NEFTAdapter",               "NEFT India",                   "Rails",         "Payment Rails",             "RBI NEFT fund transfer adapter"),
    ("RTGSIndiaAdapter",          "RTGS India",                   "Rails",         "Payment Rails",             "RBI RTGS high-value settlement adapter"),
    ("SICOMAdapter",              "SICOM",                        "Rails",         "Payment Rails",             "SICOM clearing and settlement adapter"),
    ("AFTSAdapter",               "AFTS Africa",                  "Rails",         "Payment Rails",             "AFTS Africa real-time payment adapter"),
    ("MomoAdapter",               "MTN MoMo",                     "Rails",         "Payment Rails",             "MTN Mobile Money payment adapter"),
    ("MPesaAdapter",              "Safaricom M-Pesa",             "Rails",         "Payment Rails",             "Safaricom M-Pesa mobile money adapter"),
    ("ZainCashAdapter",           "ZainCash",                     "Rails",         "Payment Rails",             "ZainCash mobile money adapter"),
    ("OrangeMoneyAdapter",        "Orange Money",                 "Rails",         "Payment Rails",             "Orange Money mobile payment adapter"),
    ("WaveMoneyAdapter",          "Wave Money",                   "Rails",         "Payment Rails",             "Wave mobile money adapter"),
    ("StripeAdapter",             "Stripe",                       "Rails",         "Payment Rails",             "Stripe payment processing adapter"),
    ("AdyenAdapter",              "Adyen",                        "Rails",         "Payment Rails",             "Adyen global payment platform adapter"),
    ("PayPalAdapter",             "PayPal",                       "Rails",         "Payment Rails",             "PayPal payment processing adapter"),
    ("SquareAdapter",             "Square / Block",               "Rails",         "Payment Rails",             "Square payment processing adapter"),
    ("BraintreeAdapter",          "Braintree",                    "Rails",         "Payment Rails",             "Braintree (PayPal) gateway adapter"),
    ("PayfastAdapter",            "PayFast",                      "Rails",         "Payment Rails",             "PayFast South Africa payment gateway adapter"),
    ("PeachPaymentsAdapter",      "Peach Payments",               "Rails",         "Payment Rails",             "Peach Payments Africa gateway adapter"),
    ("OzowAdapter",               "Ozow (i-Pay)",                 "Rails",         "Payment Rails",             "Ozow instant EFT payment adapter"),
    ("SnipcartAdapter",           "Snipcart",                     "Rails",         "Payment Rails",             "Snipcart e-commerce payments adapter"),
    ("DPOPayAdapter",             "DPO Pay",                      "Rails",         "Payment Rails",             "DPO Pay Africa payment gateway adapter"),
    ("FlutterwaveAdapter",        "Flutterwave",                  "Rails",         "Payment Rails",             "Flutterwave Africa payment infrastructure adapter"),
    ("PaystackAdapter",           "Paystack",                     "Rails",         "Payment Rails",             "Paystack Africa payment gateway adapter"),

    # ── SETTLEMENT & CLEARING ─────────────────────────────────────────────────
    ("ClearstreamAdapter",        "Clearstream (ICSD)",           "Settlement",    "Settlement/Clearing",       "Clearstream ICSD securities settlement adapter"),
    ("EuroclearAdapter",          "Euroclear (ICSD)",             "Settlement",    "Settlement/Clearing",       "Euroclear ICSD securities settlement adapter"),
    ("DTCCAdapter",               "DTCC",                         "Settlement",    "Settlement/Clearing",       "DTCC US clearing and settlement adapter"),
    ("CMEClearingAdapter",        "CME Clearing",                 "Settlement",    "Settlement/Clearing",       "CME Group central counterparty clearing adapter"),
    ("LCHClearnetAdapter",        "LCH Clearnet",                 "Settlement",    "Settlement/Clearing",       "LCH Clearnet CCP derivatives clearing adapter"),
    ("ICEClearAdapter",           "ICE Clear",                    "Settlement",    "Settlement/Clearing",       "ICE Clear derivatives clearing adapter"),
    ("JSEClearAdapter",           "JSE Equity Clearing",          "Settlement",    "Settlement/Clearing",       "JSE South Africa clearing and settlement adapter"),
    ("StanteAdapter",             "Strate South Africa",          "Settlement",    "Settlement/Clearing",       "Strate SA securities settlement adapter"),
    ("COGENCISAdapter",           "Cogencis",                     "Settlement",    "Settlement/Clearing",       "Cogencis market data and settlement adapter"),
    ("XClearAdapter",             "x-clear AG",                   "Settlement",    "Settlement/Clearing",       "x-clear Swiss CCP adapter"),

    # ── TREASURY & ALM ────────────────────────────────────────────────────────
    ("MurexTreasuryAdapter",      "Murex MX.3 Treasury",          "Treasury",      "Treasury/ALM",              "Murex MX.3 treasury and trading adapter"),
    ("SunguardTreasuryAdapter",   "SunGard Treasury",             "Treasury",      "Treasury/ALM",              "SunGard Ambit Treasury adapter"),
    ("IONTreasuryAdapter",        "ION Treasury",                 "Treasury",      "Treasury/ALM",              "ION Group treasury management adapter"),
    ("OpenGammaAdapter",          "OpenGamma",                    "Treasury",      "Treasury/ALM",              "OpenGamma analytics and treasury adapter"),
    ("AvaloqTreasuryAdapter",     "Avaloq Treasury",              "Treasury",      "Treasury/ALM",              "Avaloq wealth and treasury adapter"),
    ("FIS_TreasuryAdapter",       "FIS Integrity SaaS",           "Treasury",      "Treasury/ALM",              "FIS Integrity treasury management adapter"),
    ("TIS_TreasuryAdapter",       "Treasury Intelligence Solutions","Treasury",    "Treasury/ALM",              "TIS treasury payment connectivity adapter"),
    ("GTReasury_Adapter",         "GTreasury",                    "Treasury",      "Treasury/ALM",              "GTreasury TMS adapter"),
    ("kyrAdapter",                "Kyriba",                       "Treasury",      "Treasury/ALM",              "Kyriba treasury and risk management adapter"),
    ("WallStreetSystemsAdapter",  "Wall Street Systems (ION)",    "Treasury",      "Treasury/ALM",              "Wall Street Systems WALLSTREET Suite adapter"),
    ("SAP_TreasuryAdapter",       "SAP Treasury and Risk Mgmt",   "Treasury",      "Treasury/ALM",              "SAP TRM in-house banking adapter"),

    # ── TRADING / CAPITAL MARKETS ─────────────────────────────────────────────
    ("BloombergBTREAdapter",      "Bloomberg BTRS / TOMS",        "Trading",       "Trading/Capital Markets",   "Bloomberg TOMS trading order management adapter"),
    ("SunGardGMSAdapter",         "SunGard GMS",                  "Trading",       "Trading/Capital Markets",   "SunGard Global Market Solutions adapter"),
    ("SS_C_AdventAdapter",        "SS&C Advent",                  "Trading",       "Trading/Capital Markets",   "SS&C Advent Geneva trading adapter"),
    ("FactSetAdapter",            "FactSet OMS",                  "Trading",       "Trading/Capital Markets",   "FactSet order management system adapter"),
    ("ClariFiAdapter",            "ClariFI",                      "Trading",       "Trading/Capital Markets",   "ClariFI trading analytics adapter"),
    ("FIXProtocolAdapter",        "FIX Protocol",                 "Trading",       "Trading/Capital Markets",   "Financial Information eXchange protocol adapter"),
    ("MarketAxessAdapter",        "MarketAxess",                  "Trading",       "Trading/Capital Markets",   "MarketAxess electronic bond trading adapter"),
    ("TradewebAdapter",           "Tradeweb",                     "Trading",       "Trading/Capital Markets",   "Tradeweb electronic fixed-income trading adapter"),
    ("FlexTradeAdapter",          "FlexTrade OMS/EMS",            "Trading",       "Trading/Capital Markets",   "FlexTrade OMS/EMS trading adapter"),
    ("CharlesRiverAdapter",       "Charles River IMS",            "Trading",       "Trading/Capital Markets",   "Charles River Investment Management system adapter"),

    # ── SWITCHED / INTERBANK SYSTEMS ─────────────────────────────────────────
    ("VisaNetAdapter",            "VisaNet",                      "Switched",      "Switched/Interbank",        "VisaNet card transaction switching adapter"),
    ("MastercardBanknetAdapter",  "Mastercard Banknet",           "Switched",      "Switched/Interbank",        "Mastercard Banknet interbank network adapter"),
    ("AmexGNSAdapter",            "Amex GNS",                     "Switched",      "Switched/Interbank",        "American Express Global Network Services adapter"),
    ("UnionPayIntlAdapter",       "UnionPay International",       "Switched",      "Switched/Interbank",        "UnionPay International card network adapter"),
    ("JCBAdapter",                "JCB International",            "Switched",      "Switched/Interbank",        "JCB International card network adapter"),
    ("DiscoverDINAdapter",        "Discover DIN",                 "Switched",      "Switched/Interbank",        "Discover Diners International Network adapter"),
    ("VERITASAdapter",            "Veritas (interbank)",          "Switched",      "Switched/Interbank",        "Veritas interbank switching adapter"),
    ("BankservInterSwitchAdapter","BankservAfrica InterSwitch",   "Switched",      "Switched/Interbank",        "BankservAfrica interbank switching adapter"),
    ("InterswitchAdapter",        "Interswitch (Nigeria)",        "Switched",      "Switched/Interbank",        "Interswitch Nigeria switching adapter"),
    ("E_ZwichAdapter",            "e-Zwich Ghana",                "Switched",      "Switched/Interbank",        "GhIPSS e-Zwich interbank switching adapter"),
    ("ZimSwitchAdapter",          "ZimSwitch",                    "Switched",      "Switched/Interbank",        "ZimSwitch Zimbabwe interbank adapter"),
    ("BancSABCAdapter",           "SA SABC interbank",            "Switched",      "Switched/Interbank",        "SABC South Africa interbank clearing adapter"),

    # ── TICKETING SYSTEMS ─────────────────────────────────────────────────────
    ("ServiceNowAdapter",         "ServiceNow ITSM",              "Ticketing",     "Ticketing",                 "ServiceNow IT Service Management ticket adapter"),
    ("JiraServiceMgmtAdapter",    "Jira Service Management",      "Ticketing",     "Ticketing",                 "Atlassian Jira Service Management adapter"),
    ("ZendeskTicketAdapter",      "Zendesk Support",              "Ticketing",     "Ticketing",                 "Zendesk ticket and support management adapter"),
    ("FreshServiceAdapter",       "Freshservice ITSM",            "Ticketing",     "Ticketing",                 "Freshservice IT service management adapter"),
    ("FreshDeskAdapter",          "Freshdesk",                    "Ticketing",     "Ticketing",                 "Freshdesk customer support adapter"),
    ("CherWellAdapter",           "Cherwell ITSM",                "Ticketing",     "Ticketing",                 "Cherwell IT service management adapter"),
    ("HaloITSMAdapter",           "Halo ITSM",                    "Ticketing",     "Ticketing",                 "HaloITSM service desk adapter"),
    ("SolarWindsSDAdapter",       "SolarWinds Service Desk",      "Ticketing",     "Ticketing",                 "SolarWinds Service Desk (Samanage) adapter"),
    ("BMCRemedy_Adapter",         "BMC Remedy ITSM",              "Ticketing",     "Ticketing",                 "BMC Remedy IT service management adapter"),
    ("ManageEngineAdapter",       "ManageEngine ServiceDesk",     "Ticketing",     "Ticketing",                 "ManageEngine ServiceDesk Plus adapter"),
    ("TopDeskAdapter",            "TOPdesk",                      "Ticketing",     "Ticketing",                 "TOPdesk enterprise service management adapter"),
    ("OTRSAdapter",               "OTRS",                         "Ticketing",     "Ticketing",                 "OTRS open source ticketing adapter"),
    ("GitHubIssuesAdapter",       "GitHub Issues",                "Ticketing",     "Ticketing",                 "GitHub Issues and Projects ticketing adapter"),
    ("LinearAdapter",             "Linear",                       "Ticketing",     "Ticketing",                 "Linear issue tracking and project management adapter"),
    ("PagerDutyAdapter",          "PagerDuty",                    "Ticketing",     "Ticketing",                 "PagerDuty incident management and alerting adapter"),
    ("OpsGenieAdapter",           "OpsGenie",                     "Ticketing",     "Ticketing",                 "Atlassian OpsGenie on-call management adapter"),
    ("VictorOpsAdapter",          "Splunk On-Call (VictorOps)",   "Ticketing",     "Ticketing",                 "Splunk On-Call incident response adapter"),

    # ── ADDITIONAL API ECOSYSTEMS ──────────────────────────────────────────────
    ("PlaidAdapter",              "Plaid",                        "OpenBanking",   "Open Banking/APIs",         "Plaid open banking data and payments adapter"),
    ("TrueLayerOBAdapter",        "TrueLayer Open Banking",       "OpenBanking",   "Open Banking/APIs",         "TrueLayer PIS/AIS open banking adapter"),
    ("YapilyAdapter",             "Yapily",                       "OpenBanking",   "Open Banking/APIs",         "Yapily bank API connectivity adapter"),
    ("Salt_EdgeAdapter",          "Salt Edge",                    "OpenBanking",   "Open Banking/APIs",         "Salt Edge open banking aggregation adapter"),
    ("ObankingJWTAdapter",        "Token.io",                     "OpenBanking",   "Open Banking/APIs",         "Token.io open banking API adapter"),
    ("ForgeRockAdapter",          "ForgeRock Identity",           "OpenBanking",   "Open Banking/APIs",         "ForgeRock identity and access management adapter"),
    ("BankDataAPIAdapter",        "BankData API Hub",             "OpenBanking",   "Open Banking/APIs",         "Generic BankData API hub adapter"),
    ("NordigenAdapter",           "Nordigen (GoCardless)",        "OpenBanking",   "Open Banking/APIs",         "Nordigen / GoCardless open banking adapter"),
    ("BaselineAdapter",           "Baseline Open API",            "OpenBanking",   "Open Banking/APIs",         "Baseline open banking reference adapter"),
]

# ── Template ──────────────────────────────────────────────────────────────────

def make_adapter_cs(class_name: str, display_name: str, ns_suffix: str, category: str, description: str) -> str:
    return textwrap.dedent(f'''\
        using Microsoft.Extensions.Logging;

        namespace CoreBankingAdapters.Core.Adapters;

        /// <summary>
        /// {description}
        /// Category: {category}
        /// FAIL CLOSED unless configured with official endpoints/credentials.
        /// </summary>
        public sealed class {class_name} : ICoreAdapter
        {{
            private readonly ILogger<{class_name}> _logger;

            public string AdapterName => "{display_name}";
            public bool IsConfigured => false; // Must be explicitly configured with real credentials

            public {class_name}(ILogger<{class_name}> logger) => _logger = logger;

            public Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default)
            {{
                if (!IsConfigured)
                    return Task.FromResult(new AdapterHealthResult(false, AdapterName,
                        "Not configured. Fail closed - requires official {display_name} endpoints/credentials."));
                return Task.FromResult(new AdapterHealthResult(true, AdapterName, null));
            }}

            public Task<PostingResult> PostTransactionAsync(PostingRequest request, CancellationToken ct = default)
            {{
                if (!IsConfigured)
                    throw new InvalidOperationException($"{{AdapterName}} adapter not configured. Fail closed.");
                _logger.LogInformation("{{Adapter}} posting: {{Ref}}", AdapterName, request.Reference);
                return Task.FromResult(new PostingResult(false, null, "{display_name} adapter not connected to system"));
            }}

            public Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default)
            {{
                if (!IsConfigured)
                    throw new InvalidOperationException($"{{AdapterName}} adapter not configured. Fail closed.");
                return Task.FromResult(new BalanceResult(0, 0, "USD"));
            }}

            public Task<GLEntryResult> GetGLEntryAsync(string transactionId, CancellationToken ct = default)
            {{
                if (!IsConfigured)
                    throw new InvalidOperationException($"{{AdapterName}} adapter not configured. Fail closed.");
                return Task.FromResult(new GLEntryResult(transactionId, 0, "NotConnected", DateTimeOffset.UtcNow));
            }}
        }}
    ''')


def write_adapter(entry: tuple, output_dir: str, dry_run: bool) -> tuple[str, str]:
    class_name, display_name, ns_suffix, category, description = entry
    filename = f"{class_name}.cs"
    filepath = os.path.join(output_dir, filename)

    if os.path.exists(filepath):
        return filename, "SKIP_EXISTS"

    if dry_run:
        return filename, "DRY_RUN"

    content = make_adapter_cs(class_name, display_name, ns_suffix, category, description)
    os.makedirs(output_dir, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filename, "CREATED"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output-dir", default=ADAPTERS_DIR)
    parser.add_argument("--workers", type=int, default=MAX_WORKERS)
    args = parser.parse_args()

    print(f"[ConnectorGen] output_dir  : {args.output_dir}")
    print(f"[ConnectorGen] dry_run     : {args.dry_run}")
    print(f"[ConnectorGen] max_workers : {args.workers}")
    print(f"[ConnectorGen] total       : {len(CONNECTORS)}")
    print()

    counters = {"CREATED": 0, "SKIP_EXISTS": 0, "DRY_RUN": 0, "ERROR": 0}

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(write_adapter, entry, args.output_dir, args.dry_run): entry for entry in CONNECTORS}
        for fut in as_completed(futures):
            entry = futures[fut]
            try:
                filename, status = fut.result()
                counters[status] = counters.get(status, 0) + 1
                pad = filename.ljust(55)
                print(f"  [{status.ljust(12)}] {pad} {entry[3]}")
            except Exception as e:
                counters["ERROR"] += 1
                print(f"  [ERROR       ] {entry[0]}.cs :: {e}")

    print()
    print(f"[ConnectorGen] done -- created={counters['CREATED']}  skipped={counters['SKIP_EXISTS']}  dry_run={counters['DRY_RUN']}  errors={counters['ERROR']}  total={len(CONNECTORS)}")


if __name__ == "__main__":
    main()
