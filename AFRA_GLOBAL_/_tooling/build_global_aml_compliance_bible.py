#!/usr/bin/env python3
"""Build the KoreNation Global AML & Compliance Bible coffee-table PDF.

Local documentation build only. This document is a discussion reference, not
legal advice, not a regulatory filing, and not evidence of any licence,
clearance, bank relationship, payment, settlement or account balance.
"""

from __future__ import annotations

import hashlib
import html
import json
from datetime import datetime, timezone
from pathlib import Path

import brand
import fitz
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfgen import canvas as pdf_canvas

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "deliverables" / "global-aml-compliance-bible" / "2026-12-11"
PDF_PATH = OUT / "KORENATION_GLOBAL_AML_COMPLIANCE_BIBLE.pdf"
MD_PATH = OUT / "KORENATION_GLOBAL_AML_COMPLIANCE_BIBLE.md"
MANIFEST_PATH = OUT / "KORENATION_GLOBAL_AML_COMPLIANCE_BIBLE_MANIFEST.json"

PAGE_W, PAGE_H = brand.PLATE.size
MARGIN = 20 * mm
CREST = REPO / "assets/branding/korenation/korenation-crest-alpha.png"
SEAL = REPO / "assets/branding/derivatives/korenation-sovereign-authority-seal-512.png"
SEAL_ART = REPO / "assets/branding/korenation/korenation-sovereign-seal.jpg"
WORDMARK = REPO / "assets/branding/derivatives/korenation-royal-wordmark-512.png"

FOREST = brand.FOREST
FOREST_DEEP = brand.FOREST_DEEP
GOLD = brand.GOLD
COPPER = brand.COPPER
PAPER = brand.PAPER
PAPER_DEEP = brand.PAPER_DEEP
WHITE = brand.WHITE
INK = brand.INK
MUTED = brand.MUTED
LINE = brand.LINE

SOURCE_REGISTER = {
    "FATF": "Financial Action Task Force, International Standards on Combating Money Laundering and the Financing of Terrorism & Proliferation — the FATF Recommendations, especially Recommendations 1, 10, 11, 13, 15, 16, 18, 19, 20, 26 and 40.",
    "BCBS": "Basel Committee on Banking Supervision, guidelines on the sound management of risks related to money laundering and financing of terrorism, including customer due diligence and group-wide AML/CFT governance.",
    "WOLFSBERG": "Wolfsberg Group guidance on correspondent banking, trade finance, sanctions screening, negative news, payment transparency and financial-crime risk management.",
    "UN": "United Nations instruments and sanctions architecture relevant to AML/CFT/CPF, including the Vienna and Palermo Conventions and UN Security Council targeted financial sanctions.",
    "ISO": "ISO 20022 payment-message practice for pacs/camt traffic. UETR and EndToEndId are treated as correlation identifiers, never as proof of final credit.",
    "REGIONAL": "Existing KoreNation regional compliance bibles: South Africa, EU, UK, US, Uganda, Zambia and Netherlands editions under deliverables/*-compliance-bible/2026-09-10 or 2026-09-11.",
    "KORE": "KoreNet repository operating rules, payment-evidence guardrails and owner instructions as represented in AGENTS.md and Scripts/check_no_fabricated_payment_evidence.py.",
}

