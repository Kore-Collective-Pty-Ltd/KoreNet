#!/usr/bin/env python3
"""Generate the AFRA Global programme directory structure and governance files.

Idempotent and reproducible: re-running rewrites every generated file from the
domain table below. Substantive programme documents (white paper, constitution,
atlases and so on) are NOT generated here - this builds the governance skeleton
they land into.

Usage:
    python AFRA_GLOBAL/_tooling/generate_structure.py [--check]

--check verifies the tree matches the table without writing (for CI).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHARTER = "00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md"
GENERATED = date.today().isoformat()
VERSION = "1.0.0"

# KoreNation palette - sourced from AFRA.Module/wwwroot/css/site.css, not invented.
PALETTE = {
    "ink": "#16201c",
    "forest": "#163f34",
    "forest-deep": "#0c2c25",
    "copper": "#b85c38",
    "gold": "#cda349",
    "paper": "#f4f1e9",
    "paper-deep": "#e9e4d8",
    "white": "#fffdf8",
    "muted": "#66716b",
    "line": "#cfc9bc",
}


@dataclass
class Domain:
    num: str
    slug: str
    title: str
    mission: str
    in_scope: list[str]
    out_scope: list[str]
    deliverables: list[str]
    upstream: list[str]
    downstream: list[str]
    owner: str
    assurance: str
    articles: list[str]
    quality: list[str]
    milestones: list[tuple[str, str]]
    risks: list[tuple[str, str]] = field(default_factory=list)

    @property
    def dirname(self) -> str:
        return f"{self.num}_{self.slug}"


def D(*a, **kw) -> Domain:
    return Domain(*a, **kw)


# --------------------------------------------------------------------------
# Domain table - the single source for the generated tree.
# --------------------------------------------------------------------------

DOMAINS: list[Domain] = [
    D(
        "00", "Programme_Governance", "Programme Governance",
        "Hold the programme's assumptions, decision rights and amendment process in one "
        "place, so no downstream document has to invent them.",
        ["Charter of Assumptions", "Decision rights and delegated authority",
         "Amendment and version control", "Master indexes and registers",
         "Evidence classification standard", "Programme-level escalation"],
        ["Domain delivery", "Money movement", "Legal opinions (see 31_Legal)"],
        ["CHARTER_OF_ASSUMPTIONS.md", "MASTER_INDEX.md", "MASTER_ROADMAP.md",
         "MASTER_CROSS_REFERENCE.md", "MASTER_GOVERNANCE_MAP.md",
         "MASTER_FINANCIAL_MAP.md", "MASTER_ATLAS_MAP.md", "MASTER_BRAND_MAP.md",
         "MASTER_DOCUMENT_REGISTER.md", "DECISION_LOG.md", "AMENDMENT_PROCEDURE.md"],
        [], ["all"],
        "Programme Owner", "Audit Branch",
        ["All"],
        ["The Charter is amended before, never after, a dependent document asserts a new assumption",
         "Every master register resolves to a file that exists",
         "No generated document contradicts the Charter",
         "Decision log entries carry rationale, not just outcome"],
        [("H1", "Charter ratified by the Owner; Audit Branch constituted"),
         ("H2", "Master registers complete and resolving; decision log operating"),
         ("H3", "Amendment cycle exercised at least once end to end"),
         ("H4", "Independent governance review passed")],
        [("Charter drift", "Downstream documents assert assumptions never added to the Charter"),
         ("Approval theatre", "Approvals recorded without the approver reading the instrument")],
    ),
    D(
        "01", "Founding_Documents", "Founding Documents",
        "Record who constituted this programme, on what authority, and to what end - "
        "in instruments that survive scrutiny.",
        ["Founders' charter and declaration", "Mission and long-horizon vision",
         "Entity foundation documents", "Institutional role statements"],
        ["Operational policy", "Financial modelling", "Marketing narrative"],
        ["FOUNDERS_CHARTER.md", "FOUNDERS_DECLARATION.md", "GLOBAL_MISSION.md",
         "VISION_2050.md", "VISION_2100.md", "KORENATION_MANIFESTO.md",
         "AFRA_FOUNDATION_DOCUMENT.md", "NOMFC_PHILOSOPHY.md",
         "UNITED_AFRICAN_KINGDOM_ROLE.md",
         "KINGDOM_OF_THE_PHILIPPINE_ISLANDS_ROLE.md"],
        ["00"], ["02", "05", "07", "20", "23", "31"],
        "Programme Owner", "The Jurist",
        ["1", "2", "3", "5.2"],
        ["Entity definitions match Charter Article 1 verbatim - no restatement, no drift",
         "Claimed institutional status is labelled as claimed (Charter L1)",
         "No founding document asserts recognition that gaps E1-E3 leave open",
         "Signatories are real, named and have capacity to sign"],
        [("H1", "Founders' charter and declaration executed"),
         ("H2", "Entity foundation documents reconciled to registry extracts"),
         ("H3", "Institutional role statements agreed with each named institution"),
         ("H4", "Founding set legally reviewed and published")],
        [("Unrecognised claims", "Asserting sovereign or regulatory status without instrument (gaps E1-E3)"),
         ("Retrospective drafting", "Documents dated earlier than the decisions they record")],
    ),
    D(
        "02", "Strategy", "Strategy",
        "Turn the founding intent into a sequenced, resourced and testable plan with "
        "explicit choices about what the programme will not do.",
        ["Strategic objectives and horizons", "Prioritisation and sequencing",
         "Capability and operating model", "Partnership strategy",
         "Strategic risk and option analysis"],
        ["Detailed delivery plans (see domain folders)", "Financial modelling", "Brand"],
        ["STRATEGIC_PLAN.md", "OPERATING_MODEL.md", "PRIORITISATION_FRAMEWORK.md",
         "PARTNERSHIP_STRATEGY.md", "STRATEGIC_OPTIONS.md", "THEORY_OF_CHANGE.md"],
        ["00", "01"], ["07", "12", "22", "25", "26"],
        "Programme Director", "Audit Branch",
        ["2", "4", "7"],
        ["Every objective has a measure, a baseline and an owner",
         "Sequencing respects eligibility gates (Article 7) - no country enters on a waiver",
         "Trade-offs are stated explicitly, including what is deprioritised",
         "Theory of change links activity to outcome with stated evidence"],
        [("H1", "Strategic plan approved; theory of change agreed"),
         ("H2", "Operating model staffed; partnership pipeline qualified"),
         ("H3", "First cohort delivered against plan; variance analysed"),
         ("H4", "Strategy refreshed on evidence, not on ambition")],
        [("Scope inflation", "Committing to domains before funding and eligibility are secured"),
         ("Plan-actual divergence", "Reporting against plan rather than actuals (REP-07)")],
    ),
    D(
        "03", "WhitePaper", "White Paper",
        "Set out the programme's full technical and economic argument in one citable "
        "document that a sceptical expert reader can check line by line.",
        ["Full programme argument", "Global context and evidence base",
         "Economic and delivery mechanics", "50 and 100 year framing",
         "Monitoring, performance and risk frameworks"],
        ["Marketing copy", "Investment solicitation (see 07_Prospectus)"],
        ["AFRA_GLOBAL_WHITEPAPER.md", "WHITEPAPER_EVIDENCE_REGISTER.md",
         "WHITEPAPER_PEER_REVIEW.md"],
        ["00", "01", "02"], ["04", "07", "24", "25", "33"],
        "Programme Director", "Research Lead",
        ["3", "4", "6", "8", "9.3"],
        ["Every quantitative claim cites publisher, series and vintage (Article 3.1)",
         "Projections are labelled ASSUMPTION and never presented as outcome",
         "Counter-arguments and failure modes are addressed, not omitted",
         "Peer review by at least one reviewer independent of the programme"],
        [("H1", "Outline and evidence register agreed; sources licensed"),
         ("H2", "Full draft complete with every claim classified"),
         ("H3", "Independent peer review completed and responded to"),
         ("H4", "Published with versioned erratum process")],
        [("Unsourced assertion", "Filling sections with plausible but uncited figures"),
         ("Advocacy drift", "White paper becomes a sales document and loses citability")],
    ),
    D(
        "04", "Bible", "AFRA Bible",
        "Present the programme's principles and narrative in a durable, "
        "publication-quality volume for a general readership.",
        ["Twelve-book narrative volume", "Principles and stewardship doctrine",
         "Illustration and typographic programme", "Print production specification"],
        ["Technical argument (see 03)", "Legal instruments", "Financial claims"],
        ["AFRA_BIBLE.md", "BIBLE_EDITORIAL_STANDARD.md", "BIBLE_PRODUCTION_SPEC.md"],
        ["00", "01", "03"], ["20", "21", "24"],
        "Editorial Director", "Programme Owner",
        ["3", "9.2", "9.3"],
        ["Narrative never asserts a factual claim the White Paper cannot support",
         "Every image is licensed or original, with rights recorded",
         "KoreNation brand system applied per Article 9.2",
         "Reads as a coherent volume, not a compiled anthology"],
        [("H1", "Editorial standard and twelve-book structure agreed"),
         ("H2", "Manuscript complete; fact-check against 03 passed"),
         ("H3", "Design, illustration and rights clearance complete"),
         ("H4", "Print production and distribution")],
        [("Fact drift", "Narrative asserts claims the evidence base does not carry"),
         ("Rights exposure", "Unlicensed imagery in a printed, distributed volume")],
    ),
    D(
        "05", "Constitution", "Global Constitution",
        "Define how the programme is governed, how power is separated and constrained, "
        "and how it can be changed.",
        ["Branch structure and separation of powers", "Regional, country and provincial governance",
         "Voting and citizen representation", "Judicial framework", "Amendment process"],
        ["Day-to-day policy (see 30)", "Legal opinions (see 31)"],
        ["GLOBAL_CONSTITUTION.md", "GOVERNANCE_BRANCHES.md", "VOTING_SYSTEM.md",
         "REPRESENTATION_MODEL.md", "JUDICIAL_FRAMEWORK.md", "AMENDMENT_PROCESS.md"],
        ["00", "01"], ["06", "09", "26", "27", "30", "31"],
        "Programme Owner", "The Jurist",
        ["2.4", "2.5", "5", "10"],
        ["Separation of duties is structural - proposer, approver and executor are distinct",
         "No branch can amend its own powers unilaterally",
         "Constitution operates within national law and says so (S1, S5)",
         "Amendment requires a supermajority and a cooling period"],
        [("H1", "Branch structure and separation of powers ratified"),
         ("H2", "Representation and voting mechanics defined and tested"),
         ("H3", "Judicial framework and appeal routes operating"),
         ("H4", "First constitutional amendment cycle completed")],
        [("Concentration of power", "Delivery and assurance reporting to the same person"),
         ("Jurisdictional overreach", "Constitutional text implying authority over non-participants (S2)")],
    ),
    D(
        "06", "Treaties", "Treaties and Instruments",
        "Provide the executable instruments through which states, provinces and "
        "institutions join the programme.",
        ["Country accession instruments", "Provincial participation agreements",
         "Institutional memoranda", "Ratification and depositary process"],
        ["Unilateral declarations", "Commercial contracts (see 31)"],
        ["TREATY_FRAMEWORK.md", "COUNTRY_ACCESSION_TEMPLATE.md",
         "PROVINCIAL_AGREEMENT_TEMPLATE.md", "INSTITUTIONAL_MOU_TEMPLATE.md",
         "RATIFICATION_PROCEDURE.md", "DEPOSITARY_REGISTER.md"],
        ["00", "05", "31"], ["26", "27", "32"],
        "The Jurist", "Programme Owner",
        ["2.4", "5.2", "7"],
        ["Every instrument is signed by an authority with demonstrated capacity (CE-01)",
         "Governing law and dispute resolution are named in every instrument",
         "No instrument purports to bind a state that has not executed it",
         "Depositary register is complete and reconciles to executed originals"],
        [("H1", "Treaty framework and templates legally reviewed"),
         ("H2", "First country accession executed and deposited"),
         ("H3", "Ratification process exercised; register operating"),
         ("H4", "Multi-country framework in force")],
        [("Capacity failure", "Signature by an official without authority to bind the state"),
         ("Phantom accession", "Treating a letter of intent as an executed instrument")],
    ),
    D(
        "07", "Prospectus", "Prospectus",
        "Present the programme to prospective funders with complete, balanced and "
        "legally compliant disclosure.",
        ["Programme offering description", "Risk disclosure", "Use of funds",
         "Governance and reporting commitments", "Regulatory disclaimers"],
        ["Guaranteed returns", "Any securities offering without counsel sign-off"],
        ["PROSPECTUS.md", "RISK_DISCLOSURE.md", "USE_OF_FUNDS.md",
         "OFFERING_RESTRICTIONS.md", "SUBSCRIPTION_PROCEDURE.md"],
        ["00", "02", "03", "08"], ["25", "24", "31", "32"],
        "Finance Director", "The Jurist",
        ["2.4", "3", "4.1", "4.2", "8", "App B"],
        ["No return is promised, projected as certain, or implied by illustration",
         "Risk disclosure is as prominent as opportunity description (REP-06)",
         "Offering restrictions by jurisdiction are stated and enforced",
         "Counsel sign-off recorded before any external distribution"],
        [("H1", "Counsel-reviewed offering structure and restrictions agreed"),
         ("H2", "Prospectus drafted with full risk disclosure"),
         ("H3", "Regulatory filing or exemption confirmed per jurisdiction"),
         ("H4", "Distribution under controlled, logged access")],
        [("Unregistered offering", "Distributing to jurisdictions where the offer is not permitted"),
         ("Implied guarantee", "Illustrations that a reader will read as a promised return")],
    ),
    D(
        "08", "Financial_Models", "Financial Models",
        "Model the programme's economics honestly - including the scenarios in which "
        "it does not work.",
        ["Global and regional models", "Country, provincial, city, district, community templates",
         "Endowment model and stress tests", "Scenario and sensitivity analysis",
         "Model governance and version control"],
        ["Accounting records", "Actual reporting (see 29)", "Investment execution"],
        ["GLOBAL_MODEL.md", "AFRICA_MODEL.md", "ASIA_MODEL.md", "EUROPE_MODEL.md",
         "AMERICAS_MODEL.md", "OCEANIA_MODEL.md", "MIDDLE_EAST_MODEL.md",
         "COUNTRY_MODEL_TEMPLATE.md", "PROVINCIAL_MODEL_TEMPLATE.md",
         "CITY_MODEL_TEMPLATE.md", "DISTRICT_MODEL_TEMPLATE.md",
         "COMMUNITY_MODEL_TEMPLATE.md", "BENJII_GLOBAL_ENDOWMENT.md",
         "MODEL_GOVERNANCE.md", "STRESS_TEST_LIBRARY.md"],
        ["00", "02", "34"], ["07", "12", "25", "26", "27", "35"],
        "Finance Director", "Audit Branch",
        ["3", "4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7", "8"],
        ["No model runs on an invented return - INV-01 must be set (Article 4.2)",
         "Every input traces to a parameter ID; no hard-coded numbers",
         "Downside and failure scenarios modelled with equal rigour to base case",
         "Exact decimal arithmetic for money; never floating point (CUR-04)",
         "Distribution never modelled from corpus or from new contributions (UBI-01/02)"],
        [("H1", "Model governance and parameter registers populated with sourced inputs"),
         ("H2", "Global and regional models built and independently rebuilt"),
         ("H3", "Stress and sensitivity library complete; break-points identified"),
         ("H4", "Models reconciled to actuals each period")],
        [("Invented inputs", "Modelling on assumed returns or population before sourcing (E6)"),
         ("Corpus encroachment", "Models that quietly fund distributions from capital"),
         ("Single-scenario bias", "Presenting only the case in which the programme succeeds")],
    ),
    D(
        "09", "Governance", "Operational Governance",
        "Run the programme's decision-making machinery - committees, delegated "
        "authority, minutes and escalation.",
        ["Committee structure and terms of reference", "Delegated authority matrix",
         "Meeting cadence, minutes and follow-up", "Conflict of interest register",
         "Escalation and intervention"],
        ["Constitutional design (see 05)", "Regulatory compliance (see 32)"],
        ["COMMITTEE_STRUCTURE.md", "DELEGATED_AUTHORITY_MATRIX.md",
         "CONFLICT_OF_INTEREST_REGISTER.md", "MEETING_STANDARD.md",
         "ESCALATION_PROCEDURE.md", "BOARD_CALENDAR.md"],
        ["00", "05"], ["25", "29", "30", "32", "35"],
        "Company Secretary", "Audit Branch",
        ["2.5", "5", "8", "10"],
        ["Every decision above a threshold is minuted with rationale and dissent",
         "Delegated authority is value-banded and enforced by RBAC, not by trust",
         "Maker-checker separation holds for every financial approval",
         "Conflicts are declared before discussion, not after decision"],
        [("H1", "Committees constituted with terms of reference and quorum"),
         ("H2", "Delegated authority matrix enforced in systems"),
         ("H3", "Full minute and follow-up cycle operating"),
         ("H4", "Independent governance effectiveness review")],
        [("Authority bypass", "Decisions taken outside the matrix and regularised later"),
         ("Undeclared conflict", "Related-party decisions without declaration (ACC-06)")],
    ),
    D(
        "10", "Healthcare", "Healthcare",
        "Fund and coordinate lawful, licensed healthcare for eligible participants - "
        "without practising medicine.",
        ["Service design and coverage", "Provider contracting and credentialling",
         "Clinical governance and safeguarding", "Health data protection",
         "Outcome measurement"],
        ["Clinical practice by the programme", "Unapproved treatments or devices",
         "Health claims without evidence"],
        ["HEALTHCARE_STRATEGY.md", "SERVICE_MODEL.md", "PROVIDER_STANDARD.md",
         "CLINICAL_GOVERNANCE.md", "HEALTH_DATA_POLICY.md", "OUTCOME_FRAMEWORK.md"],
        ["00", "02", "05"], ["24", "26", "27", "32", "35"],
        "Health Director", "Clinical Governance Committee",
        ["3", "6.2", "7", "8.2"],
        ["Every practitioner holds current national registration, verified not asserted (HLTH-01)",
         "No treatment or protocol promoted without regulatory approval in that jurisdiction",
         "Adverse events reported to the national regulator and Audit Branch",
         "No health outcome published without cited evidence (HLTH-06)",
         "Care free at the point of delivery (HLTH-07)"],
        [("H1", "Clinical governance framework and safeguarding in place"),
         ("H2", "Providers contracted and credentials verified"),
         ("H3", "First cohort served; outcomes measured and published"),
         ("H4", "Independent clinical audit passed")],
        [("Unlicensed practice", "Programme staff delivering care outside their registration"),
         ("Unevidenced claims", "Publishing outcome claims the data does not support"),
         ("Data breach", "Health data handled outside national health-data law")],
    ),
    D(
        "11", "Education", "Education",
        "Fund accredited, safeguarded education aligned to each host country's "
        "national curriculum.",
        ["Curriculum alignment and accreditation", "Teaching staff registration",
         "Safeguarding", "Learner data protection", "Outcome measurement"],
        ["Unaccredited qualifications", "Curricula that displace national requirements"],
        ["EDUCATION_STRATEGY.md", "CURRICULUM_ALIGNMENT.md", "ACCREDITATION_POLICY.md",
         "SAFEGUARDING_POLICY.md", "LEARNER_DATA_POLICY.md", "OUTCOME_FRAMEWORK.md"],
        ["00", "02", "05"], ["24", "26", "27", "32", "35"],
        "Education Director", "Safeguarding Committee",
        ["3", "6.3", "7", "8.2"],
        ["Safeguarding policy, vetting and reporting lines in place before any child enrols (EDU-04)",
         "Nothing is called a qualification unless a recognised body accredits it (EDU-02)",
         "Teaching staff hold jurisdiction-required registration, verified",
         "Outcomes published including where they are poor (EDU-07)"],
        [("H1", "Safeguarding and accreditation frameworks in place"),
         ("H2", "Curriculum alignment agreed with national authority"),
         ("H3", "First cohort taught; outcomes measured and published"),
         ("H4", "Independent education audit passed")],
        [("Safeguarding failure", "Enrolment before vetting and reporting lines exist"),
         ("Unrecognised credentials", "Issuing qualifications with no accreditation standing")],
    ),
    D(
        "12", "Economic_Development", "Economic Development",
        "Build local economic capacity - enterprise, employment and income - alongside "
        "direct support, so support is not the only outcome.",
        ["Enterprise and SME development", "Employment and skills pathways",
         "Local procurement and supply chains", "Income support integration (UBI)",
         "Market and value-chain analysis"],
        ["Deposit-taking or lending without licence", "Currency issuance",
         "Recruitment-linked reward schemes"],
        ["ECONOMIC_DEVELOPMENT_STRATEGY.md", "ENTERPRISE_PROGRAMME.md",
         "EMPLOYMENT_PATHWAYS.md", "LOCAL_PROCUREMENT_POLICY.md",
         "UBI_IMPLEMENTATION.md", "VALUE_CHAIN_ANALYSIS.md"],
        ["00", "02", "08"], ["15", "16", "26", "27", "35"],
        "Economic Development Director", "Audit Branch",
        ["3", "5.1", "6.1", "7", "8.2"],
        ["UBI paid only from yield; reduces or pauses rather than touching corpus (UBI-01/02)",
         "No participant pays to receive a benefit and none is rewarded for recruiting (P3, P4)",
         "Every payment carries a correlation ID and reconciles end to end (UBI-07)",
         "No lending or deposit-taking without the licence that requires (S6)"],
        [("H1", "UBI design sustainability-tested for the committed horizon (UBI-08)"),
         ("H2", "Payment rails and reconciliation proven in a pilot cohort"),
         ("H3", "Enterprise and employment pathways operating with measured outcomes"),
         ("H4", "Independent economic evaluation published")],
        [("Ponzi mechanics", "Funding distributions from capital or later contributions (UBI-02)"),
         ("Unlicensed financial activity", "Drifting into lending, deposits or FX without licence"),
         ("Dependency", "Support without a pathway out of it")],
    ),
    D(
        "13", "Infrastructure", "Infrastructure",
        "Deliver physical infrastructure lawfully, safely and with lifecycle cost "
        "funded at the point of build.",
        ["Infrastructure planning and prioritisation", "Procurement and contractor standards",
         "Environmental and social impact assessment", "Construction safety",
         "Asset register and lifecycle funding"],
        ["Construction outside national code", "Land acquisition without clear title"],
        ["INFRASTRUCTURE_STRATEGY.md", "PROJECT_STANDARD.md", "PROCUREMENT_POLICY.md",
         "ESIA_STANDARD.md", "ASSET_REGISTER_STANDARD.md", "LIFECYCLE_FUNDING.md"],
        ["00", "02", "08"], ["14", "15", "17", "26", "27"],
        "Infrastructure Director", "Audit Branch",
        ["3", "6.4", "7", "8.2"],
        ["National building code and planning law complied with, evidenced by permit",
         "ESIA completed before ground is broken (HOUS-06)",
         "Lifecycle and maintenance cost funded at build, not deferred (HOUS-07)",
         "Land title clear and lawfully acquired; no disputed occupation (HOUS-02)"],
        [("H1", "Project and procurement standards approved; ESIA process in place"),
         ("H2", "First project permitted, contracted and safely delivered"),
         ("H3", "Asset register operating with lifecycle funding provisioned"),
         ("H4", "Independent technical audit passed")],
        [("Deferred maintenance", "Building assets with no funded maintenance path"),
         ("Land dispute", "Acquiring or occupying land with contested title"),
         ("Safety failure", "Construction without enforced site safety regime")],
    ),
    D(
        "14", "Housing", "Housing",
        "Provide safe, legal, habitable housing with enforceable tenure and no "
        "involuntary displacement.",
        ["Housing design and standards", "Land and title", "Tenure and occupancy terms",
         "Habitability certification", "Resettlement policy"],
        ["Involuntary displacement", "Occupation of disputed land", "Informal tenure"],
        ["HOUSING_STRATEGY.md", "DESIGN_STANDARD.md", "LAND_AND_TITLE_POLICY.md",
         "TENURE_FRAMEWORK.md", "HABITABILITY_STANDARD.md", "RESETTLEMENT_POLICY.md"],
        ["00", "02", "13"], ["26", "27", "31", "35"],
        "Housing Director", "Audit Branch",
        ["3", "6.4", "7"],
        ["Tenure written, in the occupant's language, and legally enforceable (HOUS-04)",
         "Water, sanitation, power and structural safety certified before occupation (HOUS-05)",
         "No involuntary displacement; resettlement consented and compensated (HOUS-03)",
         "Clear title evidenced by registry extract, not by assertion (HOUS-02)"],
        [("H1", "Design, tenure and habitability standards approved"),
         ("H2", "Land secured with registered title; first units permitted"),
         ("H3", "First units occupied under enforceable tenure"),
         ("H4", "Independent housing quality and tenure audit passed")],
        [("Insecure tenure", "Occupants housed without enforceable legal rights"),
         ("Habitability failure", "Occupation before services and safety are certified")],
    ),
    D(
        "15", "Agriculture", "Agriculture and Food Security",
        "Improve food security through lawful, sustainable agricultural development "
        "that strengthens local systems rather than replacing them.",
        ["Food security assessment", "Smallholder and cooperative support",
         "Inputs, seed and biosecurity compliance", "Water and land use",
         "Post-harvest, storage and market access"],
        ["Unapproved seed, agrochemical or GMO introduction", "Land consolidation by displacement"],
        ["FOOD_SECURITY_STRATEGY.md", "SMALLHOLDER_PROGRAMME.md",
         "INPUTS_AND_BIOSECURITY_POLICY.md", "WATER_AND_LAND_USE.md",
         "MARKET_ACCESS.md", "NUTRITION_OUTCOMES.md"],
        ["00", "02", "13", "17"], ["12", "26", "27", "35"],
        "Agriculture Director", "Audit Branch",
        ["3", "5.2", "7", "8.2"],
        ["Seed, agrochemical and biosecurity rules of the host country complied with",
         "Water abstraction lawful and within permitted allocation",
         "No displacement of smallholders to consolidate land (HOUS-03 by analogy)",
         "Nutrition and yield outcomes measured against a stated baseline"],
        [("H1", "Food security baseline assessed from national survey data"),
         ("H2", "Smallholder programme operating within biosecurity rules"),
         ("H3", "Post-harvest and market access measurably improved"),
         ("H4", "Independent agricultural and nutrition evaluation")],
        [("Biosecurity breach", "Introducing unapproved seed or inputs across a border"),
         ("Water over-abstraction", "Irrigation beyond lawful allocation"),
         ("Market distortion", "Subsidised supply undercutting local producers")],
    ),
    D(
        "16", "Digital_Transformation", "Digital Transformation",
        "Provide the digital rails the programme runs on - identity, payments, "
        "connectivity and services - securely and inclusively.",
        ["Digital identity and inclusion", "Payment and reconciliation rails",
         "Connectivity and device access", "Service digitisation",
         "Security and resilience"],
        ["Biometric collection beyond minimum necessary", "Vendor lock-in without exit",
         "Payment execution outside licensed rails"],
        ["DIGITAL_STRATEGY.md", "DIGITAL_IDENTITY.md", "PAYMENT_RAILS.md",
         "CONNECTIVITY_PROGRAMME.md", "SECURITY_STANDARD.md", "DIGITAL_INCLUSION.md"],
        ["00", "02", "28", "34"], ["12", "29", "32", "35"],
        "Chief Technology Officer", "Security and Audit",
        ["3", "5.1", "5.2", "6.1"],
        ["Identity data collected on a minimum-necessary basis and never sold (P5)",
         "Data residency follows national law; no export without lawful basis (S4)",
         "Payments run on licensed, regulated rails with end-to-end reconciliation",
         "Security controls fail closed where state is unknown (RISK-07)",
         "Digital access is never a precondition of receiving a benefit"],
        [("H1", "Identity, security and data-residency architecture approved"),
         ("H2", "Payment rails proven with reconciliation in pilot"),
         ("H3", "Services digitised with non-digital fallback maintained"),
         ("H4", "Independent security and privacy audit passed")],
        [("Exclusion by digitisation", "Digital-only access barring the least connected"),
         ("Data sovereignty breach", "Participant data leaving the jurisdiction unlawfully"),
         ("Unlicensed payments", "Moving participant funds outside regulated rails")],
    ),
    D(
        "17", "Climate", "Climate and Environment",
        "Ensure programme activity is environmentally sound, climate-resilient and "
        "honestly accounted.",
        ["Environmental policy and safeguards", "Climate risk and resilience",
         "Emissions accounting", "Biodiversity and land stewardship",
         "Environmental compliance"],
        ["Carbon credit issuance or trading without accreditation",
         "Offset claims without verified retirement"],
        ["CLIMATE_STRATEGY.md", "ENVIRONMENTAL_POLICY.md", "CLIMATE_RISK_ASSESSMENT.md",
         "EMISSIONS_ACCOUNTING.md", "BIODIVERSITY_STANDARD.md",
         "ENVIRONMENTAL_COMPLIANCE.md"],
        ["00", "02", "13", "15"], ["26", "27", "32", "35"],
        "Sustainability Director", "Audit Branch",
        ["3", "4.8", "7"],
        ["Emissions reported under a named recognised protocol with stated boundary",
         "No net-zero or carbon-neutral claim without independently verified retirement",
         "Climate risk assessed per site before capital is committed",
         "Environmental permits held and evidenced before activity begins"],
        [("H1", "Environmental policy and safeguards approved"),
         ("H2", "Emissions baseline measured under a named protocol"),
         ("H3", "Climate risk assessed across the active portfolio"),
         ("H4", "Independent environmental assurance obtained")],
        [("Greenwashing", "Publishing unverified neutrality or offset claims (App B)"),
         ("Permit failure", "Activity commencing before environmental consent")],
    ),
    D(
        "18", "Atlas", "Atlas",
        "Hold the programme's geographic and statistical picture of the world - "
        "sourced, licensed, and honest about what is missing.",
        ["Global and continental atlases", "Country, region and province structures",
         "Population, economic and development indicators", "Map and data standards",
         "Source licensing register"],
        ["Unlicensed datasets", "Interpolated or back-filled indicators",
         "Any implication of programme jurisdiction over territory"],
        ["GLOBAL_ATLAS.md", "AFRICA_ATLAS.md", "ASIA_ATLAS.md", "EUROPE_ATLAS.md",
         "AMERICAS_ATLAS.md", "OCEANIA_ATLAS.md", "MIDDLE_EAST_ATLAS.md",
         "ATLAS_DATA_STANDARD.md", "SOURCE_LICENCE_REGISTER.md"],
        ["00", "19", "34"], ["08", "24", "26", "27", "35"],
        "Data Director", "Research Lead",
        ["3", "4.3", "4.4", "9.1"],
        ["Every figure cites publisher, series identifier and vintage (ATL-02)",
         "Missing data is shown as missing, never rendered as zero (ATL-08)",
         "Disputed boundaries shown as disputed; programme takes no position (ATL-04)",
         "No indicator interpolated across countries without a labelled method (ATL-07)",
         "Every dataset licensed for the use made of it (ATL-01)"],
        [("H1", "Data standard approved; source licences negotiated (closes gap E6)"),
         ("H2", "Africa and Asia atlases built from licensed sources"),
         ("H3", "All seven atlases complete with coverage gaps declared"),
         ("H4", "Refresh cycle operating on publisher vintages")],
        [("Fabricated indicators", "Populating atlases from recall rather than licensed data"),
         ("Boundary claim", "Silently resolving a disputed border"),
         ("Licence breach", "Publishing data beyond the terms it was licensed under")],
    ),
    D(
        "19", "GIS", "Geographic Information Systems",
        "Provide the spatial data infrastructure, projections and cartographic "
        "standards the Atlas and delivery domains depend on.",
        ["Spatial data infrastructure", "Coordinate reference systems and projections",
         "Boundary sources and versioning", "Cartographic standards",
         "Geospatial tooling and pipelines"],
        ["Cartographic assertion of territorial claims", "Unlicensed basemaps"],
        ["GIS_ARCHITECTURE.md", "CRS_STANDARD.md", "BOUNDARY_SOURCE_POLICY.md",
         "CARTOGRAPHIC_STANDARD.md", "GEOSPATIAL_PIPELINE.md"],
        ["00", "34"], ["18", "26", "27", "35"],
        "Data Director", "Research Lead",
        ["3", "9.1"],
        ["WGS 84 (EPSG:4326) unless a national grid is required and declared (ATL-06)",
         "One declared authoritative boundary source, named on every map (ATL-03)",
         "Boundary versions are pinned and reproducible",
         "Basemaps licensed with attribution rendered as the licence requires"],
        [("H1", "CRS and cartographic standards approved; boundary source selected"),
         ("H2", "Pipeline producing reproducible, versioned map outputs"),
         ("H3", "Full coverage for active countries and provinces"),
         ("H4", "Spatial data quality review passed")],
        [("Projection error", "Mixed CRS producing misaligned or misleading maps"),
         ("Attribution breach", "Basemaps used without required attribution")],
    ),
    D(
        "20", "Brand", "Brand System",
        "Define and protect the KoreNation-led visual and verbal identity used across "
        "AFRA Global.",
        ["KoreNation, AFRA, Benjii and NOMFC brand guides", "Colour, typography, iconography",
         "Logo usage and protection", "Document, web, print and media standards",
         "Accessibility"],
        ["Third-party marks without written permission", "Marks implying endorsement"],
        ["KORENATION_BRAND_GUIDE.md", "AFRA_BRAND_GUIDE.md", "BENJII_BRAND_GUIDE.md",
         "NOMFC_BRAND_GUIDE.md", "BRAND_ARCHITECTURE.md", "ACCESSIBILITY_STANDARD.md",
         "TEMPLATE_LIBRARY.md"],
        ["00", "01"], ["04", "21", "22", "23", "24", "25", "35"],
        "Brand Director", "Programme Owner",
        ["3", "9.2", "9.3"],
        ["KoreNation palette is the programme system, sourced from the live AFRA surface",
         "No third-party mark used without written permission (BR-04)",
         "Brand never implies endorsement or recognition that does not exist (BR-06)",
         "Contrast meets WCAG 2.2 AA minimum (BR-05)",
         "Institutional marks used only within Article 2.4 limits (BR-03)"],
        [("H1", "Brand architecture and KoreNation guide approved"),
         ("H2", "All four guides published with template library"),
         ("H3", "Applied across launch, deck and document estate"),
         ("H4", "Trademark protection filed in operating jurisdictions")],
        [("Trademark infringement", "Bank, regulator or government logos used without permission"),
         ("Implied endorsement", "Visual adjacency suggesting a relationship that does not exist")],
    ),
    D(
        "21", "Media", "Media",
        "Manage the programme's public communication accurately, consistently and "
        "with a correction process.",
        ["Media policy and spokespeople", "Press relations", "Editorial fact-check",
         "Social and digital channels", "Corrections and right of reply"],
        ["Claims not supported by cited evidence", "Anonymous or unattributed briefing"],
        ["MEDIA_POLICY.md", "SPOKESPERSON_PROTOCOL.md", "FACT_CHECK_STANDARD.md",
         "CHANNEL_STANDARD.md", "CORRECTIONS_POLICY.md", "CRISIS_COMMUNICATIONS.md"],
        ["00", "20", "22"], ["23", "25", "32"],
        "Communications Director", "The Jurist",
        ["3", "9.2", "App B"],
        ["Every external claim passes the Article 3.4 hallucination check before release",
         "Prohibited assertions (Appendix B) are blocked at fact-check, not after publication",
         "Corrections issued promptly and with the prominence of the original",
         "Only designated spokespeople speak for the programme"],
        [("H1", "Media policy, fact-check and corrections process approved"),
         ("H2", "Spokespeople trained; crisis protocol rehearsed"),
         ("H3", "Launch communications delivered without a material correction"),
         ("H4", "Independent communications compliance review")],
        [("Misrepresentation", "Publishing a prohibited assertion externally (App B)"),
         ("Uncontrolled comment", "Unauthorised staff speaking for the programme")],
    ),
    D(
        "22", "Launch", "Launch",
        "Sequence the programme's public launch so that nothing is announced before "
        "it is true.",
        ["Launch plan and sequencing", "Readiness gates", "Press and media briefing",
         "FAQ and objection handling", "Film and documentary production"],
        ["Announcing capability that is not operational",
         "Launching into a country before eligibility gates pass"],
        ["GLOBAL_LAUNCH_PLAN.md", "LAUNCH_READINESS_GATES.md", "MEDIA_BRIEFING.md",
         "PRESS_RELEASE.md", "FAQ.md", "VIDEO_SCRIPT.md", "DOCUMENTARY_SCRIPT.md"],
        ["00", "02", "20", "21"], ["23", "24", "25", "26"],
        "Programme Director", "Programme Owner",
        ["3", "7", "9.2", "App B"],
        ["No launch claim describes a capability that is not operational on launch day",
         "Country launch requires all eight CE-01..08 gates passed - no waivers",
         "FAQ answers the hardest questions, including the evidence gaps (E1-E6)",
         "Every launch asset fact-checked against the Charter before release"],
        [("H1", "Readiness gates defined with objective pass criteria"),
         ("H2", "Launch assets drafted and fact-checked"),
         ("H3", "Gate review passed; launch executed"),
         ("H4", "Post-launch review with corrections issued as needed")],
        [("Premature launch", "Announcing before gates pass, then retrofitting reality"),
         ("Overclaim", "Launch narrative outrunning what is actually built")],
    ),
    D(
        "23", "Speeches", "Speeches",
        "Provide accurate, delivered-ready speeches that never assert more than the "
        "evidence base carries.",
        ["Founder, executive and investor speeches", "Government and diplomatic addresses",
         "Regional launch addresses", "Speech fact-check and approval"],
        ["Unverified claims", "Commitments the programme has not approved"],
        ["FOUNDER_SPEECH.md", "CEO_SPEECH.md", "INVESTOR_SPEECH.md",
         "GOVERNMENT_SPEECH.md", "AFRICA_LAUNCH_SPEECH.md", "ASIA_LAUNCH_SPEECH.md",
         "GLOBAL_LAUNCH_SPEECH.md", "SPEECH_APPROVAL_STANDARD.md"],
        ["00", "01", "20", "21", "22"], ["24", "25"],
        "Communications Director", "The Jurist",
        ["3", "App B"],
        ["Every factual line traceable to a cited source before delivery",
         "No speech commits the programme to anything not already approved",
         "Investor speeches carry the same restrictions as the Prospectus (Article 7 scope)",
         "Delivered text archived as the record of what was actually said"],
        [("H1", "Speech approval standard agreed with counsel"),
         ("H2", "Core speech set drafted and fact-checked"),
         ("H3", "Delivered at launch; delivered text archived"),
         ("H4", "Speech library maintained against Charter amendments")],
        [("Unapproved commitment", "A speaker promising what governance has not approved"),
         ("Investor misstatement", "Return language in a speech that the Prospectus forbids")],
    ),
    D(
        "24", "Presentations", "Presentations",
        "Provide decks with speaker notes that carry the argument accurately in the "
        "room and on the page.",
        ["Launch, investor and government decks", "Domain decks",
         "Speaker notes", "Deck template and brand application", "Deck fact-check"],
        ["Charts without axis labels or sources", "Illustrative figures presented as actuals"],
        ["GLOBAL_LAUNCH_DECK.md", "INVESTOR_DECK.md", "GOVERNMENT_DECK.md",
         "HEALTHCARE_DECK.md", "EDUCATION_DECK.md", "ATLAS_DECK.md",
         "BRAND_DECK.md", "ENDOWMENT_DECK.md", "DECK_STANDARD.md"],
        ["00", "03", "08", "18", "20"], ["22", "25", "26"],
        "Communications Director", "Finance Director",
        ["3", "4", "9.2", "9.3", "App B"],
        ["Every slide has speaker notes; the deck is not the argument on its own",
         "Every chart states source, series and vintage on the slide",
         "Illustrative figures are labelled ASSUMPTION on the face of the slide",
         "Investor decks carry Prospectus restrictions and counsel sign-off"],
        [("H1", "Deck standard and brand template approved"),
         ("H2", "Core deck set built with speaker notes"),
         ("H3", "Fact-check and counsel review passed"),
         ("H4", "Decks maintained in step with Charter amendments")],
        [("Chartjunk deception", "Truncated axes or unlabelled scales overstating results"),
         ("Illustration as fact", "Placeholder figures surviving into an external deck")],
    ),
    D(
        "25", "Investor_Relations", "Investor Relations",
        "Maintain honest, complete and timely communication with funders - including "
        "when the news is bad.",
        ["Funder reporting", "Capital calls and distributions", "Investor queries",
         "Disclosure and material events", "Investor register"],
        ["Selective disclosure", "Performance claims without audited support"],
        ["IR_POLICY.md", "REPORTING_CALENDAR.md", "DISCLOSURE_STANDARD.md",
         "INVESTOR_REGISTER.md", "CAPITAL_CALL_PROCEDURE.md",
         "MATERIAL_EVENT_PROCEDURE.md"],
        ["00", "07", "08", "09"], ["29", "32", "35"],
        "Finance Director", "Audit Branch",
        ["3", "4.1", "4.6", "4.8", "8", "App B"],
        ["Adverse results reported with the same prominence as positive ones (REP-06)",
         "No performance figure published without audit or an explicit unaudited label",
         "All funders receive the same material information at the same time",
         "Pledges are never aggregated with received funds (Article 4.1 rule)"],
        [("H1", "IR policy, disclosure standard and register established"),
         ("H2", "First reporting cycle delivered on calendar"),
         ("H3", "Material event procedure exercised"),
         ("H4", "Audited annual report issued to funders")],
        [("Selective disclosure", "Material information to some funders and not others"),
         ("Unaudited performance", "Publishing returns without audit or clear labelling")],
    ),
    D(
        "26", "Country_Proposals", "Country Proposals",
        "Produce country-specific proposals that pass every eligibility gate before "
        "they are presented.",
        ["Country assessment against CE-01..08", "Country proposal documents",
         "Government engagement", "In-country delivery design", "Country risk assessment"],
        ["Proposals to ineligible countries", "Commitments before funding is secured"],
        ["COUNTRY_PROPOSAL_TEMPLATE.md", "COUNTRY_ELIGIBILITY_ASSESSMENT.md",
         "GOVERNMENT_ENGAGEMENT_PROTOCOL.md", "COUNTRY_RISK_STANDARD.md",
         "COUNTRY_PIPELINE.md"],
        ["00", "02", "06", "08", "18"], ["27", "31", "32"],
        "Regional Directors", "The Jurist",
        ["3", "5.2", "7.1", "8.2"],
        ["All eight CE gates evidenced before a proposal is presented - none waived",
         "CE-03 (sanctions) and CE-04 (lawful transmission) are absolute",
         "Country data sourced from national statistics, never estimated (POP-01)",
         "No commitment made that is not funded for its full horizon (SUS-01)"],
        [("H1", "Eligibility assessment method and pipeline established"),
         ("H2", "First country assessed and cleared on all eight gates"),
         ("H3", "Proposal presented and accession instrument executed"),
         ("H4", "Multi-country pipeline operating with consistent assessment")],
        [("Waived gate", "Entering a country on a partial assessment"),
         ("Sanctions exposure", "Activity in a jurisdiction where it is prohibited (CE-03)"),
         ("Unfunded commitment", "Promising delivery without secured funding")],
    ),
    D(
        "27", "Provincial_Models", "Provincial Models",
        "Take the programme to province and district level with data and delivery "
        "capacity that actually reach there.",
        ["Provincial eligibility assessment", "Provincial delivery models",
         "Sub-national partner contracting", "Local baseline data",
         "Provincial monitoring"],
        ["Provinces in ineligible countries", "Provinces without sourced baseline data"],
        ["PROVINCIAL_MODEL_TEMPLATE.md", "PROVINCIAL_ELIGIBILITY_ASSESSMENT.md",
         "DELIVERY_PARTNER_STANDARD.md", "LOCAL_BASELINE_STANDARD.md",
         "PROVINCIAL_MONITORING.md"],
        ["00", "18", "19", "26"], ["10", "11", "12", "14", "35"],
        "Regional Directors", "Audit Branch",
        ["3", "4.4", "7.2", "8.2"],
        ["PE-01..07 all evidenced; parent country eligible first",
         "Provincial baseline data sourced and licensed before design (PE-03, POP-02)",
         "Payment and reconciliation rails proven to reach the province (PE-05)",
         "Funding secured for the full committed horizon before enrolment (PE-07)"],
        [("H1", "Provincial assessment method and partner standard approved"),
         ("H2", "First province assessed, partnered and baselined"),
         ("H3", "Delivery operating with independent verification"),
         ("H4", "Model replicated across provinces with consistent quality")],
        [("Data vacuum", "Designing for a province with no sourced baseline"),
         ("Partner failure", "Delivery partners without accountability or capacity"),
         ("Last-mile gap", "Rails that reach the capital but not the province")],
    ),
    D(
        "28", "AI", "AI Operating System",
        "Define the agent, orchestration and decision architecture that runs the "
        "programme - within the fleet's existing governance, not beside it.",
        ["Benjii Prime and Benjii Mass specifications", "Agent architecture",
         "Knowledge graph and memory", "Workflow, decision and automation engines",
         "Compliance, risk and performance engines", "Data platform"],
        ["Autonomous financial execution", "Self-amending governance",
         "Agent authority beyond its manifest"],
        ["BENJII_PRIME.md", "BENJII_MASS.md", "AGENT_ARCHITECTURE.md",
         "KNOWLEDGE_GRAPH.md", "WORKFLOW_ENGINE.md", "DECISION_ENGINE.md",
         "AUTOMATION_ENGINE.md", "DATA_PLATFORM.md", "COMPLIANCE_ENGINE.md",
         "RISK_ENGINE.md", "PERFORMANCE_ENGINE.md"],
        ["00", "34"], ["16", "29", "32", "35"],
        "Chief Technology Officer", "Programme Owner",
        ["1.4", "1.5", "1.6", "2.5", "3"],
        ["Agent authority text matches AGENTS.md exactly - this domain documents, never amends",
         "No agent executes an irreversible action without confirmation phrase plus PNR preflight",
         "Benjii Mass observes and advises; it does not decide or arm",
         "Every agent action is LICK-signed, correlation-tagged, auditable and revokable",
         "An agent that cannot resolve its governance fails closed and reports it"],
        [("H1", "Agent architecture documented against the live fleet manifests"),
         ("H2", "Decision, workflow and compliance engines specified and traced"),
         ("H3", "Engines operating in shadow mode with full audit"),
         ("H4", "Independent AI governance review passed")],
        [("Governance drift", "Documentation diverging from the binding agent manifests"),
         ("Ungated automation", "Automation reaching an irreversible action without the gate"),
         ("Self-amendment", "An agent modifying its own authority (forbidden)")],
    ),
    D(
        "29", "Operations", "Operations",
        "Run the programme day to day - people, process, service delivery and "
        "incident response.",
        ["Operating procedures", "Service levels and performance", "Incident management",
         "Workforce and safeguarding", "Business continuity"],
        ["Strategy setting", "Financial approval outside the delegated matrix"],
        ["OPERATIONS_MANUAL.md", "SERVICE_LEVELS.md", "INCIDENT_MANAGEMENT.md",
         "WORKFORCE_POLICY.md", "BUSINESS_CONTINUITY.md", "SUPPLIER_MANAGEMENT.md"],
        ["00", "02", "09"], ["10", "11", "12", "13", "14", "15", "35"],
        "Chief Operating Officer", "Audit Branch",
        ["2.5", "3", "4.8", "6"],
        ["Every operational figure reported traces to a source system, not a spreadsheet",
         "Incidents are reported, not absorbed; severity is assessed against a published scale",
         "Maker-checker separation enforced in every financial process",
         "Continuity plans are tested, not merely written"],
        [("H1", "Operations manual and service levels approved"),
         ("H2", "Incident management and continuity tested"),
         ("H3", "Full operating cycle delivered with variance reporting"),
         ("H4", "Independent operational audit passed")],
        [("Shadow process", "Work running outside documented, controlled procedure"),
         ("Absorbed incident", "Failures resolved locally and never reported or learned from")],
    ),
    D(
        "30", "Policies", "Policies",
        "Maintain the programme's binding internal policy set, with a single register "
        "and a real review cycle.",
        ["Policy register and lifecycle", "Risk register", "Code of conduct",
         "Whistleblowing and speak-up", "Anti-fraud, anti-bribery and safeguarding"],
        ["Domain procedures (see domain folders)", "Legal opinions (see 31)"],
        ["POLICY_REGISTER.md", "RISK_REGISTER.md", "CODE_OF_CONDUCT.md",
         "WHISTLEBLOWING_POLICY.md", "ANTI_FRAUD_POLICY.md",
         "ANTI_BRIBERY_POLICY.md", "SAFEGUARDING_POLICY.md", "DATA_PROTECTION_POLICY.md"],
        ["00", "05", "09"], ["all"],
        "Company Secretary", "Audit Branch",
        ["3", "4.7", "5.1", "6"],
        ["Every policy has a named owner, an approval date and a review date that is honoured",
         "Whistleblowing route is genuinely independent of line management",
         "Risk register entries carry likelihood, impact, owner and review date (RISK-02/03)",
         "Policies are published to those they bind, in a language they read"],
        [("H1", "Policy register established; core policies approved"),
         ("H2", "Whistleblowing and anti-fraud routes operating independently"),
         ("H3", "Full review cycle completed on schedule"),
         ("H4", "Independent policy compliance review passed")],
        [("Stale policy", "Policies past review date still being relied upon"),
         ("Unreachable route", "Whistleblowing channels that report to the subject of the concern")],
    ),
    D(
        "31", "Legal", "Legal",
        "Provide the legal foundation, instruments and opinions the programme runs on.",
        ["Entity structure and registrations", "Contracts and instruments",
         "Intellectual property", "Litigation and dispute management",
         "Legal opinions under the Quantum-Law gate"],
        ["Regulatory filing (see 32)", "Acting without instruction from the Owner"],
        ["LEGAL_STRUCTURE.md", "ENTITY_REGISTER.md", "CONTRACT_STANDARD.md",
         "IP_POLICY.md", "DISPUTE_MANAGEMENT.md", "LEGAL_OPINION_REGISTER.md"],
        ["00", "01", "05"], ["06", "07", "26", "32"],
        "The Jurist", "Programme Owner",
        ["1", "2.4", "3.5", "5.2", "App B"],
        ["Entity register reconciles to registry extracts, closing gaps E1-E3",
         "No instrument asserts status the programme does not hold (L1, L4)",
         "Legal opinions are advisory and confer no execution authority",
         "Governing law and dispute forum named in every contract"],
        [("H1", "Entity register reconciled; gaps E1-E3 assessed"),
         ("H2", "Contract standards and IP position established"),
         ("H3", "Opinion register operating under the Quantum-Law gate"),
         ("H4", "External legal review of the full instrument set")],
        [("Unrecognised status", "Operating on claimed rather than evidenced legal standing"),
         ("Unregistered entity", "Contracting through an entity with no confirmed registration (E3)")],
    ),
    D(
        "32", "Compliance", "Compliance",
        "Keep the programme lawful and licensed everywhere it operates, and prove it.",
        ["Regulatory mapping by jurisdiction", "Licensing and permissions",
         "AML, CFT, KYC and sanctions", "Data protection compliance",
         "Regulatory reporting and inspection"],
        ["Operating without required licence", "Sanctions-exposed activity"],
        ["COMPLIANCE_FRAMEWORK.md", "REGULATORY_MAP.md", "LICENSING_REGISTER.md",
         "AML_CFT_POLICY.md", "SANCTIONS_POLICY.md", "DATA_PROTECTION_COMPLIANCE.md",
         "REGULATORY_REPORTING.md"],
        ["00", "30", "31"], ["07", "12", "16", "25", "26"],
        "Chief Compliance Officer", "Audit Branch",
        ["2.4", "3", "5.2", "7.1", "App B"],
        ["Screening against sanctions lists before onboarding and continuously after",
         "No activity in a jurisdiction where the required licence is not held (S6, CE-02)",
         "Compliance failures reported to the regulator, not managed internally",
         "The programme never asserts licensed status it does not hold (App B item 1)"],
        [("H1", "Regulatory map complete for target jurisdictions"),
         ("H2", "Licences obtained or exemptions confirmed; AML/CFT operating"),
         ("H3", "First regulatory reporting cycle delivered"),
         ("H4", "Independent compliance audit passed")],
        [("Unlicensed operation", "Activity commencing before permission is held"),
         ("Sanctions breach", "Onboarding or paying a designated party"),
         ("False licensing claim", "Presenting as regulated when not (App B)")],
    ),
    D(
        "33", "Research", "Research",
        "Generate and curate the evidence the programme's claims stand on, and "
        "subject them to independent challenge.",
        ["Evidence base and literature", "Primary research and evaluation",
         "Research ethics", "Peer review and external challenge",
         "Publication and open data"],
        ["Research without ethics approval", "Suppressing unfavourable findings"],
        ["RESEARCH_AGENDA.md", "EVIDENCE_BASE.md", "RESEARCH_ETHICS.md",
         "EVALUATION_STANDARD.md", "PEER_REVIEW_PROCESS.md", "PUBLICATION_POLICY.md"],
        ["00", "34"], ["03", "10", "11", "12", "18", "35"],
        "Research Lead", "Independent Ethics Committee",
        ["3", "4.8"],
        ["Human-subject research has ethics approval and informed consent before it starts",
         "Findings are published whether or not they favour the programme (REP-06)",
         "Evaluation methods are pre-registered where the design allows",
         "Independent reviewers are genuinely independent of programme funding"],
        [("H1", "Research agenda and ethics framework approved"),
         ("H2", "Ethics committee constituted; baseline studies underway"),
         ("H3", "First evaluation published including null or negative findings"),
         ("H4", "External research partnership with independent publication rights")],
        [("Suppressed findings", "Withholding evaluation results that do not favour the programme"),
         ("Ethics breach", "Research on participants without approval and consent")],
    ),
    D(
        "34", "Data", "Data",
        "Govern the programme's data - its sources, licences, quality, protection and "
        "lineage.",
        ["Data governance and ownership", "Source licensing", "Data quality and lineage",
         "Data protection and residency", "Master data and reference standards"],
        ["Unlicensed data use", "Personal data beyond minimum necessary",
         "Cross-border transfer without lawful basis"],
        ["DATA_GOVERNANCE.md", "DATA_CATALOGUE.md", "SOURCE_LICENSING.md",
         "DATA_QUALITY_STANDARD.md", "DATA_LINEAGE.md", "DATA_RESIDENCY_POLICY.md",
         "REFERENCE_DATA_STANDARD.md"],
        ["00"], ["08", "16", "18", "19", "28", "33", "35"],
        "Data Director", "Chief Compliance Officer",
        ["3", "4.3", "4.4", "4.5", "5.1", "9.1"],
        ["Every dataset in the catalogue has a licence, an owner and a retention rule",
         "Lineage traces every published figure back to its source record (REP-03)",
         "Personal data minimised, and never sold (P5)",
         "Residency follows national law; no export without lawful basis (S4)",
         "Missing data is represented as missing throughout the stack (ATL-08)"],
        [("H1", "Data governance, catalogue and licensing register established"),
         ("H2", "Priority datasets licensed and ingested (closes gap E6)"),
         ("H3", "Lineage operating end to end from source to published figure"),
         ("H4", "Independent data protection audit passed")],
        [("Unlicensed use", "Publishing from data the programme has no right to use"),
         ("Broken lineage", "Published figures that cannot be traced to source"),
         ("Residency breach", "Personal data crossing borders without lawful basis")],
    ),
    D(
        "35", "Dashboards", "Dashboards",
        "Show the programme's real state to those accountable for it - including what "
        "is not working.",
        ["Executive and board dashboards", "Domain operational dashboards",
         "Public transparency reporting", "Metric definitions", "Data freshness and quality signals"],
        ["Vanity metrics", "Dashboards fed by manual spreadsheets",
         "Hiding adverse indicators"],
        ["DASHBOARD_ARCHITECTURE.md", "METRIC_DICTIONARY.md", "EXECUTIVE_DASHBOARD.md",
         "PUBLIC_TRANSPARENCY_DASHBOARD.md", "DATA_FRESHNESS_STANDARD.md"],
        ["00", "34", "35"], ["09", "25", "29"],
        "Data Director", "Audit Branch",
        ["3", "4.8", "9.2"],
        ["Every metric has one definition in the dictionary and one owner",
         "Data freshness and completeness shown on the dashboard itself",
         "Missing or stale data is visibly missing or stale, never blank or zero (ATL-08)",
         "Adverse indicators are as prominent as favourable ones (REP-06)",
         "Dashboards read from source systems, not from re-keyed spreadsheets"],
        [("H1", "Metric dictionary and dashboard architecture approved"),
         ("H2", "Executive dashboard live against source systems"),
         ("H3", "Domain dashboards operating with freshness signals"),
         ("H4", "Public transparency reporting published")],
        [("Metric divergence", "The same metric meaning different things in different views"),
         ("Stale confidence", "Dashboards presenting old data as current"),
         ("Selective display", "Adverse indicators quietly removed from executive views")],
    ),
]

BY_NUM = {d.num: d for d in DOMAINS}


def _authored(d: Domain) -> set[str]:
    """Deliverables that exist on disk.

    Read from the filesystem, never from a maintained list: a hand-kept list
    drifts, and a status file that claims a document exists when it does not is
    the exact defect Charter Article 3 exists to prevent.
    """
    return {x for x in d.deliverables if (ROOT / d.dirname / x).is_file()}


def draft_presence(present: int, total: int) -> str:
    if total == 0:
        label = "No declared drafts"
    elif present == total:
        label = "All drafts present"
    elif present == 0:
        label = "No drafts present"
    else:
        label = "Some drafts present"
    return f"{label} ({present}/{total})"


def _deliverable_rows(d: Domain, cols: int) -> str:
    """Rows for the deliverable tables; cols is the trailing empty-column count."""
    rows = []
    for x in d.deliverables:
        if x in _authored(d):
            tail = " | ".join(["Mixed — see document"] + ["—"] * (cols - 1))
            rows.append(f"| [`{x}`]({x}) | Draft file present — see document for approval | {tail} |")
        else:
            tail = " | ".join(["—"] * cols)
            rows.append(f"| `{x}` | File absent | {tail} |")
    return "\n".join(rows)


def _state_narrative(d: Domain) -> str:
    n, total = len(_authored(d)), len(d.deliverables)
    return (
        f"{draft_presence(n, total)}. This counts declared files on disk only;\n"
        "it does not establish substantive content, approval, legal review or operational readiness.\n"
        "Content validation is reported separately by `_tooling/validate.py`. Review and\n"
        "approval evidence must be read in each document before reliance or publication."
    )


# --------------------------------------------------------------------------
# Templates
# --------------------------------------------------------------------------

def _rel(depth: int, target: str) -> str:
    return "../" * depth + target


def header(d: Domain, doc: str, purpose: str) -> str:
    return (
        f"# {d.title} — {doc}\n\n"
        f"| Field | Value |\n|---|---|\n"
        f"| **Title** | {d.title} — {doc} |\n"
        f"| **Document ID** | AFRA-{d.num}-{doc.upper().replace(' ', '_')} |\n"
        f"| **Version** | {VERSION} |\n"
        f"| **Purpose** | {purpose} |\n"
        f"| **Scope** | Directory `{d.dirname}` |\n"
        f"| **Inherits** | [Charter of Assumptions]({_rel(1, CHARTER)}) — Articles {', '.join(d.articles)} |\n"
        f"| **Owner** | {d.owner} |\n"
        f"| **Assurance** | {d.assurance} |\n"
        f"| **Generated** | {GENERATED} |\n"
    )


def _links(nums: list[str]) -> str:
    if not nums:
        return "_None._"
    if nums == ["all"]:
        return "All programme directories."
    out = []
    for n in nums:
        t = BY_NUM.get(n)
        if t:
            out.append(f"- [`{t.dirname}`]({_rel(1, t.dirname)}/README.md) — {t.title}")
    return "\n".join(out)


def _bullets(items) -> str:
    return "\n".join(f"- {i}" for i in items)


def f_readme(d: Domain) -> str:
    return f"""{header(d, "README", "Entry point and orientation for this directory.")}
---

## Mission

{d.mission}

## In scope

{_bullets(d.in_scope)}

## Out of scope

{_bullets(d.out_scope)}

## Deliverables

{_bullets(f"`{x}`" for x in d.deliverables)}

## Governance

This directory inherits the [Charter of Assumptions]({_rel(1, CHARTER)}),
specifically Articles {', '.join(d.articles)}. Nothing in this directory may
contradict the Charter. Where a new assumption is required, it is added to the
Charter by amendment **before** any document here asserts it.

Every material claim produced here carries an Article 3.3 evidence
classification — `VERIFIED`, `INTERNAL`, `ASSUMPTION`, `UNSET` or `DISPUTED`.

## Directory files

| File | Purpose |
|---|---|
| `README.md` | This file — orientation |
| `SCOPE.md` | Scope boundary and exclusions |
| `ROADMAP.md` | Horizons, milestones and gates |
| `OWNERSHIP.md` | Accountability and decision rights |
| `DEPENDENCIES.md` | Upstream and downstream dependencies |
| `STATUS.md` | Current state and blockers |
| `QUALITY_STANDARD.md` | Acceptance criteria for work here |
| `INDEX.md` | Document index |
| `DOCUMENT_MAP.md` | Document relationships |
| `GENERATION_LOG.md` | Generation and change record |
| `DEPENDENCY_GRAPH.md` | Dependency graph |