CHAPTERS = [
    {
        "title": "The sovereign AML mandate",
        "kicker": "Financial-crime control as a condition of sovereignty",
        "lead": "KoreNation treats anti-money-laundering control as a foundational public trust: identity must be known, funds must be explainable, evidence must be authentic, and uncertainty must remain visible until a competent authority resolves it.",
        "steps": ["Know the customer", "Understand the funds", "Monitor the behaviour", "Escalate the exception"],
        "sections": [
            ("Why AML is sovereign infrastructure", "Money laundering converts unlawful proceeds into apparently usable value. Terrorist and proliferation financing move value in the opposite direction: sometimes lawful funds are directed toward unlawful ends. A sovereign-grade platform therefore cannot treat AML as a back-office inconvenience or a onboarding formality. It is a continuous control system protecting citizens, banks, counterparties, public programmes and the platform itself. KoreNation's posture is conservative: a transaction that cannot be evidenced is not upgraded into truth by branding, cryptography, internal status, ceremony or repetition."),
            ("The three prohibitions", "First, no anonymous value movement: every actor must be resolved to a legal person, natural person, authorised mandate or explicitly governed machine identity. Second, no unexplained value: source of funds and source of wealth must be proportionate to risk and amount. Third, no manufactured certainty: internally generated documents, database rows, anchors and dashboards must never be represented as bank-issued confirmation, regulatory approval or legal ownership."),
            ("A global floor, not a single global law", "There is no single world AML statute. The global floor is formed by FATF standards, UN sanctions obligations, Basel supervisory expectations, correspondent-bank due-diligence practice and domestic implementing law. Each jurisdiction then adds its own licensing, reporting, privacy, payments and enforcement regime. KoreNation must therefore operate a global control baseline with jurisdiction-specific overlays before any product, corridor, kingdom programme or banking relationship is activated."),
        ],
        "sources": "FATF, BCBS, UN, WOLFSBERG, KORE",
    },
    {
        "title": "FATF and the risk-based approach",
        "kicker": "Proportionate control, documented judgement",
        "lead": "The FATF framework is not a checklist that excuses mechanical compliance. It requires a documented, risk-based understanding of customers, countries, products, channels and delivery mechanisms.",
        "steps": ["Identify risk", "Assess exposure", "Mitigate proportionately", "Review continuously"],
        "sections": [
            ("Enterprise-wide risk assessment", "The platform must maintain a current financial-crime risk assessment covering customer types, beneficial-ownership complexity, jurisdictions, products, payment rails, cash-like instruments, virtual assets, cross-border corridors, intermediaries, politically exposed persons, non-face-to-face onboarding and unusual transaction velocity. The assessment must distinguish inherent risk from residual risk after controls, and must be approved at the correct governance level."),
            ("Risk appetite is a boundary", "Risk appetite must state which customers, corridors, asset classes, payment types and evidence deficiencies are outside tolerance. A customer or payment that falls outside appetite is not merely a compliance discussion; it is a fail-closed operational condition. Convenience, commercial urgency or the size of the opportunity cannot lawfully convert an unacceptable risk into an acceptable one."),
            ("Proportionality does not mean dilution", "Lower risk may justify simplified controls only where the framework genuinely permits it and the basis is documented. Higher risk requires enhanced due diligence, senior approval, more frequent review, tighter transaction monitoring and clearer evidence of source of funds and source of wealth. At sovereign or institutional scale, the default posture is enhanced, not minimal."),
        ],
        "sources": "FATF, BCBS",
    },
    {
        "title": "Governance and the three lines",
        "kicker": "Accountability before automation",
        "lead": "A durable AML system separates ownership, control and assurance. Automation may accelerate detection, but it never becomes the accountable decision-maker.",
        "steps": ["Business owns risk", "Compliance challenges", "Audit assures", "Board governs"],
        "sections": [
            ("The first line", "Relationship owners, operations, treasury, product teams and onboarding teams own the risk created by their activities. They must collect complete information, understand the customer, record the commercial rationale, maintain evidence and stop processing when mandatory information is missing. Revenue ownership never includes authority to override a control failure."),
            ("The second line", "Compliance and financial-crime risk set policy, approve high-risk relationships, maintain screening and monitoring standards, review escalations, advise on regulatory duties and test whether the first line is operating controls correctly. The second line must have sufficient independence, seniority, access to information and authority to require remediation."),
            ("The third line and the board", "Independent audit tests design and operating effectiveness. The board or sovereign governance council approves risk appetite, receives material breaches, examines systemic control failures and ensures the AML function is not subordinated to commercial pressure. In KoreNation, the same governance rule applies to AI agents: an agent may prepare evidence or recommend action, but may not widen its own authority or self-approve a regulated decision."),
        ],
        "sources": "FATF, BCBS, KORE",
    },
    {
        "title": "Customer due diligence and beneficial ownership",
        "kicker": "Identity is a chain, not a document",
        "lead": "CDD must answer who the customer is, who owns or controls it, who may instruct, what the relationship is for, and whether the evidence is current, authentic and consistent.",
        "steps": ["Identify", "Verify", "Understand control", "Refresh by risk"],
        "sections": [
            ("Natural persons and legal entities", "For individuals, identity evidence, residency, tax or civil identifiers where applicable, sanctions/PEP status and capacity must be established. For entities, the pack includes formation documents, registers, directors, authorised signatories, ownership chart, beneficial owners, regulators, business purpose, expected activity and audited or otherwise reliable financial information where proportionate."),
            ("Beneficial ownership and control", "The controlling mind matters more than the nominal shareholder. Ownership must be traced through holding entities, trusts, foundations, nominees, bearer arrangements and informal control. Where ownership cannot be resolved, the correct conclusion is not to assume innocence or guilt; it is to treat the file as incomplete and keep onboarding or transaction authority closed."),
            ("KoreNation sovereign and kingdom relationships", "Sovereign, royal, kingdom, tribal, customary or public-interest relationships require special care. Titles do not substitute for legal capacity. Mandates must identify the legal entity, competent signatory, beneficial ownership or public-benefit ownership structure, asset ownership, approval authority, sanctions exposure and conflicts. Ceremonial recognition is not a financial mandate."),
        ],
        "sources": "FATF, BCBS, WOLFSBERG, KORE",
    },
    {
        "title": "Sanctions, PEPs and adverse information",
        "kicker": "Screening is necessary; judgement is mandatory",
        "lead": "Sanctions compliance is strict, time-sensitive and jurisdiction-specific. Screening output must be governed, explainable and resolved through a controlled case process.",
        "steps": ["Screen parties", "Match accurately", "Investigate context", "Block or clear with reasons"],
        "sections": [
            ("List scope and jurisdiction", "Relevant lists may include UN, OFAC, EU, UK HMT/OFSI and domestic sanctions lists, depending on the legal entities, currencies, rails, goods, services, counterparties and persons involved. The applicable scope is a legal analysis, not a technical preference. Screening must include customers, beneficial owners, signatories, agents, intermediaries, banks, vessels or assets where relevant, and payment free-text fields."),
            ("PEPs require enhanced treatment", "Politically exposed persons, their family members and close associates are not automatically prohibited customers, but they normally require enhanced due diligence, senior approval, source-of-wealth scrutiny and ongoing review. Domestic, foreign and international-organisation PEP categories must be handled according to applicable law and risk appetite."),
            ("Adverse media is evidence to assess, not a verdict", "Negative news can reveal allegations, inconsistencies or risk signals, but media text is not proof. Cases must capture source, date, allegation, relevance, corroboration, customer response and resolution rationale. A false-positive discard must be as auditable as a true-positive escalation."),
        ],
        "sources": "FATF, UN, WOLFSBERG",
    },
    {
        "title": "Transaction monitoring and escalation",
        "kicker": "Monitor behaviour, not only entries",
        "lead": "A transaction-monitoring system must detect deviations from expected behaviour and preserve a complete, reviewable case narrative from first alert to final disposition.",
        "steps": ["Detect", "Triage", "Investigate", "Report or close"],
        "sections": [
            ("Scenario design", "Scenarios should reflect layering, structuring, rapid pass-through, circular flows, dormant-account activation, mismatch between profile and activity, unusual corridor use, high-risk counterparties, sanctions nexus, shell-like behaviour, cash-equivalent instruments, unusual crypto conversion, split payments, round-tripping and unexplained third-party funding. Thresholds must be tested against data quality and typologies rather than copied blindly."),
            ("Alert quality is a control", "A high-volume alert queue is not proof of strong monitoring. Model governance must measure hit rates, false positives, missed-event risk, data lineage, threshold changes, tuning approvals, back-testing and independent validation. A suppression rule is itself a risk decision and must expire or be reviewed."),
            ("Escalation and reporting discipline", "Only the legally obliged entity can determine whether a suspicious activity or transaction report must be filed. KoreNation's internal case process must preserve facts, chronology, evidence, reasoning and handoff quality without asserting that a statutory filing occurred when it did not. Tipping-off restrictions and confidentiality duties apply according to jurisdiction."),
        ],
        "sources": "FATF, BCBS, WOLFSBERG",
    },
    {
        "title": "Payment transparency and the evidence chain",
        "kicker": "Correlation is not confirmation",
        "lead": "UETR, EndToEndId, instruction references and hashes are necessary correlation tools. They do not, by themselves, prove dispatch, acceptance, settlement, credit, ownership or availability.",
        "steps": ["Bank originates", "Validate schema", "Reconcile identity", "Recognise finality"],
        "sections": [
            ("The evidence hierarchy", "The strongest evidence is bank- or scheme-originated: authenticated camt.053/MT940 statements, camt.054/MT910 credit advice, pacs.002 status, bank confirmation letters and controlled host-to-host or API responses. Internal workflow records, generated PDFs, ledger rows, screenshots, forwarded documents and blockchain anchors are secondary operational evidence. They may preserve context, but they cannot upgrade themselves into bank confirmation."),
            ("ISO 20022 correlation", "EndToEndId is a business correlation reference carried through the payment chain. UETR is the unique end-to-end transaction reference used for cross-border tracking. Both are valuable, but a syntactically valid identifier can exist without value having moved. Recognition of credit requires a bank or scheme status and reconciliation to account evidence."),
            ("Fail-closed missing evidence", "Where original artefacts are missing, status is unknown, pending, rejected or unverified — never settled by inference. Operational teams should retrieve the authentic bank artefact or record the exception. KoreNet's rule is explicit: payment evidence must come from the bank or settlement service, not be manufactured locally."),
        ],
        "sources": "ISO, FATF, KORE",
    },
    {
        "title": "Cross-border and correspondent banking",
        "kicker": "Every corridor inherits multiple legal systems",
        "lead": "Cross-border payments create overlapping obligations across sender, beneficiary, intermediary, currency, clearing system and data-location jurisdictions.",
        "steps": ["Map corridor", "Understand intermediaries", "Control transparency", "Monitor de-risking"],
        "sections": [
            ("Corridor risk assessment", "Each corridor needs a legal and operational map: entities, licences, currencies, banks, intermediaries, payment systems, exchange controls, sanctions touchpoints, privacy constraints, cut-offs, message types, evidence artefacts and exception routes. A route that is technically reachable is not necessarily legally permissible or operationally final."),
            ("Correspondent transparency", "Correspondent banking depends on reliable information about originators, beneficiaries and purpose. Missing, stripped or misleading information can create serious AML and sanctions exposure. Nested relationships, downstream clearing, payable-through arrangements and shell-bank risk require enhanced scrutiny."),
            ("De-risking is not a compliance strategy", "Exiting every difficult customer or jurisdiction can exclude legitimate people and public-purpose programmes. The correct posture is neither indiscriminate exit nor indiscriminate inclusion. It is a documented ability to understand, price, mitigate, monitor and, where necessary, decline risk honestly."),
        ],
        "sources": "FATF, WOLFSBERG, BCBS",
    },
    {
        "title": "Virtual assets and digital value",
        "kicker": "New rails, old duties",
        "lead": "Digital assets do not repeal identity, sanctions, provenance, market-integrity or reporting duties. They add address, chain, custody, mixer, bridge and smart-contract risk.",
        "steps": ["Identify wallet control", "Assess provenance", "Apply travel rule", "Monitor bridges"],
        "sections": [
            ("Custody and control", "The compliance question is not only whose name appears in an account, but who controls the private keys, who can sign, whether custody is omnibus or segregated, what recovery arrangements exist and how smart-contract or protocol risk can change control. A wallet address is an identifier, not legal ownership."),
            ("Provenance and exposure", "Chain analytics can indicate exposure to mixers, darknet markets, ransomware, sanctioned addresses or high-risk services, but risk scores are not infallible. Cases must document provider, version, evidence, attribution confidence and human review. Bridges and wrapped assets require analysis across both sides of the transfer."),
            ("Travel rule and VASP diligence", "Virtual-asset transfers may carry originator and beneficiary information obligations through domestic travel-rule implementations. Counterparty VASP due diligence, licensing status, sanctions exposure and data-transfer reliability must be assessed before value moves. A technically successful blockchain transaction is not regulatory completion."),
        ],
        "sources": "FATF, WOLFSBERG",
    },
    {
        "title": "Fraud, bribery, corruption and tax crime",
        "kicker": "AML sits inside the wider financial-crime perimeter",
        "lead": "Money laundering is usually the downstream symptom of another crime. A credible programme must understand the predicate offences most relevant to its customers and corridors.",
        "steps": ["Identify predicate risk", "Test incentives", "Control intermediaries", "Escalate conflicts"],
        "sections": [
            ("Fraud and misrepresentation", "False invoices, impersonation, account takeover, procurement manipulation, loan fraud, investment fraud and document forgery can all introduce criminal proceeds. Document-authenticity controls, bank-origin evidence, callback procedures and independent verification are therefore AML controls as well as fraud controls."),
            ("Bribery and corruption", "Public procurement, politically connected beneficiaries, agents, consultants, success fees, charitable donations and sovereign or kingdom relationships can create bribery risk. Controls must cover gifts, hospitality, conflicts, intermediary approvals, beneficial ownership, contract purpose and payment destination. A charitable or development label does not sanitise an improper payment."),
            ("Tax crime and aggressive structuring", "Tax evasion can be a predicate offence. Complex ownership, unexplained offshore layering, circular funding, false transfer pricing or missing commercial rationale should trigger tax-crime risk review. Legal tax planning and criminal evasion must not be blurred; unresolved uncertainty belongs in enhanced review."),
        ],
        "sources": "FATF, UN, WOLFSBERG",
    },
    {
        "title": "Data privacy and evidence sharing",
        "kicker": "Transparency with lawful restraint",
        "lead": "AML requires rich data, but privacy and bank-confidentiality laws still govern collection, minimisation, retention, cross-border transfer and disclosure.",
        "steps": ["Collect lawfully", "Minimise access", "Protect evidence", "Disclose by authority"],
        "sections": [
            ("Privacy is not a loophole", "Data-protection law does not generally erase AML obligations, but neither does AML justify unlimited collection. The control design must identify the lawful basis, purpose, retention period, access role, transfer mechanism and security measure for each evidence class. Special-category, biometric, beneficial-ownership and politically exposed data require heightened care."),
            ("Cross-border evidence movement", "Group-wide AML programmes need consistent information sharing, yet local privacy, secrecy and data-localisation rules may restrict transfers. The platform must distinguish operational metadata, personal data, bank evidence, suspicious-case material and regulatory reporting. Where transfer is restricted, use local processing, anonymisation, masking or controlled summaries rather than informal copying."),
            ("Evidential integrity", "Original artefacts must be preserved unmodified, with hashes, timestamps, source metadata and access logs. Redacted working copies can support collaboration, but must never replace the original. A document generated for presentation must state that it is Kore-authored and must not imitate a bank-issued record."),
        ],
        "sources": "FATF, REGIONAL, KORE",
    },
    {
        "title": "AI, models and autonomous agents",
        "kicker": "Automation may recommend; accountability remains human and governed",
        "lead": "AI can improve detection and triage, but uncontrolled automation creates explainability, bias, privacy, hallucination and authority-expansion risk.",
        "steps": ["Govern data", "Validate models", "Bound agents", "Review decisions"],
        "sections": [
            ("Model-risk management", "Screening and monitoring models must have owners, versions, training-data lineage, validation, performance metrics, bias assessment, drift monitoring, explainability and rollback. Threshold changes are controlled changes. A model that cannot be explained sufficiently for the decision it influences belongs in advisory mode, not autonomous decisioning."),
            ("Agent authority boundaries", "AI agents may assemble evidence, compare records, detect anomalies, propose remediation and draft communications. They must not self-approve regulated decisions, widen tool grants, alter governance, manufacture evidence or move money without the explicit owner-gated authority path. Every agent action requires identity, scope, correlation, audit and fail-closed behaviour when governance is unavailable."),
            ("Human review that is real", "A rubber-stamp queue is not meaningful human review. Reviewers need enough context, time, authority and independence to disagree with the model. Overrides must be reasoned and auditable. High-impact outcomes — blocking, exiting, reporting, clearing a sanctions match — require appropriate human or institutional accountability."),
        ],
        "sources": "KORE, FATF, BCBS",
    },
    {
        "title": "KoreNation control architecture",
        "kicker": "Observability without fabrication",
        "lead": "KoreNet/KoreNation's compliance architecture is strongest when it separates observation, evidence, approval and execution — and refuses to fill gaps with synthetic certainty.",
        "steps": ["Read-only visibility", "Immutable audit", "Human approval", "Bank-side truth"],
        "sections": [
            ("Observability layer", "The platform may ingest statements, payment statuses, reconciliation data, corridor health and exception events into a unified operational picture. This visibility is valuable only when source classes are explicit. A dashboard must label whether a fact is bank-originated, operator-entered, internally generated, unverified, pending or contradicted."),
            ("Evidence and audit", "Every material action needs correlation ID, actor identity, authority reference, input hash, output hash, timestamp and immutable event emission. Errors route through controlled channels. Reconciliation mismatch, stale liquidity, missing acknowledgement, absent statement lineage or unsupported finality must raise visible exceptions rather than being silently smoothed over."),
            ("Execution boundary", "KoreNation documentation, dashboards and agents do not themselves create bank postings, legal ownership, regulatory approval or customer availability. State-changing operations require the applicable authority path, evidence and human/governance approval. Anything less is preparation or observation, never execution."),
        ],
        "sources": "KORE, ISO",
    },
    {
        "title": "Regional overlays and the compliance atlas",
        "kicker": "One global floor, many sovereign implementations",
        "lead": "KoreNation already maintains jurisdiction-specific compliance bibles. The global edition is the umbrella; it does not replace local legal analysis or regulator-facing advice.",
        "steps": ["Global baseline", "Local statute", "Bank policy", "Corridor approval"],
        "sections": [
            ("Existing regional editions", "The current library includes South Africa, European Union, United Kingdom, United States, Uganda, Zambia and Netherlands banking-compliance bibles. Those editions carry the local statutory detail and should be consulted before jurisdiction-specific onboarding, product design or regulator engagement. This global bible provides the shared doctrine and control language."),
            ("How to use an overlay", "Before activation, a corridor owner must map the global control to local law: who is the obliged entity, what licence or registration is needed, which regulator receives reports, what retention period applies, what data may leave the jurisdiction, what payment-system rules apply, and which bank or scheme policy is stricter than statute."),
            ("No licence by narrative", "Words such as sovereign, reserve, treasury, vault, passport or kingdom do not create statutory status. If a proposed activity is banking, deposit-taking, money transmission, investment advice, custody, insurance, securities dealing, payment initiation, e-money issuance or virtual-asset service provision, the relevant licensing analysis must be completed before the activity is offered."),
        ],
        "sources": "REGIONAL, FATF",
    },
    {
        "title": "Operational playbooks",
        "kicker": "When the exception arrives, the doctrine becomes procedure",
        "lead": "A credible AML operating model is measured at the moment of uncertainty: missing evidence, a sanctions hit, a large unusual transfer, a contradictory statement or a high-pressure executive demand.",
        "steps": ["Stop the line", "Preserve facts", "Assign owner", "Resolve transparently"],
        "sections": [
            ("Missing bank evidence", "Stop reliance. Record exactly what is missing, what internal status exists, who claims the payment occurred, which identifiers are known, and which bank channel can produce authentic evidence. Do not create replacement proof. Escalate retrieval through the bank, scheme or authorised operator and keep the payment unverified until evidence arrives."),
            ("Potential sanctions match", "Freeze the affected workflow according to policy and law, preserve the match evidence, compare identifiers, assess jurisdiction and ownership/control, involve compliance, and document whether the match is false, true or unresolved. Do not tip off improperly, do not clear merely because the transaction is urgent, and do not implement a block without the required legal basis."),
            ("Unusual high-value transfer", "Validate the mandate, account ownership, source of funds, commercial rationale, beneficiary, corridor, split-payment pattern and approval chain. Confirm whether the amount, value date and end-to-end references reconcile across instruction, acknowledgement and account evidence. Senior commercial pressure is a risk factor to record, not a reason to shorten the control path."),
        ],
        "sources": "KORE, FATF, WOLFSBERG",
    },
    {
        "title": "Board checklist and sovereign doctrine",
        "kicker": "What leadership must be able to answer",
        "lead": "The board does not need to operate every control, but it must be able to prove that the control system is designed, resourced, challenged and corrected.",
        "steps": ["Approve appetite", "Resource control", "Review breaches", "Correct systemically"],
        "sections": [
            ("Ten board questions", "Which activities are outside risk appetite? What high-risk customers or corridors are active? What evidence classes are relied on? How many high-value transfers remain unverified? Which sanctions or AML systems are overdue for tuning? What regulatory obligations are unresolved? Which AI agents can influence decisions? Where can a single person override controls? What incidents repeated this quarter? What remediation is late?"),
            ("The KoreNation doctrine", "Truth before velocity. Evidence before recognition. Bank confirmation before bank truth. Human accountability before automation. Local legality before global rollout. Privacy with transparency. Sovereign presentation without sovereign pretence. A failed control remains visible until corrected."),
            ("The standard for this Bible", "This coffee-table edition is a governance and design reference. It is not legal advice, a regulatory opinion, a licensing determination, a customer-risk decision, a bank communication or evidence that any specific transaction occurred. Use it to frame the correct review, not to bypass it."),
        ],
        "sources": "KORE, FATF, BCBS",
    },
]