## Contacts

| Role | Accountability |
|---|---|
| {d.owner} | Delivery and content accuracy |
| {d.assurance} | Independent assurance |
| Programme Owner | Final decision and kill switch |
"""


def f_scope(d: Domain) -> str:
    return f"""{header(d, "SCOPE", "Define precisely what this directory covers and what it excludes.")}
---

## Scope statement

{d.mission}

## Within scope

{_bullets(d.in_scope)}

## Explicitly out of scope

{_bullets(d.out_scope)}

Work matching an out-of-scope item belongs to another directory. Producing it
here creates duplicate, divergent sources of truth — which is the failure this
boundary exists to prevent.

## Boundary rules

1. Where scope overlaps another directory, the **upstream** directory owns the
   definition and this directory consumes it.
2. Scope changes require the Owner's agreement and a `GENERATION_LOG.md` entry.
3. Scope may not be widened to cover a gap in another directory. Fix the gap
   where it is.
4. Nothing in this scope authorises money movement. Financial execution is gated
   under Charter Article 2.5 and the runbook gate in `AGENTS.md`.

## Constraints inherited from the Charter

Articles {', '.join(d.articles)} bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

{_links(d.upstream)}

**Downstream (depend on this directory):**

{_links(d.downstream)}
"""


def f_roadmap(d: Domain) -> str:
    rows = "\n".join(
        f"| {h} | {m} | Not started | — |" for h, m in d.milestones
    )
    return f"""{header(d, "ROADMAP", "Sequence delivery through horizons with explicit gates.")}
---

## Horizons

Horizons are **gated, not dated**. A horizon completes when its gate criteria are
evidenced, not when a calendar date passes. Dates are added once funding and
eligibility are secured — committing to a date before then produces the
plan-versus-actual divergence Charter REP-07 forbids.

| Horizon | Milestone | Status | Evidence |
|---|---|---|---|
{rows}

## Gate criteria

A horizon may not be declared complete unless **all** of the following hold:

1. Every milestone deliverable exists and carries an Article 3.3 classification.
2. No `UNSET` parameter is being relied upon as if it were set.
3. The quality criteria in `QUALITY_STANDARD.md` are met and evidenced.
4. Upstream dependencies in `DEPENDENCIES.md` are satisfied.
5. {d.assurance} has reviewed and recorded the outcome.

## Dependencies on other horizons

{_links(d.upstream)}

## Known risks to this roadmap

{chr(10).join(f"| {r} | {desc} |" for r, desc in d.risks) and
 "| Risk | Description |" + chr(10) + "|---|---|" + chr(10) +
 chr(10).join(f"| **{r}** | {desc} |" for r, desc in d.risks)}

## Blockers

Programme-wide evidence gaps E1–E6 (Charter Article 3.5) are open. Until they
close, no horizon in any directory may be presented as delivering a recognised,
funded, insured, audited or operational capability.
"""


def f_ownership(d: Domain) -> str:
    return f"""{header(d, "OWNERSHIP", "Record who is accountable for what, and who decides.")}