CONTROL_MATRIX = [
    ("CDD / beneficial ownership", "Customer, mandate, ownership, signatory, purpose", "Onboarding closed when ownership or capacity is unresolved"),
    ("Sanctions / PEP", "Parties, banks, jurisdictions, free text, ownership/control", "Case-managed resolution; unresolved true matches stay blocked"),
    ("Payment evidence", "UETR, EndToEndId, amount, account, status, bank artefact", "Internal documents never substitute for bank-issued evidence"),
    ("Monitoring", "Behavioural deviation, typology, corridor, velocity, provenance", "Alert is a question; closure or report requires reasoned case"),
    ("AI / agents", "Model authority, data lineage, human review, audit", "No self-approval, no permission expansion, no fabricated certainty"),
    ("Privacy / records", "Lawful basis, minimisation, retention, transfer, integrity", "Original evidence preserved; working copies labelled and redacted"),
]

EVIDENCE_ROWS = [
    ("1 / Bank or scheme originated", "camt.053/054, pacs.002, MT940/910, authenticated API or bank letter", "Primary operational evidence; preserve original and hash"),
    ("2 / Independently corroborated", "Counterparty confirmation, regulator extract, audited source, independent register", "Supports review; does not replace the bank artefact"),
    ("3 / Internally generated", "Ledger row, dashboard, generated PDF, case note, event log or anchor", "Operational context only; never represented as external proof"),
    ("4 / Unverified or missing", "Absent artefact, broken lineage, contradictory status or stale evidence", "Fail closed; transaction remains unverified until resolved"),
]

REGIONAL_ROWS = [
    ("South Africa", "FICA, Banks Act, SARB exchange control, FSCA/FAIS, PASA/NPS, POPIA", "SOUTH_AFRICA_BANKING_COMPLIANCE_BIBLE.pdf"),
    ("European Union", "CRD/CRR, PSD2, AMLD/AMLA, MiCA, GDPR, MiFID II, SEPA, EMIR", "EU_BANKING_COMPLIANCE_BIBLE.pdf"),
    ("United Kingdom", "UK AML regime, FCA/PRA, Payment Services, MLRs, sanctions and financial-crime framework", "UK_BANKING_COMPLIANCE_BIBLE.pdf"),
    ("United States", "BSA/FinCEN, OFAC, state/federal money-transmission and banking perimeter", "US_BANKING_COMPLIANCE_BIBLE.pdf"),
    ("Uganda", "Ugandan AML/CFT, central-bank, payment and banking regulatory framework", "UGANDA_BANKING_COMPLIANCE_BIBLE.pdf"),
    ("Zambia", "Zambian AML/CFT, central-bank, payment and banking regulatory framework", "ZAMBIA_BANKING_COMPLIANCE_BIBLE.pdf"),
    ("Netherlands", "Wwft, Dutch/EU supervision, payments, sanctions and prudential perimeter", "NETHERLANDS_BANKING_COMPLIANCE_BIBLE.pdf"),
]