---

## Accountability

| Role | Name / Body | Accountable for | Cannot |
|---|---|---|---|
| Directory Owner | {d.owner} | Content, accuracy, delivery | Approve their own assurance |
| Assurance | {d.assurance} | Independent review and challenge | Be directed by the Owner |
| Programme Owner | Bryan Wayne Maiden | Final decision, kill switch | — |
| Custodian | Benjii Prime | Orchestration, proposal, evidence | Execute irreversibly ungated |

## Separation of duties

Charter Article 2.5 applies without exception:

> Whoever **proposes** may not **approve**. Whoever **approves** may not **execute**.

This is enforced by RBAC and maker-checker for human workflows, and by the
runbook confirmation gate plus PNR preflight for automation. The two control
systems are **separate**, and neither substitutes for the other.

## Decision rights

| Decision | Decided by | Consulted | Informed |
|---|---|---|---|
| Content within approved scope | {d.owner} | {d.assurance} | Programme Owner |
| Scope change | Programme Owner | {d.owner}, {d.assurance} | All directory owners |
| Charter amendment affecting this directory | Programme Owner | The Jurist | All |
| Publication externally | {d.owner} + The Jurist | Communications Director | Programme Owner |
| Anything irreversible or financial | Programme Owner via gated runbook | {d.assurance} | Audit Branch |

## Agent authority

Automated agents operating in this directory carry the authority in their own
manifest and no more. Per `AGENTS.md`:

- Agents **propose**; the Owner **decides**.
- No agent may amend governance, its own authority, or the gate logic.
- An agent that cannot resolve its governance **fails closed** and reports it.

## Escalation

1. {d.owner} → 2. {d.assurance} → 3. Programme Owner.

Escalate immediately, without waiting for a cycle, where there is a suspected
breach of Charter Article 3 (evidence), Appendix B (prohibited assertions),
safeguarding, or sanctions.
"""


def f_dependencies(d: Domain) -> str:
    return f"""{header(d, "DEPENDENCIES", "Record what this directory needs and what needs it.")}
---

## Upstream — this directory depends on

{_links(d.upstream)}

Work here cannot be completed or relied upon until these are satisfied. Starting
downstream work on an unsatisfied upstream dependency produces content that must
later be rebuilt.

## Downstream — these depend on this directory

{_links(d.downstream)}

A change here propagates. Before changing anything load-bearing, check
`DEPENDENCY_GRAPH.md` and notify the downstream owners.

## Charter dependencies

Articles {', '.join(d.articles)} of the
[Charter of Assumptions]({_rel(1, CHARTER)}) bind this directory. A Charter
amendment to any of these triggers review of every document here (Charter A3).