PRINCIPLE_PANELS = [
    ("01", "TRUTH BEFORE VELOCITY", "An urgent payment is still an unverified payment until authentic evidence supports recognition."),
    ("02", "IDENTITY BEFORE VALUE", "No sovereign title, institution name or ceremonial mandate replaces legal capacity and beneficial-ownership analysis."),
    ("03", "EVIDENCE BEFORE RECOGNITION", "A database row, generated PDF, internal anchor or dashboard status is not bank confirmation."),
    ("04", "LOCAL LAW BEFORE GLOBAL SCALE", "The global AML baseline must be localised before a corridor, product or programme goes live."),
]


class AMLDocTemplate(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == "H1":
            text = flowable.getPlainText()
            key = "h1-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, 0, 0)
            self.notify("TOCEntry", (0, text, self.page, key))


class DarkStatement(object):
    pass


def esc(text):
    return html.escape(text, quote=False)


def ptext(text):
    return esc(text).replace("\n", "<br/>")


def para(text, style):
    return Paragraph(ptext(text), style)


def card_row(labels):
    cells = []
    for index, label in enumerate(labels, 1):
        cells.append(Paragraph('<font color="#cda349">%02d</font><br/><font color="#fffdf8"><b>%s</b></font>' % (index, esc(label)), CARD_STYLE))
    table = Table([cells], colWidths=[(PAGE_W - 2 * MARGIN - 18) / 4] * 4, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), FOREST),
        ("BACKGROUND", (1, 0), (1, 0), FOREST_DEEP),
        ("BACKGROUND", (2, 0), (2, 0), FOREST),
        ("BACKGROUND", (3, 0), (3, 0), FOREST_DEEP),
        ("BOX", (0, 0), (-1, -1), 0, FOREST),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    return table