## Data dependencies

| Dependency | Source of record | Status |
|---|---|---|
| Parameter registers (Article 4) | Charter | Largely `UNSET` — see Article 4 |
| Licensed datasets | `34_Data` source licensing register | Gap E6 open |
| Entity registrations | `31_Legal` entity register | Gaps E1–E3 open |

## External dependencies

| Dependency | Held by | Status |
|---|---|---|
| Regulatory permission | National regulators | Not yet obtained |
| Executed participation instruments | Competent national authorities | Not yet executed |
| Independent audit | Registered auditor | Not yet appointed (gap E5) |
| Data licences | Publishers | Not yet negotiated (gap E6) |

## Failure behaviour

Where a dependency's state is **unknown**, it is treated as **failed**
(Charter RISK-07, fail-closed). Work does not proceed on an assumption that an
unverified dependency is satisfied.
"""


def f_status(d: Domain) -> str:
    return f"""{header(d, "STATUS", "Report the current, honest state of this directory.")}
---

## Current state

| Field | Value |
|---|---|
| Draft presence | {draft_presence(len(_authored(d)), len(d.deliverables))} |
| Governance files | Generated and current |
| Declared files present | {len(_authored(d))} of {len(d.deliverables)} |
| Charter compliance | Not established by file presence — see validation and review evidence |
| Blockers | Programme-wide gaps E1–E6 open |

## Deliverable status

| Deliverable | Status | Evidence classification |
|---|---|---|
{_deliverable_rows(d, 1)}

## What is true right now

{_state_narrative(d)}

Per Charter Article 3.5, the programme is currently **designed**, not recognised,
funded, insured, audited or operational.

## Open blockers

| ID | Blocker | Impact here |
|---|---|---|
| E1 | No UAK constituting or recognition instrument | Institutional claims cannot be asserted |
| E2 | No Kingdom of the Philippine Islands instrument | Jurisdictional claims cannot be asserted |
| E3 | No NOMFC registration certificate | Entity capacity unconfirmed |
| E4 | Third-party coverage and acceptance unverified | Classified `INTERNAL` only |
| E5 | No audited financial statements | No figure may be called audited |
| E6 | No licensed population or economic dataset | Quantitative content cannot be sourced |

## Next actions

{chr(10).join(f"{i}. {m}" for i, (_, m) in enumerate(d.milestones[:2], 1))}