class StatementPanel(Table):
    def __init__(self, number, title, body, width):
        data = [[
            Paragraph('<font color="#cda349" size="32">%s</font>' % number, PANEL_NUMBER),
            Paragraph('<font color="#cda349"><b>%s</b></font><br/><br/><font color="#fffdf8">%s</font>' % (esc(title), esc(body)), PANEL_TEXT),
        ]]
        Table.__init__(self, data, colWidths=[95, width - 95], rowHeights=[150])
        self.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), FOREST_DEEP),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 18),
            ("RIGHTPADDING", (0, 0), (-1, -1), 18),
            ("LINEBELOW", (0, 0), (-1, -1), 3, GOLD),
        ]))


def principle_grid(width):
    def cell(item):
        number, title, body = item
        return Paragraph(
            '<font color="#cda349" size="25"><b>%s</b></font><br/>'
            '<font color="#cda349" size="10"><b>%s</b></font><br/><br/>'
            '<font color="#fffdf8" size="10.5">%s</font>' % (number, esc(title), esc(body)),
            PANEL_TEXT,
        )

    cells = [cell(item) for item in PRINCIPLE_PANELS]
    table = Table([[cells[0], cells[1]], [cells[2], cells[3]]], colWidths=[width / 2.0] * 2, rowHeights=[190, 190])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), FOREST_DEEP),
        ("BACKGROUND", (1, 0), (1, 0), FOREST),
        ("BACKGROUND", (0, 1), (0, 1), FOREST),
        ("BACKGROUND", (1, 1), (1, 1), FOREST_DEEP),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 24),
        ("RIGHTPADDING", (0, 0), (-1, -1), 24),
        ("TOPPADDING", (0, 0), (-1, -1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
        ("INNERGRID", (0, 0), (-1, -1), 0.8, GOLD),
        ("BOX", (0, 0), (-1, -1), 1.2, GOLD),
    ]))
    return table


def draw_cover(canv, doc):
    canv.saveState()
    canv.setFillColor(FOREST_DEEP)
    canv.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    # Architectural background: solid tonal geometry, no transparent overlay state.
    canv.setFillColor(FOREST)
    canv.circle(PAGE_W * 0.88, PAGE_H * 0.86, PAGE_W * 0.34, fill=1, stroke=0)
    canv.setStrokeColor(colors.HexColor("#0a241f"))
    canv.setLineWidth(0.65)
    for x in range(-120, int(PAGE_W) + 120, 86):
        canv.line(x, 0, x + PAGE_H * 0.42, PAGE_H)

    # Double sovereign frame.
    canv.setStrokeColor(GOLD)
    canv.setLineWidth(1.7)
    canv.rect(26, 26, PAGE_W - 52, PAGE_H - 52, fill=0, stroke=1)
    canv.setLineWidth(0.55)
    canv.rect(34, 34, PAGE_W - 68, PAGE_H - 68, fill=0, stroke=1)

    if CREST.exists():
        canv.drawImage(ImageReader(str(CREST)), PAGE_W - 258, PAGE_H - 276, 198, 198, mask="auto")

    canv.setFillColor(GOLD)
    canv.setFont(brand.SANS_B, 10)
    canv.drawString(58, PAGE_H - 86, "KORENATION SOVEREIGN EDITION")
    canv.setStrokeColor(GOLD)
    canv.setLineWidth(1.4)
    canv.line(58, PAGE_H - 99, 250, PAGE_H - 99)

    canv.setFillColor(WHITE)
    canv.setFont(brand.SERIF_B, 43)
    canv.drawString(58, PAGE_H - 255, "GLOBAL AML &")
    canv.drawString(58, PAGE_H - 304, "COMPLIANCE")
    canv.drawString(58, PAGE_H - 353, "BIBLE")
    canv.setFillColor(GOLD)
    canv.setFont(brand.SERIF_I, 14)
    canv.drawString(62, PAGE_H - 402, "Coffee-table edition / financial-crime doctrine,")
    canv.drawString(62, PAGE_H - 423, "evidence discipline and control architecture")

    canv.setStrokeColor(COPPER)
    canv.setLineWidth(1.0)
    canv.line(58, 166, PAGE_W - 58, 166)
    canv.setFillColor(PAPER)
    canv.setFont(brand.SANS_B, 8.6)
    canv.drawString(58, 140, "CONFIDENTIAL / DISCUSSION DRAFT / 11 DECEMBER 2026")
    canv.setFont(brand.SANS, 8.2)
    canv.drawString(58, 122, "NOT LEGAL ADVICE / NOT A LICENCE, CLEARANCE, BANK CONFIRMATION OR REGULATORY FILING")
    canv.setFillColor(GOLD)
    canv.setFont(brand.SANS_B, 8.2)
    canv.drawRightString(PAGE_W - 58, 140, "16 CHAPTERS / CONTROL ATLAS / SOURCE REGISTER")
    canv.restoreState()


def draw_body(canv, doc):
    canv.saveState()
    canv.setFillColor(FOREST_DEEP)
    canv.rect(0, PAGE_H - 38, PAGE_W, 38, fill=1, stroke=0)
    if CREST.exists():
        canv.drawImage(ImageReader(str(CREST)), 14, PAGE_H - 33, 25, 25, mask="auto")
    canv.setFillColor(WHITE)
    canv.setFont(brand.SERIF_B, 12)
    canv.drawString(48, PAGE_H - 25, "KoreNation")
    canv.setFont(brand.SANS_B, 7)
    canv.drawRightString(PAGE_W - 18, PAGE_H - 25, "GLOBAL AML & COMPLIANCE BIBLE / SOVEREIGN EDITION")
    canv.setStrokeColor(GOLD)
    canv.setLineWidth(0.8)
    canv.line(18, 34, PAGE_W - 18, 34)
    canv.setFillColor(MUTED)
    canv.setFont(brand.SANS, 7)
    canv.drawString(18, 21, "CONFIDENTIAL / DISCUSSION DRAFT / NOT LEGAL ADVICE / NO LICENCE OR BANK-TRUTH CLAIM")
    canv.drawRightString(PAGE_W - 18, 21, str(canv.getPageNumber()))
    canv.restoreState()


def table_style(header=True):
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.3, LINE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PAPER]),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]
    if header:
        style.insert(0, ("BACKGROUND", (0, 0), (-1, 0), FOREST))
    return TableStyle(style)


def md_escape(text):
    return text.replace("|", "\\|")


def build_markdown():
    lines = [
        "# KoreNation Global AML & Compliance Bible",
        "",
        "**Sovereign coffee-table edition / 11 December 2026**",
        "",
        "> Confidential discussion draft. Not legal advice. Not a licence, clearance, bank confirmation, regulatory filing or transaction evidence.",
        "",
    ]
    for chapter in CHAPTERS:
        lines.extend(["## " + chapter["title"], "", "*" + chapter["lead"] + "*", ""])
        for heading, body in chapter["sections"]:
            lines.extend(["### " + heading, "", body, ""])
        lines.extend(["**Source basis:** " + chapter["sources"], ""])
    lines.extend(["## Source register", ""])
    for key, value in SOURCE_REGISTER.items():
        lines.extend(["### " + key, "", value, ""])
    MD_PATH.write_text("\n".join(lines), encoding="utf-8")


def build_story(ss):
    story = [Spacer(1, 1), NextPageTemplate("Body"), PageBreak()]
    story.append(para("Orientation", ss["H1"]))
    story.append(para("This edition condenses the global AML doctrine into a sovereign coffee-table reference for KoreNation leadership, engineers, operators, compliance reviewers and institutional counterparties. It is deliberately explicit about what it is not: not legal advice, not a licence analysis for any one jurisdiction, not a bank-issued document, and not transaction evidence.", ss["Lead"]))
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("TOCLevel1", fontName=brand.SERIF, fontSize=11, leading=18, leftIndent=8, textColor=FOREST_DEEP)]
    story.append(toc)
    story.append(PageBreak())

    story.append(para("Four sovereign principles", ss["H1"]))
    story.append(para("These four tests govern every payment, onboarding decision, corridor activation, automated workflow and evidence pack. If any test fails, the correct state is visible uncertainty — not synthetic completion.", ss["Lead"]))
    story.append(Spacer(1, 8))
    story.append(principle_grid(PAGE_W - 2 * MARGIN))
    story.append(PageBreak())

    story.append(para("The KoreNation control stack", ss["H1"]))
    story.append(para("The control stack converts global AML doctrine into operational boundaries. Each control has a defined evidence input and a defined failure posture.", ss["Lead"]))
    matrix = [[Paragraph("<b>Control</b>", ss["TableHead"]), Paragraph("<b>Evidence question</b>", ss["TableHead"]), Paragraph("<b>Fail-closed rule</b>", ss["TableHead"])]]
    for row in CONTROL_MATRIX:
        matrix.append([para(row[0], ss["TableCell"]), para(row[1], ss["TableCell"]), para(row[2], ss["TableCell"])])
    t = Table(matrix, colWidths=[47 * mm, 77 * mm, 76 * mm], repeatRows=1)
    t.setStyle(table_style())
    story.append(t)
    story.append(Spacer(1, 16))
    story.append(para("Evidence hierarchy", ss["H2"]))
    hierarchy = [[Paragraph("<b>Class</b>", ss["TableHead"]), Paragraph("<b>Examples</b>", ss["TableHead"]), Paragraph("<b>Operational weight</b>", ss["TableHead"])]]
    for row in EVIDENCE_ROWS:
        hierarchy.append([para(row[0], ss["TableCell"]), para(row[1], ss["TableCell"]), para(row[2], ss["TableCell"])])
    ht = Table(hierarchy, colWidths=[50 * mm, 88 * mm, 62 * mm], repeatRows=1)
    ht.setStyle(table_style())
    story.append(ht)
    story.append(PageBreak())

    for index, chapter in enumerate(CHAPTERS, 1):
        story.append(para(chapter["title"], ss["H1"]))
        story.append(para(chapter["kicker"].upper(), ss["Eyebrow"]))
        story.append(para(chapter["lead"], ss["Lead"]))
        story.append(card_row(chapter["steps"]))
        story.append(Spacer(1, 13))
        for heading, body in chapter["sections"]:
            story.append(KeepTogether([para(heading, ss["H2"]), para(body, ss["Body"])]))
        story.append(Spacer(1, 12))
        story.append(para("Source basis: " + chapter["sources"] + " — see source register. Discussion draft; obtain jurisdiction-specific advice before acting.", ss["Source"]))
        story.append(PageBreak())

    story.append(para("Regional compliance atlas", ss["H1"]))
    story.append(para("The following editions carry the jurisdiction-specific detail. They must be read with local counsel and the relevant bank or regulator-facing compliance function before onboarding, product activation or regulatory representation.", ss["Lead"]))
    rows = [[Paragraph("<b>Jurisdiction / region</b>", ss["TableHead"]), Paragraph("<b>Primary perimeter examples</b>", ss["TableHead"]), Paragraph("<b>Existing KoreNation edition</b>", ss["TableHead"])]]
    for row in REGIONAL_ROWS:
        rows.append([para(row[0], ss["TableCell"]), para(row[1], ss["TableCell"]), para(row[2], ss["TableCell"])])
    rt = Table(rows, colWidths=[37 * mm, 92 * mm, 71 * mm], repeatRows=1)
    rt.setStyle(table_style())
    story.append(rt)
    story.append(PageBreak())

    story.append(para("Source register", ss["H1"]))
    story.append(para("Sources are cited at framework level. This document is not a substitute for the current official text, regulator guidance, local counsel or bank policy.", ss["Lead"]))
    for key, value in SOURCE_REGISTER.items():
        story.append(KeepTogether([para(key, ss["H3"]), para(value, ss["Body"])]))
    story.append(PageBreak())

    story.append(para("Closing seal", ss["H1"]))
    story.append(Spacer(1, 38))
    if SEAL_ART.exists():
        img = Image(str(SEAL_ART), width=178, height=167)
        img.hAlign = "CENTER"
        story.append(img)
    story.append(Spacer(1, 28))
    story.append(HRFlowable(width="56%", thickness=1.1, color=GOLD, hAlign="CENTER", spaceBefore=2, spaceAfter=18))
    closing_quote = ParagraphStyle("ClosingQuote", parent=ss["Lead"], alignment=TA_CENTER, fontSize=15.5, leading=22, textColor=FOREST_DEEP)
    closing_small = ParagraphStyle("ClosingSmall", parent=ss["Body"], alignment=TA_CENTER, fontSize=10.2, leading=15)
    story.append(para("Truth before velocity. Evidence before recognition.\nIdentity before value. Local legality before global scale.", closing_quote))
    story.append(Spacer(1, 16))
    story.append(para("KoreNation / Kore Collective — confidential discussion draft, 11 December 2026.\nThis document does not execute, evidence or approve any financial transaction.", closing_small))
    return story