## Review

| Field | Value |
|---|---|
| Last reviewed | {GENERATED} |
| Reviewed by | Benjii Prime (generated) |
| Next review | On first substantive deliverable |
"""


def f_quality(d: Domain) -> str:
    return f"""{header(d, "QUALITY STANDARD", "Define acceptance criteria for work in this directory.")}
---

## Acceptance criteria

Work in this directory is accepted only when **every** criterion below is met and
evidenced. These are pass/fail, not aspirational.

### Programme-wide (inherited from the Charter)

1. **Evidence.** Every material claim carries an Article 3.3 classification and
   cites its source. Unsourced figures are a defect, not a draft (Article 3.1).
2. **No prohibited assertions.** Nothing in Charter Appendix B is asserted
   without a cited, counterparty-issued artefact.
3. **No Charter contradiction.** A document contradicting the Charter is
   defective and is withdrawn or corrected — never reconciled (DOC-04).
4. **Document structure.** Title, Version, Purpose, Scope, Dependencies,
   References, Approvals, Revision History, Cross References, Appendices (DOC-00).
5. **Standards.** ISO 8601 dates, ISO 4217 currency, ISO 3166 countries (DOC-03).
6. **Hallucination check.** Article 3.4 block completable for every material
   finding. If any field cannot be filled, the finding is not published.

### Specific to {d.title}

{chr(10).join(f"{i}. {q}" for i, q in enumerate(d.quality, 7))}

## Review process

| Stage | Reviewer | Checks |
|---|---|---|
| Draft | {d.owner} | Completeness, structure, scope |
| Evidence review | {d.assurance} | Every claim traced to source |
| Legal review (external-facing only) | The Jurist / Lex | Appendix B, jurisdiction, misrepresentation |
| Approval | Programme Owner | Final |

## Automatic rejection

Work is rejected without further review if it:

- states a figure with no cited source;
- presents `INTERNAL` evidence as `VERIFIED`;
- presents a projection as an outcome (REP-07);
- asserts recognition, licensing, insurance or audit that gaps E1–E6 leave open;
- renders missing data as zero (ATL-08);
- uses a third-party mark without written permission (BR-04);
- proposes funding distributions from corpus or from new contributions (UBI-02).

## Definition of done

A deliverable is done when it is authored, evidence-classified, reviewed by
{d.assurance}, approved, indexed in `INDEX.md`, and recorded in
`GENERATION_LOG.md`.
"""


def f_index(d: Domain) -> str:
    return f"""{header(d, "INDEX", "Index every document in this directory.")}
---

## Governance files

| File | Purpose | Status |
|---|---|---|
| [README.md](README.md) | Orientation | Current |
| [SCOPE.md](SCOPE.md) | Scope boundary | Current |
| [ROADMAP.md](ROADMAP.md) | Horizons and gates | Current |
| [OWNERSHIP.md](OWNERSHIP.md) | Accountability | Current |
| [DEPENDENCIES.md](DEPENDENCIES.md) | Dependencies | Current |
| [STATUS.md](STATUS.md) | Current state | Current |
| [QUALITY_STANDARD.md](QUALITY_STANDARD.md) | Acceptance criteria | Current |
| [INDEX.md](INDEX.md) | This index | Current |
| [DOCUMENT_MAP.md](DOCUMENT_MAP.md) | Document relationships | Current |
| [GENERATION_LOG.md](GENERATION_LOG.md) | Change record | Current |
| [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md) | Dependency graph | Current |

## Programme deliverables

| Document | Status | Classification | Approved |
|---|---|---|---|
{_deliverable_rows(d, 2)}

## Index rules

1. Every document in this directory appears here. An unindexed document is not
   part of the programme record.
2. Status is one of: Not started, Drafting, In review, Approved, Superseded.
3. Superseded documents remain indexed and are marked SUPERSEDED — never deleted
   (Charter DOC-05).
4. This index is the register the master document register
   ([MASTER_DOCUMENT_REGISTER.md]({_rel(1, "00_Programme_Governance/MASTER_DOCUMENT_REGISTER.md")}))
   aggregates.
"""


def f_docmap(d: Domain) -> str:
    up = "\n".join(
        f"    D{d.num}[{d.title}] --> |consumes| U{n}[{BY_NUM[n].title}]"
        for n in d.upstream if n in BY_NUM
    ) or f"    D{d.num}[{d.title}]"
    down = "\n".join(
        f"    W{n}[{BY_NUM[n].title}] --> |consumes| D{d.num}[{d.title}]"
        for n in d.downstream if n in BY_NUM
    )
    return f"""{header(d, "DOCUMENT MAP", "Show how documents here relate to each other and to the programme.")}
---

## Inheritance

Every document here inherits the
[Charter of Assumptions]({_rel(1, CHARTER)}) — Articles {', '.join(d.articles)}.

```mermaid
flowchart TD
    C[Charter of Assumptions] --> D{d.num}[{d.title}]
{chr(10).join(f"    D{d.num} --> X{i}[{x}]" for i, x in enumerate(d.deliverables))}
```

## Upstream flow

```mermaid
flowchart LR
{up}
```

## Downstream flow

```mermaid
flowchart LR
{down or f"    D{d.num}[{d.title}]"}
```

## Document relationships

| Document | Depends on | Feeds |
|---|---|---|
{chr(10).join(f"| `{x}` | Charter, upstream directories | Downstream directories |" for x in d.deliverables)}

## Reading order

1. `README.md` — what this directory is
2. `SCOPE.md` — what it does and does not cover
3. `QUALITY_STANDARD.md` — the bar work must meet
4. `DEPENDENCIES.md` — what must exist first
5. Programme deliverables, in the order listed in `INDEX.md`
"""


def f_genlog(d: Domain) -> str:
    return f"""{header(d, "GENERATION LOG", "Record how and when content here was produced or changed.")}
---

## Log

| Date | Version | Actor | Action | Detail |
|---|---|---|---|---|
| {GENERATED} | {VERSION} | Benjii Prime | Generated | Directory structure and 11 governance files created from `_tooling/generate_structure.py` domain table |

## Logging rules

1. Every creation, material change, supersession and approval is logged here.
2. Log the **rationale**, not only the outcome.
3. Automated generation records the generator and its version.
4. This log is append-only. Entries are corrected by a new entry, never edited.

## Provenance

| Field | Value |
|---|---|
| Generator | `AFRA_GLOBAL/_tooling/generate_structure.py` |
| Generator version | {VERSION} |
| Source of content | Domain table in the generator; Charter of Assumptions |
| Reproducible | Yes — re-running regenerates these files identically |
| Hand-edited | No |

> **Note.** These governance files are **generated**. Hand-edits will be
> overwritten on the next run. To change them, change the domain table in the
> generator and re-run — that keeps all 36 directories consistent.

## Content status

{_state_narrative(d)}
"""


def f_depgraph(d: Domain) -> str:
    edges = []
    for n in d.upstream:
        if n in BY_NUM:
            edges.append(f'    N{n}["{BY_NUM[n].num} {BY_NUM[n].title}"] --> N{d.num}["{d.num} {d.title}"]')
    for n in d.downstream:
        if n in BY_NUM:
            edges.append(f'    N{d.num}["{d.num} {d.title}"] --> N{n}["{BY_NUM[n].num} {BY_NUM[n].title}"]')
    graph = "\n".join(edges) or f'    N{d.num}["{d.num} {d.title}"]'
    return f"""{header(d, "DEPENDENCY GRAPH", "Show this directory's position in the programme dependency graph.")}
---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N{d.num}
{graph}
    classDef charter fill:{PALETTE['forest']},color:{PALETTE['white']},stroke:{PALETTE['gold']}
```

## Upstream (must exist first)

{_links(d.upstream)}

## Downstream (affected by changes here)

{_links(d.downstream)}

## Change propagation

A material change here requires:

1. Reviewing every downstream directory listed above.
2. Notifying each downstream owner.
3. Logging the change and its propagation in `GENERATION_LOG.md`.
4. Re-review of downstream documents that relied on the changed content.

## Cycle check

The programme dependency graph is **acyclic** by construction. The Charter has no
upstream dependency; every other directory reaches it. If a change would create a
cycle, the dependency is wrong — resolve it by extracting the shared definition
upstream rather than creating a mutual dependency.

## Fail-closed rule

Where an upstream dependency's state is unknown, it is treated as **unsatisfied**
(Charter RISK-07). Downstream work does not proceed on an assumed dependency.
"""


BUILDERS = {
    "README.md": f_readme,
    "SCOPE.md": f_scope,
    "ROADMAP.md": f_roadmap,
    "OWNERSHIP.md": f_ownership,
    "DEPENDENCIES.md": f_dependencies,
    "STATUS.md": f_status,
    "QUALITY_STANDARD.md": f_quality,
    "INDEX.md": f_index,
    "DOCUMENT_MAP.md": f_docmap,
    "GENERATION_LOG.md": f_genlog,
    "DEPENDENCY_GRAPH.md": f_depgraph,
}


def build() -> dict[Path, str]:
    out: dict[Path, str] = {}
    for d in DOMAINS:
        for name, fn in BUILDERS.items():
            out[ROOT / d.dirname / name] = fn(d)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="verify without writing (exit 1 on drift)")
    args = ap.parse_args()

    files = build()
    drift: list[Path] = []
    written = 0

    for path, content in sorted(files.items()):
        data = content.encode("utf-8")
        if path.exists():
            existing = path.read_bytes()
            if hashlib.sha256(existing).digest() == hashlib.sha256(data).digest():
                continue
            drift.append(path)
        else:
            drift.append(path)
        if not args.check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            written += 1

    if args.check:
        if drift:
            print(f"DRIFT: {len(drift)} file(s) differ from the domain table")
            for p in drift[:20]:
                print(f"  {p.relative_to(ROOT)}")
            return 1
        print(f"OK: {len(files)} generated files match the domain table")
        return 0

    print(f"directories : {len(DOMAINS)}")
    print(f"files        : {len(files)}")
    print(f"written      : {written}")
    print(f"unchanged    : {len(files) - written}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