def validate_pdf(path):
    with fitz.open(str(path)) as doc:
        text = "\n".join(page.get_text() for page in doc)
        required = [
            "GLOBAL AML",
            "Truth before velocity",
            "EndToEndId",
            "not legal advice",
            "bank confirmation",
            "Source register",
        ]
        missing = [item for item in required if item.lower() not in text.lower()]
        return {
            "pages": len(doc),
            "missing_required_text": missing,
            "metadata_title": doc.metadata.get("title", ""),
        }


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    fonts = brand.register_fonts()
    ss = brand.stylesheet(scale=0.92)

    global CARD_STYLE, PANEL_NUMBER, PANEL_TEXT
    CARD_STYLE = ParagraphStyle("Card", fontName=brand.SANS_B, fontSize=9.2, leading=13, textColor=WHITE)
    PANEL_NUMBER = ParagraphStyle("PanelNumber", fontName=brand.SERIF_B, fontSize=30, leading=34, textColor=GOLD)
    PANEL_TEXT = ParagraphStyle("PanelText", fontName=brand.SERIF, fontSize=12.5, leading=18, textColor=WHITE)

    frame_cover = Frame(0, 0, PAGE_W, PAGE_H, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="cover")
    frame_body = Frame(MARGIN, 44, PAGE_W - 2 * MARGIN, PAGE_H - 92, id="body")
    doc = AMLDocTemplate(
        str(PDF_PATH),
        pagesize=(PAGE_W, PAGE_H),
        title="KoreNation Global AML & Compliance Bible",
        author="KoreNation / Kore Collective — discussion draft",
        subject="Global AML, compliance, governance and evidence-control doctrine",
    )
    doc.addPageTemplates([
        PageTemplate(id="Cover", frames=[frame_cover], onPage=draw_cover),
        PageTemplate(id="Body", frames=[frame_body], onPage=draw_body),
    ])
    story = build_story(ss)
    doc.multiBuild(story)
    build_markdown()

    validation = validate_pdf(PDF_PATH)
    if validation["missing_required_text"]:
        raise RuntimeError("PDF validation missing text: %s" % validation["missing_required_text"])
    if validation["pages"] < 18:
        raise RuntimeError("PDF validation failed: too few pages")

    manifest = {
        "eventType": "korenation_global_aml_compliance_bible.local_build",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "status": "COMPLETE DISCUSSION DRAFT / NOT LEGAL ADVICE / NO LICENCE OR BANK-TRUTH CLAIM",
        "title": "KoreNation Global AML & Compliance Bible",
        "edition": "Sovereign coffee-table edition",
        "date": "2026-12-11",
        "chapters": len(CHAPTERS),
        "sourceRegister": SOURCE_REGISTER,
        "outputs": {
            PDF_PATH.name: {"path": str(PDF_PATH), "sha256": sha256(PDF_PATH), "bytes": PDF_PATH.stat().st_size},
            MD_PATH.name: {"path": str(MD_PATH), "sha256": sha256(MD_PATH), "bytes": MD_PATH.stat().st_size},
        },
        "validation": validation,
        "fonts": fonts,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"pdf": str(PDF_PATH), "markdown": str(MD_PATH), "manifest": str(MANIFEST_PATH), "validation": validation}, indent=2))


if __name__ == "__main__":
    build()
