"""
KoreNation Academy — Course & Certification Prospectus.

Single large-format (A3 portrait) coffee-table-grade PDF rendered to:

    docs/whitepapers/prospectus/korenation-prospectus.pdf

Coverage — every course and credential in the Kore Nation academy:

  * Kore Academy            (35 units: 7 tracks × 5 levels)
  * KoreChain-DLT           (26 units: 5 tracks × 5 levels + Sovereign Validator Charter)
  * Role Family Orientations (4 units: TEC / ADM / GOV / OPS)

Per-unit card on each page: credential code, title, one-paragraph course
narrative, topics covered, duration (weeks / contact / self-study),
prerequisites, anchor modules, regulatory anchors. Typography and palette
match the Kore Nation Atlas (navy + antique gold + ivory, Cinzel + Playfair
Display + Source Serif Pro).

Drives directly off docs/whitepapers/build/courses/curriculum.py so the
prospectus stays in lock-step with the canonical 65-unit / 390-PDF matrix.
"""

from __future__ import annotations

import asyncio
import html
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parent
ASSETS = ROOT / "assets"
HEROES = ASSETS / "heroes"
PROSPECTUS_DIR = ROOT / "prospectus"
PROSPECTUS_DIR.mkdir(parents=True, exist_ok=True)
STAGING = BUILD / "_prospectus_staging"
STAGING.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BUILD / "courses"))
from curriculum import (  # type: ignore  # noqa: E402
    KORE_ACADEMY_TRACKS,
    KORECHAIN_DLT_TRACKS,
    LEVELS,
    ROLE_FAMILIES,
    Track,
    UNITS,
    Unit,
)


# ---------------------------------------------------------------------------
# Editorial palette (matches Kore Nation Atlas)
# ---------------------------------------------------------------------------

NAVY_DEEP = "#061633"
NAVY = "#0a2250"
NAVY_MID = "#12306a"
GOLD_DARK = "#8c6a1d"
GOLD = "#c8a24c"
GOLD_LIGHT = "#eccb6c"
IVORY = "#f7f0d8"
PAPER = "#fbf9f2"
INK = "#14213d"


NAMED_PATHWAYS = [
  {
    "pathway": "Treasury Operator",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT + OPS role family",
    "bundle": "SCR preferred",
    "placement": "Treasury desk · liquidity control · release duty",
  },
  {
    "pathway": "Correspondent Settlement Operator",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + OPS role family",
    "bundle": "CES preferred",
    "placement": "Corridor dispatch · SWIFT ops · settlement control",
  },
  {
    "pathway": "Identity & Signing Administrator",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM role family",
    "bundle": "TEC optional",
    "placement": "KoreID registry · signing floor · entitlement hygiene",
  },
  {
    "pathway": "Validator Operator",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "LCB + VO + TEC role family",
    "bundle": "GOV optional",
    "placement": "Validator lifecycle · epoch rotation · evidence survival",
  },
  {
    "pathway": "Bridge Custodian",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + CT",
    "bundle": "OPS preferred",
    "placement": "Bridge release control · custody evidence · atomic swap duty",
  },
  {
    "pathway": "Incident Commander",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + CES + OPS role family",
    "bundle": "CP optional",
    "placement": "Paging lead · live-fire response · incident attestation",
  },
  {
    "pathway": "Compliance Enforcement Officer",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + GOV or OPS role family",
    "bundle": "SCR preferred",
    "placement": "Sanctions review · release doctrine · evidence escalation",
  },
  {
    "pathway": "Sovereign Solution Architect",
    "issuer": "Kore Academy",
    "anchor": "CP",
    "combination": "CP Architect + one adjacent Practitioner+ track",
    "bundle": "GOV optional",
    "placement": "Cross-track design · go-live review · control-plane doctrine",
  },
  {
    "pathway": "Treasury Auditor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Treasury assurance · release review · quarterly challenge",
  },
  {
    "pathway": "Corridor Onboarding Officer",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Counterparty intake · admission packs · go-live readiness",
  },
  {
    "pathway": "Corridor Recovery Engineer",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + TEC role family",
    "bundle": "CP preferred",
    "placement": "Break-glass recovery · rollback discipline · remediation",
  },
  {
    "pathway": "Ledger Assurance Auditor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV role family",
    "bundle": "BAS preferred",
    "placement": "Validator evidence review · bridge assurance · anchor continuity",
  },
  {
    "pathway": "Card Operations Specialist",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + OPS role family",
    "bundle": "OPS preferred",
    "placement": "Card-rail dispatch · scheme windows · settlement exceptions",
  },
  {
    "pathway": "Access Recovery Officer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM or OPS role family",
    "bundle": "CP preferred",
    "placement": "Identity recovery · signer reset · break-glass restoration",
  },
  {
    "pathway": "Bridge Policy Architect",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV role family",
    "bundle": "CT preferred",
    "placement": "Bridge doctrine · release policy · cross-ledger approval design",
  },
  {
    "pathway": "Corridor Security Architect",
    "issuer": "Kore Academy",
    "anchor": "CP",
    "combination": "CP Architect+ + TEC role family",
    "bundle": "IAS preferred",
    "placement": "Control-plane hardening · signer policy · secure go-live review",
  },
  {
    "pathway": "Settlement Reconciliation Analyst",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + ADM role family",
    "bundle": "CT preferred",
    "placement": "End-of-day balancing · mismatch triage · settlement close",
  },
  {
    "pathway": "Validator Incident Responder",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO + OPS or TEC role family",
    "bundle": "LCB preferred",
    "placement": "Validator triage · slashing prevention · anchor recovery",
  },
  {
    "pathway": "Sovereign Entitlement Architect",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + TEC or GOV role family",
    "bundle": "CP preferred",
    "placement": "Least-privilege design · role claims · signer policy",
  },
  {
    "pathway": "Corridor Evidence Analyst",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Evidence-pack review · exception files · decision support",
  },
  {
    "pathway": "Liquidity Coverage Controller",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT + ADM or OPS role family",
    "bundle": "SCR preferred",
    "placement": "Coverage windows · funding sufficiency · release readiness",
  },
  {
    "pathway": "Sanctions Review Analyst",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Sanctions-case prep · hit triage · review-lane support",
  },
  {
    "pathway": "Bridge Incident Commander",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + OPS or TEC role family",
    "bundle": "OPS preferred",
    "placement": "Bridge failure containment · recovery command · custody exceptions",
  },
  {
    "pathway": "Validator Charter Analyst",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV role family",
    "bundle": "LCB preferred",
    "placement": "Charter review · quorum support · validator ratification evidence",
  },
  {
    "pathway": "Cross-Border Release Controller",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + OPS or GOV role family",
    "bundle": "CT preferred",
    "placement": "Cross-border release control · evidence-complete dispatch handoff",
  },
  {
    "pathway": "Signing Ceremony Officer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Signer ceremony execution · key-material control · witness discipline",
  },
  {
    "pathway": "Corridor Entitlement Administrator",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM role family",
    "bundle": "CES preferred",
    "placement": "Role claims · access-change hygiene · corridor activation",
  },
  {
    "pathway": "Settlement Assurance Auditor",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Settlement evidence assurance · finality review · exception closure",
  },
  {
    "pathway": "DLT Recovery Architect",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + TEC or GOV role family",
    "bundle": "BAS preferred",
    "placement": "Recovery doctrine · replay planning · degraded DLT authority",
  },
  {
    "pathway": "Evidence Escalation Officer",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM or OPS role family",
    "bundle": "OPS preferred",
    "placement": "Escalation framing · case-pack routing · control-lane handoff",
  },
  {
    "pathway": "Correspondent Exception Manager",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + ADM or OPS role family",
    "bundle": "CES preferred",
    "placement": "Exception-lane ownership · remediation · counterparty follow-up",
  },
  {
    "pathway": "Persona Governance Auditor",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Persona assurance · entitlement lineage · governance review",
  },
  {
    "pathway": "Key Rotation Architect",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Engineer+ + TEC role family",
    "bundle": "CP preferred",
    "placement": "Signer rotation design · certificate rollover · crypto transition",
  },
  {
    "pathway": "Corridor Continuity Planner",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + TEC or GOV role family",
    "bundle": "CP preferred",
    "placement": "Continuity design · fallback planning · readiness assurance",
  },
  {
    "pathway": "Bridge Settlement Analyst",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + ADM or OPS role family",
    "bundle": "CT preferred",
    "placement": "Bridge settlement support · custody-state matching · release analysis",
  },
  {
    "pathway": "Sovereign Release Auditor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV role family",
    "bundle": "SCR preferred",
    "placement": "Release authority review · quorum correctness · evidence sufficiency",
  },
  {
    "pathway": "Treasury Release Governor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV role family",
    "bundle": "CES preferred",
    "placement": "Governed release authority · quorum challenge · treasury approval",
  },
  {
    "pathway": "Identity Revocation Officer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Revocation-event handling · signer authority withdrawal · impact review",
  },
  {
    "pathway": "Access Certification Analyst",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM role family",
    "bundle": "CP preferred",
    "placement": "Access request review · claim certification · activation support",
  },
  {
    "pathway": "Control Room Duty Officer",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + OPS role family",
    "bundle": "SCR preferred",
    "placement": "Live duty coverage · alert triage · status coordination",
  },
  {
    "pathway": "Validator Evidence Reviewer",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator proof review · evidence sufficiency · attestation quality",
  },
  {
    "pathway": "Bridge Continuity Architect",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + TEC or GOV role family",
    "bundle": "VO preferred",
    "placement": "Bridge resilience design · cross-ledger fallback · failure containment",
  },
  {
    "pathway": "Settlement Control Assessor",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Settlement-control assessment · gate quality · finality readiness",
  },
  {
    "pathway": "Entitlement Risk Analyst",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Entitlement-risk review · privilege analysis · claim conflict detection",
  },
  {
    "pathway": "Corridor Readiness Evaluator",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or OPS role family",
    "bundle": "CP preferred",
    "placement": "Readiness evaluation · go-live judgement · checklist completeness",
  },
  {
    "pathway": "Quorum Evidence Curator",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + ADM or GOV role family",
    "bundle": "BAS preferred",
    "placement": "Quorum evidence curation · ratification support · record integrity",
  },
  {
    "pathway": "Bridge Recovery Coordinator",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + OPS or ADM role family",
    "bundle": "OPS preferred",
    "placement": "Bridge recovery execution · runbook leadership · operator alignment",
  },
  {
    "pathway": "Release Evidence Archivist",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM role family",
    "bundle": "CT preferred",
    "placement": "Release-record custody · proof-pack preservation · audit continuity",
  },
  {
    "pathway": "Finality Exception Adjudicator",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Finality-exception decisions · anomaly review · escalation control",
  },
  {
    "pathway": "Signing Lineage Custodian",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + ADM or TEC role family",
    "bundle": "CP preferred",
    "placement": "Signer-history custody · lineage continuity · trust-chain evidence",
  },
  {
    "pathway": "Service Rollback Steward",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + OPS or TEC role family",
    "bundle": "CP preferred",
    "placement": "Rollback execution · reversion control · degraded-service containment",
  },
  {
    "pathway": "Policy Exception Arbiter",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Policy-exception arbitration · doctrine interpretation · approval framing",
  },
  {
    "pathway": "Validator Quorum Coordinator",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO + ADM or OPS role family",
    "bundle": "LCB preferred",
    "placement": "Quorum-window coordination · attendance evidence · ratification readiness",
  },
  {
    "pathway": "Bridge Release Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge-release assessment · cross-ledger challenge · conditional approval",
  },
  {
    "pathway": "Settlement Evidence Controller",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR Architect+ + ADM or GOV role family",
    "bundle": "CT preferred",
    "placement": "Settlement proof-pack control · release-close readiness · evidence hygiene",
  },
  {
    "pathway": "Privilege Exception Reviewer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Privilege-exception review · access deviation challenge · recommendation framing",
  },
  {
    "pathway": "Change Freeze Coordinator",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + OPS or ADM role family",
    "bundle": "CP preferred",
    "placement": "Change-freeze windows · hold-point control · unsafe rollout stoppage",
  },
  {
    "pathway": "Assurance Case Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Assurance-case moderation · evidence challenge · Board escalation framing",
  },
  {
    "pathway": "Epoch Transition Steward",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO + OPS or TEC role family",
    "bundle": "LCB preferred",
    "placement": "Epoch-boundary stewardship · validator rotation continuity · readiness control",
  },
  {
    "pathway": "Bridge Evidence Auditor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge proof audit · cross-ledger release challenge · evidence sufficiency",
  },
  {
    "pathway": "Liquidity Exception Adjudicator",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Liquidity exception judgement · coverage challenge · treasury release control",
  },
  {
    "pathway": "Signing Authority Reviewer",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Signing-authority review · unsafe signer challenge · doctrine compliance",
  },
  {
    "pathway": "Recovery Readiness Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or OPS role family",
    "bundle": "CP preferred",
    "placement": "Recovery-posture governance · degraded-state readiness · release challenge",
  },
  {
    "pathway": "Control Evidence Custodian",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Control-pack custody · assurance continuity · evidence traceability",
  },
  {
    "pathway": "Validator Attestation Coordinator",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO + ADM or OPS role family",
    "bundle": "LCB preferred",
    "placement": "Validator attestation collection · quorum continuity · readiness evidence",
  },
  {
    "pathway": "Bridge Condition Reviewer",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge-condition review · release recommendation · cross-ledger posture",
  },
  {
    "pathway": "Treasury Reserve Activation Officer",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT + OPS or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Reserve activation · liquidity surge support · treasury continuity",
  },
  {
    "pathway": "Entitlement Review Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Entitlement-register review · certification challenge · access posture",
  },
  {
    "pathway": "Incident Rotation Lead",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + OPS or ADM role family",
    "bundle": "CP preferred",
    "placement": "Multi-shift incident continuity · handover control · sustained operations",
  },
  {
    "pathway": "Control Case Archivist",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Control-case archive · challenge chronology · evidence recall",
  },
  {
    "pathway": "Validator Continuity Clerk",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO + ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator continuity records · readiness custody · quorum support",
  },
  {
    "pathway": "Bridge Freeze Marshal",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS + OPS or GOV role family",
    "bundle": "CES preferred",
    "placement": "Bridge freeze control · unsafe movement suspension · recovery gating",
  },
  {
    "pathway": "Treasury Cut-Off Steward",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + OPS or ADM role family",
    "bundle": "CT preferred",
    "placement": "Cut-off window stewardship · late-queue control · finality-safe closure",
  },
  {
    "pathway": "Delegated Signing Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Delegated signer review · substitution control · authority-change safety",
  },
  {
    "pathway": "Service Restoration Marshal",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + OPS or TEC role family",
    "bundle": "CP preferred",
    "placement": "Return-to-service sequencing · safe reactivation · restoration control",
  },
  {
    "pathway": "Policy Waiver Registrar",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Policy-waiver framing · exception registry · Board-ready adjudication",
  },
  {
    "pathway": "Validator Freeze Coordinator",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO + ADM or OPS role family",
    "bundle": "LCB preferred",
    "placement": "Validator pause coordination · quorum-safe freeze records · re-entry control",
  },
  {
    "pathway": "Bridge Reinstatement Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge return-to-service assessment · reinstatement proof challenge · release gating",
  },
  {
    "pathway": "Settlement Queue Controller",
    "issuer": "Kore Academy",
    "anchor": "SCR",
    "combination": "SCR + ADM or OPS role family",
    "bundle": "CT preferred",
    "placement": "Deferred-queue control · release-or-defer judgement · finality-safe backlog handling",
  },
  {
    "pathway": "Delegated Authority Assessor",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Delegated authority assessment · signer-substitution challenge · safe activation review",
  },
  {
    "pathway": "Incident Evidence Marshal",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + OPS or ADM role family",
    "bundle": "CES preferred",
    "placement": "Incident record routing · chronology preservation · restoration input control",
  },
  {
    "pathway": "Assurance Escalation Registrar",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Assurance dispute routing · escalation readiness · Board-case preparation",
  },
  {
    "pathway": "Validator Re-Entry Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator return-to-service assessment · re-entry evidence challenge · quorum-safe resumption",
  },
  {
    "pathway": "Bridge Exception Case Auditor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge exception audit · freeze-or-release routing · sovereign case challenge",
  },
  {
    "pathway": "Treasury Exception Router",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Treasury-side exception routing · reserve-versus-escalate judgement · high-value case triage",
  },
  {
    "pathway": "Signing Delegation Custodian",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Engineer+ + ADM or TEC role family",
    "bundle": "CP preferred",
    "placement": "Delegated-signing record custody · substitution-lineage preservation · authority archive control",
  },
  {
    "pathway": "Change Evidence Coordinator",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + ADM or OPS role family",
    "bundle": "CP preferred",
    "placement": "Change-window chronology · freeze-state evidence coordination · release or rollback record control",
  },
  {
    "pathway": "Policy Challenge Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Policy challenge moderation · waiver-dispute framing · Board-case preparation",
  },
  {
    "pathway": "Validator Quorum Reinstatement Planner",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + ADM or GOV role family",
    "bundle": "LCB preferred",
    "placement": "Validator re-entry planning · quorum-safe reinstatement sequencing · readiness pack preparation",
  },
  {
    "pathway": "Bridge Release Exception Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge-side release-exception governance · freeze-or-proceed judgement · sovereign cross-ledger escalation",
  },
  {
    "pathway": "Treasury Reserve Exception Assessor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Reserve-trigger exception assessment · funding-shortfall challenge · treasury review escalation",
  },
  {
    "pathway": "Delegated Signing Evidence Controller",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Delegated-signing proof-pack control · authority-change evidence hygiene · registrar-ready record preparation",
  },
  {
    "pathway": "Recovery Handover Coordinator",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS + ADM or OPS role family",
    "bundle": "CP preferred",
    "placement": "Recovery-to-operations handover · restoration chronology transfer · incident evidence continuity",
  },
  {
    "pathway": "Assurance Case Escalation Planner",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Assurance escalation planning · Board-lane sequencing · doctrine-safe handoff preparation",
  },
  {
    "pathway": "Validator Rejoin Evidence Moderator",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator rejoin proof moderation · quorum-impact evidence review · reinstatement-support challenge",
  },
  {
    "pathway": "Bridge Quorum Exception Planner",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "VO preferred",
    "placement": "Bridge-side quorum exception planning · cross-ledger dependency routing · release-risk preparation",
  },
  {
    "pathway": "Treasury Liquidity Escalation Planner",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Liquidity-stress escalation planning · treasury challenge sequencing · reserve or settlement review handoff",
  },
  {
    "pathway": "Signing Authority Case Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signing-authority case routing · evidence-complete registrar handling · Board-ready signer review",
  },
  {
    "pathway": "Incident Recovery Evidence Assessor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Recovery-phase evidence assessment · return-to-service proof challenge · restoration escalation support",
  },
  {
    "pathway": "Governance Waiver Scheduling Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Governance-waiver schedule moderation · review-order planning · policy-exception calendar control",
  },
  {
    "pathway": "Validator Quorum Exception Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator quorum exception assessment · pause-versus-rejoin challenge · quorum-impact review",
  },
  {
    "pathway": "Bridge Recovery Evidence Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge recovery evidence governance · reinstatement-versus-freeze review · sovereign escalation support",
  },
  {
    "pathway": "Treasury Exception Window Governor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury exception timing governance · cut-off decision-window control · liquidity-sensitive escalation posture",
  },
  {
    "pathway": "Signer Revocation Docket Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer-withdrawal docket control · revocation-case priority handling · Board-ready authority withdrawal review",
  },
  {
    "pathway": "Restoration Cutover Readiness Moderator",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Restoration cutover moderation · return-to-service readiness gating · cutover-window sequencing",
  },
  {
    "pathway": "Assurance Hearing Docket Governor",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "SCR preferred",
    "placement": "Assurance-hearing docket governance · Board-ready case sequencing · challenge-calendar control",
  },
  {
    "pathway": "Validator Pause Window Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator pause-window assessment · maintenance timing challenge · quorum-safe pause review",
  },
  {
    "pathway": "Bridge Release Window Moderator",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge release-window moderation · cross-ledger timing review · recovery or freeze handoff control",
  },
  {
    "pathway": "Treasury Reserve Surge Governor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury reserve-surge governance · reserve bench activation control · queue or escalation sequencing",
  },
  {
    "pathway": "Signer Suspension Case Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer-suspension registrar control · urgent authority restriction handling · assurance-ready suspension routing",
  },
  {
    "pathway": "Recovery Reinstatement Window Assessor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery reinstatement timing assessment · cutback-versus-re-escalate review · return-to-service governance",
  },
  {
    "pathway": "Board Hearing Quorum Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board-hearing quorum moderation · evidence-safe attendance coordination · challenge-session readiness",
  },
  {
    "pathway": "Validator Reinstatement Window Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator reinstatement governance · quorum-safe return timing review · charter-constrained escalation",
  },
  {
    "pathway": "Bridge Freeze Exit Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge freeze-exit assessment · release-versus-hold transition review · cross-ledger recovery challenge",
  },
  {
    "pathway": "Treasury Reserve Handover Steward",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury reserve-duty handover · reserve-bench continuity stewardship · surge-posture rotation review",
  },
  {
    "pathway": "Signer Suspension Relief Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer-suspension relief coverage · registrar ownership transfer continuity · urgent restriction routing",
  },
  {
    "pathway": "Recovery Command Handover Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery-command handover governance · degraded-state shift-transfer review · command rotation control",
  },
  {
    "pathway": "Board Alternate Panel Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Alternate Board-panel moderation · reserve attendance coordination · challenge-session panel posture",
  },
  {
    "pathway": "Validator Fallback Quorum Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator fallback quorum governance · reserve validator transfer review · epoch-boundary continuity control",
  },
  {
    "pathway": "Bridge Freeze Relief Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge-freeze relief transfer assessment · cross-ledger continuity challenge · reserve rotation review",
  },
  {
    "pathway": "Treasury Reserve Stand-Down Assessor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury reserve stand-down assessment · surge-posture closure review · return-to-routine command decisioning",
  },
  {
    "pathway": "Signer Suspension Exit Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer-suspension exit control · restored-or-withdrawn authority closure routing · registrar archive readiness",
  },
  {
    "pathway": "Recovery Stand-Down Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery stand-down governance · guarded-return closure review · routine operations restoration control",
  },
  {
    "pathway": "Board Hearing Close-Out Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board-hearing close-out moderation · final evidence and attendance closure · decision-record sealing",
  },
  {
    "pathway": "Validator Fallback Exit Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator fallback-exit assessment · quorum restoration review · return-to-primary duty gating",
  },
  {
    "pathway": "Bridge Freeze Stand-Down Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge-freeze stand-down governance · guarded closure review · sovereign re-escalation decisioning",
  },
  {
    "pathway": "Treasury Residual Risk Auditor",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury residual-risk audit · guarded treasury watch sampling · rebound-indicator review",
  },
  {
    "pathway": "Signer Archive Integrity Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer archive-integrity review · post-close record-seal verification · archive defect routing",
  },
  {
    "pathway": "Recovery Residual Risk Assessor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery residual-risk assessment · aftercare watch sampling · reopen-versus-release review",
  },
  {
    "pathway": "Board Seal Integrity Auditor",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Board seal-integrity audit · sealed packet verification · adjudication re-open challenge",
  },
  {
    "pathway": "Validator Stability Watch Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator stability watch assessment · post-fallback epoch review · guarded release decisioning",
  },
  {
    "pathway": "Bridge Variance Watch Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge variance-watch governance · cross-ledger drift review · sovereign re-open decisioning",
  },
  {
    "pathway": "Treasury Re-Open Adjudicator",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury re-open adjudication · watch-breach review · reserve-versus-escalate determination",
  },
  {
    "pathway": "Signer Archive Re-Open Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer archive re-open control · archive-defect review · case re-entry routing",
  },
  {
    "pathway": "Recovery Re-Open Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery re-open governance · aftercare breach challenge · renewed command determination",
  },
  {
    "pathway": "Board Packet Re-Open Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board-packet re-open moderation · late-evidence handling · seal-break process control",
  },
  {
    "pathway": "Validator Stability Re-Open Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator re-open assessment · renewed quorum-risk challenge · fallback-return review",
  },
  {
    "pathway": "Bridge Variance Re-Open Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge variance re-open governance · drift-breach review · freeze-versus-escalate determination",
  },
  {
    "pathway": "Treasury Closure Record Steward",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury closure-record stewardship · recycled-exception certification · audit-safe outcome preservation",
  },
  {
    "pathway": "Signer Disposition Record Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer disposition recording · archive-safe authority outcome certification · assurance-ready evidence preservation",
  },
  {
    "pathway": "Recovery Outcome Record Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery outcome-record governance · disposition-safe service history · later-review preservation",
  },
  {
    "pathway": "Board Disposition Record Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board disposition-record moderation · decision-safe record stabilization · auditable outcome preservation",
  },
  {
    "pathway": "Validator Stability Closure Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator stability closure assessment · epoch-safe disposition review · charter-ready evidence preservation",
  },
  {
    "pathway": "Bridge Variance Closure Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge variance closure governance · cross-ledger disposition stabilization · sovereign closure evidence preservation",
  },
  {
    "pathway": "Treasury Precedent Index Steward",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury precedent indexing · doctrine-reference classification · control-standards feedback routing",
  },
  {
    "pathway": "Signer Precedent Index Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer precedent indexing · registrar-reference classification · access-doctrine feedback routing",
  },
  {
    "pathway": "Recovery Doctrine Feedback Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery precedent classification · doctrine feedback routing · operational standards refinement",
  },
  {
    "pathway": "Board Precedent Index Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board precedent indexing · hearing-reference moderation · assurance-doctrine feedback routing",
  },
  {
    "pathway": "Validator Stability Precedent Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator precedent assessment · charter-reference classification · ratification guidance feedback routing",
  },
  {
    "pathway": "Bridge Variance Doctrine Feedback Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge precedent governance · doctrine feedback routing · cross-ledger release-standard refinement",
  },
  {
    "pathway": "Treasury Doctrine Amendment Steward",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury doctrine amendment stewardship · controlled standards revision · precedent-traceable change preparation",
  },
  {
    "pathway": "Signer Doctrine Amendment Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer doctrine amendment control · registrar-guidance revision · authority-doctrine change preparation",
  },
  {
    "pathway": "Recovery Amendment Control Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery amendment governance · controlled doctrine revision · evidence-bounded standards change control",
  },
  {
    "pathway": "Board Doctrine Amendment Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board doctrine amendment moderation · hearing-guidance revision · sealed-outcome anchored governance change",
  },
  {
    "pathway": "Validator Stability Amendment Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator amendment assessment · charter-guidance revision · epoch-safe doctrine change control",
  },
  {
    "pathway": "Bridge Variance Amendment Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge amendment governance · release-standards revision · precedent-anchored cross-ledger doctrine change",
  },
  {
    "pathway": "Treasury Precedent Correction Steward",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury precedent correction · stale-guidance withdrawal · doctrine-cleanup routing",
  },
  {
    "pathway": "Signer Precedent Correction Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer precedent correction · stale-registrar-guidance withdrawal · doctrine-cleanup routing",
  },
  {
    "pathway": "Recovery Doctrine Correction Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery doctrine correction · unstable-lesson withdrawal · controlled guidance cleanup",
  },
  {
    "pathway": "Board Precedent Withdrawal Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board precedent withdrawal · disputed-lesson correction · controlled guidance cleanup",
  },
  {
    "pathway": "Validator Stability Correction Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator precedent correction · unstable charter-lesson withdrawal · doctrine-cleanup routing",
  },
  {
    "pathway": "Bridge Variance Correction Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge precedent correction · unstable cross-ledger lesson withdrawal · doctrine-cleanup routing",
  },
  {
    "pathway": "Treasury Publication Ratification Steward",
    "issuer": "Kore Academy",
    "anchor": "CT",
    "combination": "CT Architect+ + GOV or ADM role family",
    "bundle": "SCR preferred",
    "placement": "Treasury publication ratification · final doctrine release control · authoritative publication stewardship",
  },
  {
    "pathway": "Signer Publication Ratification Registrar",
    "issuer": "Kore Academy",
    "anchor": "IAS",
    "combination": "IAS Architect+ + ADM or GOV role family",
    "bundle": "CES preferred",
    "placement": "Signer publication ratification · final registrar-doctrine release control · authoritative publication stewardship",
  },
  {
    "pathway": "Recovery Publication Ratification Governor",
    "issuer": "Kore Academy",
    "anchor": "OPS",
    "combination": "OPS Architect+ + GOV or ADM role family",
    "bundle": "CP preferred",
    "placement": "Recovery publication ratification · final operating-doctrine release control · authoritative publication stewardship",
  },
  {
    "pathway": "Board Publication Ratification Moderator",
    "issuer": "Kore Academy",
    "anchor": "CES",
    "combination": "CES Architect+ + ADM or GOV role family",
    "bundle": "CP preferred",
    "placement": "Board publication ratification · final governance-doctrine release control · authoritative publication stewardship",
  },
  {
    "pathway": "Validator Stability Publication Ratification Assessor",
    "issuer": "KoreChain-DLT",
    "anchor": "VO",
    "combination": "VO Architect+ + GOV or ADM role family",
    "bundle": "LCB preferred",
    "placement": "Validator publication ratification · final charter-doctrine release control · authoritative publication stewardship",
  },
  {
    "pathway": "Bridge Variance Publication Ratification Governor",
    "issuer": "KoreChain-DLT",
    "anchor": "BAS",
    "combination": "BAS Architect+ + GOV or ADM role family",
    "bundle": "CES preferred",
    "placement": "Bridge publication ratification · final cross-ledger doctrine release control · authoritative publication stewardship",
  },
]

PATHWAY_FAMILIES = [
  {
    "family": "Treasury & Settlement Operations",
    "pathways": "Treasury Operator · Correspondent Settlement Operator · Card Operations Specialist · Settlement Reconciliation Analyst · Corridor Onboarding Officer · Liquidity Coverage Controller · Correspondent Exception Manager · Treasury Release Governor · Settlement Control Assessor · Finality Exception Adjudicator · Settlement Evidence Controller · Liquidity Exception Adjudicator · Treasury Reserve Activation Officer · Treasury Cut-Off Steward · Settlement Queue Controller · Treasury Exception Router · Treasury Reserve Exception Assessor · Treasury Liquidity Escalation Planner · Treasury Exception Window Governor · Treasury Reserve Surge Governor · Treasury Reserve Handover Steward · Treasury Reserve Stand-Down Assessor · Treasury Residual Risk Auditor · Treasury Re-Open Adjudicator · Treasury Closure Record Steward · Treasury Precedent Index Steward · Treasury Doctrine Amendment Steward · Treasury Precedent Correction Steward · Treasury Publication Ratification Steward",
    "focus": "Live rail dispatch, balancing, treasury control, and corridor intake",
  },
  {
    "family": "Identity, Access & Recovery",
    "pathways": "Identity & Signing Administrator · Access Recovery Officer · Sovereign Entitlement Architect · Signing Ceremony Officer · Corridor Entitlement Administrator · Persona Governance Auditor · Key Rotation Architect · Identity Revocation Officer · Access Certification Analyst · Entitlement Risk Analyst · Signing Lineage Custodian · Privilege Exception Reviewer · Signing Authority Reviewer · Entitlement Review Registrar · Delegated Signing Registrar · Delegated Authority Assessor · Signing Delegation Custodian · Delegated Signing Evidence Controller · Signing Authority Case Registrar · Signer Revocation Docket Registrar · Signer Suspension Case Registrar · Signer Suspension Relief Registrar · Signer Suspension Exit Registrar · Signer Archive Integrity Registrar · Signer Archive Re-Open Registrar · Signer Disposition Record Registrar · Signer Precedent Index Registrar · Signer Doctrine Amendment Registrar · Signer Precedent Correction Registrar · Signer Publication Ratification Registrar",
    "focus": "Persona governance, signing-floor hygiene, break-glass recovery, and entitlement design",
  },
  {
    "family": "Operations, Resilience & Security",
    "pathways": "Incident Commander · Corridor Recovery Engineer · Corridor Security Architect · Cross-Border Release Controller · Evidence Escalation Officer · Corridor Continuity Planner · Control Room Duty Officer · Corridor Readiness Evaluator · Service Rollback Steward · Change Freeze Coordinator · Recovery Readiness Governor · Incident Rotation Lead · Service Restoration Marshal · Incident Evidence Marshal · Change Evidence Coordinator · Recovery Handover Coordinator · Incident Recovery Evidence Assessor · Restoration Cutover Readiness Moderator · Recovery Reinstatement Window Assessor · Recovery Command Handover Governor · Recovery Stand-Down Governor · Recovery Residual Risk Assessor · Recovery Re-Open Governor · Recovery Outcome Record Governor · Recovery Doctrine Feedback Governor · Recovery Amendment Control Governor · Recovery Doctrine Correction Governor · Recovery Publication Ratification Governor",
    "focus": "Service continuity, recovery execution, hardening, and secure go-live readiness",
  },
  {
    "family": "Governance, Assurance & Control",
    "pathways": "Compliance Enforcement Officer · Treasury Auditor · Corridor Evidence Analyst · Ledger Assurance Auditor · Sanctions Review Analyst · Settlement Assurance Auditor · Sovereign Release Auditor · Validator Evidence Reviewer · Release Evidence Archivist · Policy Exception Arbiter · Assurance Case Moderator · Control Evidence Custodian · Control Case Archivist · Policy Waiver Registrar · Assurance Escalation Registrar · Policy Challenge Moderator · Assurance Case Escalation Planner · Governance Waiver Scheduling Moderator · Assurance Hearing Docket Governor · Board Hearing Quorum Moderator · Board Alternate Panel Moderator · Board Hearing Close-Out Moderator · Board Seal Integrity Auditor · Board Packet Re-Open Moderator · Board Disposition Record Moderator · Board Precedent Index Moderator · Board Doctrine Amendment Moderator · Board Precedent Withdrawal Moderator · Board Publication Ratification Moderator",
    "focus": "Evidence review, control challenge, assurance, and policy-backed adjudication",
  },
  {
    "family": "DLT, Bridge & Sovereign Architecture",
    "pathways": "Validator Operator · Validator Incident Responder · Bridge Custodian · Bridge Policy Architect · Sovereign Solution Architect · Bridge Incident Commander · Validator Charter Analyst · DLT Recovery Architect · Bridge Settlement Analyst · Bridge Continuity Architect · Quorum Evidence Curator · Bridge Recovery Coordinator · Validator Quorum Coordinator · Bridge Release Assessor · Epoch Transition Steward · Bridge Evidence Auditor · Validator Attestation Coordinator · Bridge Condition Reviewer · Validator Continuity Clerk · Bridge Freeze Marshal · Validator Freeze Coordinator · Bridge Reinstatement Assessor · Validator Re-Entry Assessor · Bridge Exception Case Auditor · Validator Quorum Reinstatement Planner · Bridge Release Exception Governor · Validator Rejoin Evidence Moderator · Bridge Quorum Exception Planner · Validator Quorum Exception Assessor · Bridge Recovery Evidence Governor · Validator Pause Window Assessor · Bridge Release Window Moderator · Validator Reinstatement Window Governor · Bridge Freeze Exit Assessor · Validator Fallback Quorum Governor · Bridge Freeze Relief Assessor · Validator Fallback Exit Assessor · Bridge Freeze Stand-Down Governor · Validator Stability Watch Assessor · Bridge Variance Watch Governor · Validator Stability Re-Open Assessor · Bridge Variance Re-Open Governor · Validator Stability Closure Assessor · Bridge Variance Closure Governor · Validator Stability Precedent Assessor · Bridge Variance Doctrine Feedback Governor · Validator Stability Amendment Assessor · Bridge Variance Amendment Governor · Validator Stability Correction Assessor · Bridge Variance Correction Governor · Validator Stability Publication Ratification Assessor · Bridge Variance Publication Ratification Governor",
    "focus": "Validator duty, bridge governance, anchor continuity, and cross-track architecture",
  },
]

DECISION_SLA_WINDOWS = [
  {
    "lane": "Treasury exception window",
    "ack": "15 minutes from evidence-complete intake",
    "first_review": "60 minutes from intake",
    "decision": "Resolve within 4 hours or before the relevant same-day cut-off",
    "breach": "Escalate to a reserve treasury governor and second reviewer",
  },
  {
    "lane": "Signer revocation docket",
    "ack": "30 minutes from validated withdrawal request",
    "first_review": "4 hours from intake",
    "decision": "Resolve within 1 business day or before the next signer ceremony",
    "breach": "Escalate to a reserve registrar with CES review support",
  },
  {
    "lane": "Restoration cutover window",
    "ack": "10 minutes from restoration proof receipt",
    "first_review": "30 minutes from intake",
    "decision": "Resolve before scheduled cutover or within 2 hours of proof receipt",
    "breach": "Escalate to a second operations governor and control-room lead",
  },
  {
    "lane": "Assurance hearing docket",
    "ack": "4 business hours from evidence-complete filing",
    "first_review": "1 business day from intake",
    "decision": "Resolve 3 business days before the Board cycle or within 2 business days for urgent matters",
    "breach": "Escalate to the Board secretary liaison and reserve moderator",
  },
  {
    "lane": "Validator pause window",
    "ack": "15 minutes from pause request or fault declaration",
    "first_review": "2 hours from intake",
    "decision": "Resolve before the next quorum-significant epoch boundary",
    "breach": "Escalate to the charter office and reserve validator assessor",
  },
  {
    "lane": "Bridge release window",
    "ack": "15 minutes from release-proof intake",
    "first_review": "1 hour from intake",
    "decision": "Resolve before the release window opens or within 2 hours of recovery proof receipt",
    "breach": "Escalate to a sovereign bridge reviewer and cross-ledger command lead",
  },
]

RESERVE_ESCALATION_ROSTERS = [
  {
    "lane": "Treasury reserve surge lane",
    "bench": "Treasury reserve governors, queue and cut-off reviewers",
    "coverage": "1 reserve governor and 1 supporting reviewer for every major cut-off window",
    "trigger": "Activate when same-day treasury surge cases exceed 4 or when two cut-off windows overlap",
    "handoff": "Hand off to the next reserve pair within 6 hours if surge posture remains active",
  },
  {
    "lane": "Signer suspension reserve lane",
    "bench": "Archive-capable signing registrars with CES support",
    "coverage": "2 standby registrars per sovereign signing office",
    "trigger": "Activate when signer-suspension matters exceed 3 active urgent cases or affect live ceremonies",
    "handoff": "Hand off at the next completed suspension docket checkpoint or within 1 business day",
  },
  {
    "lane": "Recovery reinstatement reserve lane",
    "bench": "Control-room reserve leads and recovery governors",
    "coverage": "1 reserve assessor for each 24x7 restoration lane",
    "trigger": "Activate when reinstatement review overlaps a live restoration or rollback window",
    "handoff": "Hand off at the next restoration checkpoint or within 4 hours of continuous surge duty",
  },
  {
    "lane": "Board hearing reserve lane",
    "bench": "Reserve moderators, Board secretariat liaison, evidence custodian",
    "coverage": "1 reserve moderator and 1 liaison for each Board-ready hearing cycle",
    "trigger": "Activate when hearing quorum is at risk or more than 2 urgent Board matters overlap a cycle",
    "handoff": "Hand off at the close of the hearing block or before the next Board calendar session opens",
  },
  {
    "lane": "Validator reinstatement reserve lane",
    "bench": "Charter-office reserve assessors and quorum reviewers",
    "coverage": "1 reserve governor for each validator guild or charter office",
    "trigger": "Activate when more than 2 validator reinstatement matters approach the same epoch boundary",
    "handoff": "Hand off at the next epoch boundary or within 3 hours of continuous quorum duty",
  },
  {
    "lane": "Bridge freeze-exit reserve lane",
    "bench": "Sovereign bridge reviewers with cross-ledger command support",
    "coverage": "1 reserve assessor and 1 cross-ledger reviewer per bridge command cell",
    "trigger": "Activate when freeze-exit review overlaps release-window preparation or cross-ledger recovery",
    "handoff": "Hand off at the next bridge-state checkpoint or within 4 hours of continuous freeze-exit duty",
  },
]

FALLBACK_COMMAND_ROSTERS = [
  {
    "lane": "Treasury reserve handover lane",
    "lead": "Alternate treasury reserve steward with queue reviewer",
    "evidence": "Active surge log, open cut-off position, reserve-bench continuity note",
    "window": "1 operating shift or 8 hours",
    "review": "Review if two consecutive reserve handovers occur without surge contraction",
  },
  {
    "lane": "Signer suspension relief lane",
    "lead": "Relief registrar with CES liaison",
    "evidence": "Suspension chronology, signer restriction state, next action checkpoint",
    "window": "1 business day or until the next completed docket checkpoint",
    "review": "Review if urgent signer restrictions remain open across two relief transfers",
  },
  {
    "lane": "Recovery command handover lane",
    "lead": "Alternate recovery governor with control-room lead",
    "evidence": "Restoration chronology, rollback posture, unresolved safety gate list",
    "window": "1 active restoration block or 6 hours",
    "review": "Review if recovery command changes while major service restoration remains unresolved",
  },
  {
    "lane": "Board alternate panel lane",
    "lead": "Alternate panel moderator with Board secretariat liaison",
    "evidence": "Hearing order, evidence index, recusal and attendance status",
    "window": "1 hearing block or until the session closes",
    "review": "Review if alternate composition affects quorum, recusal posture, or evidence custody",
  },
  {
    "lane": "Validator fallback quorum lane",
    "lead": "Alternate quorum governor with charter-office reviewer",
    "evidence": "Epoch boundary note, validator posture summary, unresolved quorum exceptions",
    "window": "Through the next quorum-significant epoch boundary only",
    "review": "Review if fallback posture persists beyond one epoch or affects ratification integrity",
  },
  {
    "lane": "Bridge freeze relief lane",
    "lead": "Alternate bridge relief assessor with cross-ledger command reviewer",
    "evidence": "Freeze-state chronology, recovery checkpoint, cross-ledger dependency summary",
    "window": "1 bridge-state checkpoint or 6 hours",
    "review": "Review if freeze relief overlaps live release preparation or dual-ledger recovery",
  },
]

STAND_DOWN_THRESHOLDS = [
  {
    "lane": "Treasury reserve stand-down lane",
    "evidence": "Surge case log closed, cut-off queue normalized, reserve handover signed off",
    "window": "1 additional cut-off window after surge contraction",
    "closure": "No overlapping surge triggers and treasury control returned to routine staffing",
    "reopen": "Re-escalate if surge load rebounds before the guarded window closes",
  },
  {
    "lane": "Signer suspension exit lane",
    "evidence": "Final authority state recorded, entitlement updates confirmed, case archive prepared",
    "window": "Until the next signer ceremony or 1 business day",
    "closure": "Signer restored or withdrawn state reflected across all registrar records",
    "reopen": "Re-escalate if signer state changes before archive closure is complete",
  },
  {
    "lane": "Recovery stand-down lane",
    "evidence": "Restoration proof complete, unresolved safety gates reduced to routine operations backlog, handover accepted",
    "window": "1 production watch window or 6 hours",
    "closure": "Control room accepts routine ownership without open degraded-state blockers",
    "reopen": "Re-escalate if service instability returns during the guarded watch window",
  },
  {
    "lane": "Board hearing close-out lane",
    "evidence": "Attendance finalized, evidence index closed, decisions and recusals recorded",
    "window": "1 Board calendar block or until the session packet is sealed",
    "closure": "Hearing record sealed with no unresolved quorum or custody exceptions",
    "reopen": "Re-escalate if post-hearing evidence disputes or quorum defects emerge before seal-off",
  },
  {
    "lane": "Validator fallback-exit lane",
    "evidence": "Quorum restoration note complete, epoch-impact review signed, charter reviewer concurrence recorded",
    "window": "Through one normal epoch after fallback exit",
    "closure": "Validator returns to primary duty with no residual fallback dependency",
    "reopen": "Re-escalate if quorum integrity weakens again before the next stable epoch closes",
  },
  {
    "lane": "Bridge freeze stand-down lane",
    "evidence": "Freeze chronology closed, recovery checkpoint accepted, cross-ledger dependency review complete",
    "window": "1 bridge-state checkpoint after guarded release readiness",
    "closure": "Bridge returns to routine monitored posture without renewed freeze indicators",
    "reopen": "Re-escalate if bridge-state variance or recovery defects recur before closure completes",
  },
]

RESIDUAL_RISK_WATCHLISTS = [
  {
    "lane": "Treasury residual-risk watch lane",
    "trigger": "Reserve stand-down completed after same-day surge overlap or late cut-off rebound",
    "interval": "1 sample at the next cut-off plus daily review for 2 business days",
    "release": "No renewed coverage strain and queue health remains within routine tolerance",
    "reopen": "Re-open if liquidity stress or reserve-trigger conditions recur during the watch interval",
  },
  {
    "lane": "Signer archive-integrity watch lane",
    "trigger": "Signer-suspension exit sealed after urgent authority withdrawal or restoration",
    "interval": "Archive seal review within 1 business day and again before the next signer ceremony",
    "release": "Archived signer state stays consistent across registrar, entitlement, and ceremony records",
    "reopen": "Re-open if signer-state divergence, archive defect, or unsigned closure material appears",
  },
  {
    "lane": "Recovery residual-risk watch lane",
    "trigger": "Recovery stand-down completed after material degradation or rollback activity",
    "interval": "1 sample each watch window for 24 hours and a final close review at the next service checkpoint",
    "release": "No fresh instability signals and aftercare backlog stays within routine operations handling",
    "reopen": "Re-open if degraded-service indicators, rollback pressure, or unresolved recovery defects reappear",
  },
  {
    "lane": "Board seal-integrity watch lane",
    "trigger": "Hearing close-out sealed after urgent quorum, recusal, or evidence-custody sensitivity",
    "interval": "Packet integrity review at the next Board secretariat checkpoint and before archive release",
    "release": "Sealed packet, attendance, and decision index remain internally consistent with no custody disputes",
    "reopen": "Re-open if seal defects, late evidence challenges, or quorum inconsistencies surface",
  },
  {
    "lane": "Validator stability-watch lane",
    "trigger": "Fallback exit completed near a quorum-significant epoch or after repeated quorum stress",
    "interval": "One sample each stable epoch for the next 2 epochs",
    "release": "Validator remains in primary duty with clean quorum metrics and no residual fallback dependency",
    "reopen": "Re-open if quorum weakness, validator instability, or fallback dependency returns before watch expiry",
  },
  {
    "lane": "Bridge variance-watch lane",
    "trigger": "Bridge freeze stand-down completed after recovery variance or dual-ledger dependency stress",
    "interval": "Review at the next bridge-state checkpoint and daily for 2 checkpoints",
    "release": "Cross-ledger state stays aligned and no renewed drift or recovery defects emerge",
    "reopen": "Re-open if bridge-state variance, ledger drift, or guarded-release defects recur",
  },
]

REOPEN_ADJUDICATION_LANES = [
  {
    "lane": "Treasury re-open adjudication lane",
    "threshold": "Residual-risk watch breach with renewed coverage strain, queue distortion, or reserve trigger",
    "recycling": "Return to reserve-exception, queue-control, or liquidity adjudication lane",
    "reentry": "Allowed only if the prior closure record and rebound evidence are both intact",
    "escalate": "Escalate instead if evidence is materially inconsistent or multiple treasury control lanes fail at once",
  },
  {
    "lane": "Signer archive re-open lane",
    "threshold": "Archive defect, signer-state divergence, or unsigned closure material after archive seal",
    "recycling": "Return to signer-suspension, entitlement review, or Board record lane",
    "reentry": "Allowed only if archive chronology still supports a traceable signer-state reconstruction",
    "escalate": "Escalate instead if archive integrity loss creates unresolved authority ambiguity",
  },
  {
    "lane": "Recovery re-open lane",
    "threshold": "Aftercare breach showing renewed instability, rollback pressure, or unresolved recovery defect",
    "recycling": "Return to restoration, cutover readiness, or recovery command lane",
    "reentry": "Allowed only if service chronology remains intact and routine ownership can still be challenged coherently",
    "escalate": "Escalate instead if system instability spans multiple dependent services or breaks prior recovery evidence",
  },
  {
    "lane": "Board packet re-open lane",
    "threshold": "Seal-break request supported by late evidence, custody defect, or quorum challenge",
    "recycling": "Return to hearing docket, packet review, or assurance challenge lane",
    "reentry": "Allowed only if the Board packet can be reconstructed without losing decision chronology",
    "escalate": "Escalate instead if packet integrity cannot be restored or Board quorum posture is impaired",
  },
  {
    "lane": "Validator stability re-open lane",
    "threshold": "Stability-watch breach with renewed quorum weakness, validator churn, or fallback dependency",
    "recycling": "Return to fallback-exit, quorum-exception, or pause-window lane",
    "reentry": "Allowed only if epoch chronology and quorum evidence remain reconcilable",
    "escalate": "Escalate instead if ratification integrity or charter posture is materially weakened",
  },
  {
    "lane": "Bridge variance re-open lane",
    "threshold": "Variance-watch breach with renewed drift, dual-ledger mismatch, or guarded-release defect",
    "recycling": "Return to variance watch, freeze-exit, or bridge recovery lane",
    "reentry": "Allowed only if cross-ledger chronology remains evidence-safe across both ledgers",
    "escalate": "Escalate instead if bridge-state mismatch threatens sovereign release integrity",
  },
]

CLOSURE_RECORD_LANES = [
  {
    "lane": "Treasury closure-record lane",
    "evidence": "Re-open decision, recycled-lane outcome, reserve or queue closure note, and final evidence pack all reconciled",
    "checkpoint": "Treasury closure record signed by the responsible reviewer and supporting registrar",
    "clean": "Treasury chronology shows one final resolved path with no conflicting reserve or queue outcomes",
    "defect": "Re-open if later audit finds unresolved treasury lane conflict, missing closure evidence, or contradictory reserve disposition",
  },
  {
    "lane": "Signer disposition-record lane",
    "evidence": "Final signer state, archive seal, entitlement synchronization proof, and any Board note all aligned",
    "checkpoint": "Registrar certifies that restored or withdrawn authority is permanently reflected across all signer records",
    "clean": "Signer disposition is stable, archive-safe, and traceable through all registrar surfaces",
    "defect": "Re-open if signer-state divergence, archive inconsistency, or unresolved authority ambiguity appears",
  },
  {
    "lane": "Recovery outcome-record lane",
    "evidence": "Final restoration or rollback decision, service-history note, and aftercare outcome all reconciled",
    "checkpoint": "Recovery governor certifies that service outcome history supports later audit and production ownership",
    "clean": "Recovery chronology preserves one stable service outcome with no unresolved operational contradiction",
    "defect": "Re-open if later review finds missing service-history evidence, contradictory rollback logic, or unstable retained state",
  },
  {
    "lane": "Board disposition-record lane",
    "evidence": "Final Board decision record, packet seal status, evidence index, and quorum note all complete",
    "checkpoint": "Moderator certifies that the final disposition record is decision-safe and archive-ready",
    "clean": "Board outcome is stable, sealed, and free of unresolved evidence or quorum contradiction",
    "defect": "Re-open if packet history later conflicts with the sealed disposition or a quorum defect is discovered",
  },
  {
    "lane": "Validator stability closure-record lane",
    "evidence": "Final epoch disposition, fallback or primary-duty note, and charter review evidence all reconciled",
    "checkpoint": "Assessor certifies that validator stability outcome is charter-safe and ratification-ready",
    "clean": "Validator chronology preserves one stable post-review state with no unresolved quorum contradiction",
    "defect": "Re-open if later epoch review finds fallback ambiguity, quorum inconsistency, or missing disposition proof",
  },
  {
    "lane": "Bridge variance closure-record lane",
    "evidence": "Final cross-ledger disposition, freeze or release note, and both-ledger evidence trail all reconciled",
    "checkpoint": "Bridge governor certifies that the closure record is sovereign-safe across both ledgers",
    "clean": "Bridge chronology ends in one stable cross-ledger outcome with no unresolved drift contradiction",
    "defect": "Re-open if later review finds cross-ledger mismatch, missing closure evidence, or unstable release history",
  },
]

PRECEDENT_INDEX_LANES = [
  {
    "lane": "Treasury precedent lane",
    "threshold": "Final closure record complete, outcome evidence stable, and competing treasury lanes fully resolved",
    "routing": "Treasury control standards, reserve handling guidance, and queue-governance doctrine",
    "valid": "Precedent states one clear treasury outcome and cites why alternate lanes were not taken",
    "reject": "Reject if closure evidence is incomplete, internally contradictory, or too corridor-specific to generalize safely",
  },
  {
    "lane": "Signer precedent lane",
    "threshold": "Final signer disposition stable across archive, entitlement, and Board references",
    "routing": "Registrar guidance, signer authority doctrine, and archive handling standards",
    "valid": "Precedent preserves a traceable signer authority outcome with no unresolved registrar contradiction",
    "reject": "Reject if authority chronology is ambiguous or archive integrity remains contested",
  },
  {
    "lane": "Recovery precedent lane",
    "threshold": "Final recovery outcome certified with stable service history and aftercare evidence",
    "routing": "Recovery operating doctrine, cutover standards, and service command guidance",
    "valid": "Precedent preserves one coherent service outcome and a reusable control lesson",
    "reject": "Reject if service history remains unstable, contradictory, or dependent on unresolved local exceptions",
  },
  {
    "lane": "Board precedent lane",
    "threshold": "Final Board disposition sealed with stable evidence index and quorum note",
    "routing": "Hearing moderation doctrine, assurance guidance, and Board handling standards",
    "valid": "Precedent preserves one clear Board outcome and a reusable adjudication lesson",
    "reject": "Reject if quorum, evidence, or seal history remains materially disputed",
  },
  {
    "lane": "Validator precedent lane",
    "threshold": "Final validator closure certified with stable epoch and charter evidence",
    "routing": "Validator doctrine, charter guidance, and ratification review standards",
    "valid": "Precedent preserves a reusable validator stability outcome without unresolved quorum ambiguity",
    "reject": "Reject if epoch chronology, fallback status, or charter interpretation remains disputed",
  },
  {
    "lane": "Bridge precedent lane",
    "threshold": "Final bridge closure certified with stable both-ledger evidence and release history",
    "routing": "Bridge governance doctrine, cross-ledger release standards, and drift handling guidance",
    "valid": "Precedent preserves one reusable cross-ledger outcome with stable doctrine value",
    "reject": "Reject if the matter remains too situational, contradictory across ledgers, or dependent on unresolved drift uncertainty",
  },
]

AMENDMENT_CONTROL_LANES = [
  {
    "lane": "Treasury doctrine amendment lane",
    "threshold": "Stable treasury precedents show a repeated lesson that existing treasury standards cannot express cleanly",
    "routing": "Treasury control standards board, reserve guidance review, and registrar confirmation",
    "ready": "Proposed change cites stable treasury precedent and preserves fail-closed treasury control",
    "block": "Block if precedent support is thin, contradictory, or would loosen treasury safety boundaries",
  },
  {
    "lane": "Signer doctrine amendment lane",
    "threshold": "Stable signer precedents show a repeated lesson that registrar or authority guidance cannot currently encode",
    "routing": "Registrar doctrine review, signer authority guidance update, and governance sign-off",
    "ready": "Proposed change cites stable signer precedents and preserves authority traceability",
    "block": "Block if archive or authority ambiguity remains unresolved or the change would blur signer accountability",
  },
  {
    "lane": "Recovery amendment lane",
    "threshold": "Stable recovery precedents show a repeated lesson that restoration or cutover doctrine cannot currently encode",
    "routing": "Recovery standards review, service command guidance update, and platform concurrence",
    "ready": "Proposed change cites stable recovery precedents and preserves evidence-safe service command",
    "block": "Block if service-history support is weak, locally exceptional, or would weaken rollback discipline",
  },
  {
    "lane": "Board doctrine amendment lane",
    "threshold": "Stable Board precedents show a repeated lesson that hearing or assurance guidance cannot currently encode",
    "routing": "Board doctrine review, assurance guidance update, and moderator sign-off",
    "ready": "Proposed change cites sealed Board precedents and preserves adjudication integrity",
    "block": "Block if precedent support is disputed or the change would weaken quorum, seal, or evidence discipline",
  },
  {
    "lane": "Validator amendment lane",
    "threshold": "Stable validator precedents show a repeated lesson that charter or ratification guidance cannot currently encode",
    "routing": "Charter review, validator doctrine update, and ratification-office concurrence",
    "ready": "Proposed change cites stable validator precedents and preserves epoch-safe governance",
    "block": "Block if quorum or charter ambiguity remains unresolved or the change would blur fallback discipline",
  },
  {
    "lane": "Bridge amendment lane",
    "threshold": "Stable bridge precedents show a repeated lesson that release or drift doctrine cannot currently encode",
    "routing": "Bridge governance review, cross-ledger standards update, and sovereign release concurrence",
    "ready": "Proposed change cites stable bridge precedents and preserves cross-ledger safety boundaries",
    "block": "Block if dual-ledger evidence is contradictory or the change would weaken guarded release standards",
  },
]

CORRECTION_ROUTING_LANES = [
  {
    "lane": "Treasury correction lane",
    "trigger": "A treasury precedent is later shown incomplete, contradictory, or unsafe to generalize",
    "routing": "Treasury control standards, reserve guidance, and queue-governance cleanup routing",
    "clean": "Precedent is withdrawn or corrected and all dependent treasury guidance cites the corrected state",
    "stale": "Stale-precedent persistence exists if active treasury guidance still depends on the invalidated lesson",
  },
  {
    "lane": "Signer correction lane",
    "trigger": "A signer precedent is later shown ambiguous, contradictory, or unsafe to generalize",
    "routing": "Registrar guidance, signer authority doctrine, and archive-handling cleanup routing",
    "clean": "Precedent is withdrawn or corrected and all dependent signer guidance cites the corrected state",
    "stale": "Stale-precedent persistence exists if registrar or signer doctrine still depends on the invalidated lesson",
  },
  {
    "lane": "Recovery correction lane",
    "trigger": "A recovery precedent is later shown unstable, contradictory, or too local to generalize safely",
    "routing": "Recovery doctrine, cutover standards, and service-command cleanup routing",
    "clean": "Precedent is withdrawn or corrected and dependent recovery guidance no longer relies on the unstable lesson",
    "stale": "Stale-precedent persistence exists if service guidance still cites the invalidated lesson",
  },
  {
    "lane": "Board correction lane",
    "trigger": "A Board precedent is later shown disputed, incomplete, or unsafe to teach from",
    "routing": "Hearing moderation doctrine, assurance guidance, and Board-handling cleanup routing",
    "clean": "Precedent is withdrawn or corrected and dependent governance guidance cites the corrected state",
    "stale": "Stale-precedent persistence exists if hearing or assurance guidance still relies on the invalidated lesson",
  },
  {
    "lane": "Validator correction lane",
    "trigger": "A validator precedent is later shown epoch-unstable, contradictory, or unsafe to generalize",
    "routing": "Validator doctrine, charter guidance, and ratification cleanup routing",
    "clean": "Precedent is withdrawn or corrected and dependent validator guidance cites the corrected state",
    "stale": "Stale-precedent persistence exists if charter or ratification guidance still relies on the invalidated lesson",
  },
  {
    "lane": "Bridge correction lane",
    "trigger": "A bridge precedent is later shown cross-ledger contradictory, unstable, or unsafe to generalize",
    "routing": "Bridge governance doctrine, release standards, and drift-handling cleanup routing",
    "clean": "Precedent is withdrawn or corrected and dependent bridge guidance cites the corrected state",
    "stale": "Stale-precedent persistence exists if cross-ledger guidance still relies on the invalidated lesson",
  },
]

PUBLICATION_RATIFICATION_LANES = [
  {
    "lane": "Treasury ratification lane",
    "threshold": "Treasury precedents, amendments, and corrections are all stabilized and publication notes are complete",
    "routing": "Treasury control board, reserve guidance sign-off, and registrar publication release",
    "ready": "Treasury doctrine package is internally consistent and approved for authoritative release",
    "hold": "Hold if any amendment, correction, or reserve-control conflict remains unresolved",
  },
  {
    "lane": "Signer ratification lane",
    "threshold": "Signer precedents, amendments, and corrections are all stabilized and publication notes are complete",
    "routing": "Registrar doctrine sign-off, signer authority guidance approval, and publication release control",
    "ready": "Signer doctrine package is internally consistent and approved for authoritative release",
    "hold": "Hold if any authority, archive, or registrar conflict remains unresolved",
  },
  {
    "lane": "Recovery ratification lane",
    "threshold": "Recovery precedents, amendments, and corrections are all stabilized and publication notes are complete",
    "routing": "Recovery standards sign-off, service-command approval, and publication release control",
    "ready": "Recovery doctrine package is internally consistent and approved for authoritative release",
    "hold": "Hold if any unstable lesson, rollback conflict, or cutover ambiguity remains unresolved",
  },
  {
    "lane": "Board ratification lane",
    "threshold": "Board precedents, amendments, and corrections are all stabilized and publication notes are complete",
    "routing": "Board governance sign-off, assurance guidance approval, and publication release control",
    "ready": "Board doctrine package is internally consistent and approved for authoritative release",
    "hold": "Hold if any hearing, seal, quorum, or evidence conflict remains unresolved",
  },
  {
    "lane": "Validator ratification lane",
    "threshold": "Validator precedents, amendments, and corrections are all stabilized and publication notes are complete",
    "routing": "Charter sign-off, ratification-office approval, and publication release control",
    "ready": "Validator doctrine package is internally consistent and approved for authoritative release",
    "hold": "Hold if any epoch, fallback, charter, or ratification conflict remains unresolved",
  },
  {
    "lane": "Bridge ratification lane",
    "threshold": "Bridge precedents, amendments, and corrections are all stabilized and publication notes are complete",
    "routing": "Bridge governance sign-off, release-standard approval, and publication release control",
    "ready": "Bridge doctrine package is internally consistent and approved for authoritative release",
    "hold": "Hold if any cross-ledger drift, release, or evidence conflict remains unresolved",
  },
]


SECTOR_CROSSWALKS = [
  {
    "sector": "Treasury, Settlement & Liquidity",
    "tracks": "CT · SCR · CES",
    "families": "OPS · ADM · GOV",
    "pathways": "Treasury Operator · Treasury Release Governor · Finality Exception Adjudicator · Settlement Evidence Controller",
    "question": "Who can move value, judge settlement evidence, and close high-risk rail cases safely?",
  },
  {
    "sector": "Identity, Signing & Entitlements",
    "tracks": "IAS · CP · CES",
    "families": "ADM · GOV · TEC",
    "pathways": "Identity & Signing Administrator · Signing Lineage Custodian · Privilege Exception Reviewer · Sovereign Entitlement Architect",
    "question": "Who can govern signer authority, entitlement exceptions, and identity continuity?",
  },
  {
    "sector": "Control Room, Change & Resilience",
    "tracks": "OPS · CP · SCR",
    "families": "OPS · ADM · TEC · GOV",
    "pathways": "Incident Commander · Corridor Readiness Evaluator · Service Rollback Steward · Change Freeze Coordinator",
    "question": "Who holds the floor during alert, freeze, rollback, or go-live windows?",
  },
  {
    "sector": "Governance, Enforcement & Assurance",
    "tracks": "CES · SCR · CT",
    "families": "GOV · ADM",
    "pathways": "Treasury Auditor · Policy Exception Arbiter · Assurance Case Moderator · Release Evidence Archivist",
    "question": "Who can independently challenge evidence and decide whether a case is ready to close?",
  },
  {
    "sector": "Validator, Quorum & Charter",
    "tracks": "VO · LCB",
    "families": "OPS · ADM · TEC · GOV",
    "pathways": "Validator Operator · Validator Charter Analyst · Validator Quorum Coordinator · Epoch Transition Steward",
    "question": "Who can sustain ratification, charter readiness, and epoch-boundary continuity?",
  },
  {
    "sector": "Bridge, Cross-Ledger & Sovereign Release",
    "tracks": "BAS · CES · CT",
    "families": "OPS · ADM · GOV · TEC",
    "pathways": "Bridge Custodian · Bridge Release Assessor · Bridge Recovery Coordinator · Bridge Evidence Auditor",
    "question": "Who can judge bridge-release safety, recovery posture, and cross-ledger proof sufficiency?",
  },
]

INSTITUTION_CROSSWALKS = [
  {
    "institution": "Bank treasury and settlement desk",
    "priority": "Liquidity, release control, exception closure, proof-pack quality",
    "pathways": "Treasury Operator · Liquidity Exception Adjudicator · Settlement Evidence Controller · Finality Exception Adjudicator",
    "lens": "Treasury, settlement, and funding-control desks",
  },
  {
    "institution": "Payment service provider or corridor operator",
    "priority": "Dispatch continuity, cut-off performance, freeze control, go-live safety",
    "pathways": "Correspondent Settlement Operator · Change Freeze Coordinator · Corridor Readiness Evaluator · Recovery Readiness Governor",
    "lens": "Control room, operations, and corridor activation",
  },
  {
    "institution": "Identity authority or signing office",
    "priority": "Signer authority, entitlement exceptions, lineage continuity, ceremony safety",
    "pathways": "Identity & Signing Administrator · Signing Authority Reviewer · Privilege Exception Reviewer · Signing Lineage Custodian",
    "lens": "Registry, signer, and access-control lanes",
  },
  {
    "institution": "Regulator, assurance office, or Board secretariat",
    "priority": "Evidence custody, case moderation, independent challenge, policy posture",
    "pathways": "Treasury Auditor · Control Evidence Custodian · Assurance Case Moderator · Policy Exception Arbiter",
    "lens": "Governance, assurance, and adjudication functions",
  },
  {
    "institution": "Validator consortium or DLT operating guild",
    "priority": "Attestation windows, epoch continuity, charter readiness, quorum integrity",
    "pathways": "Validator Operator · Validator Attestation Coordinator · Validator Quorum Coordinator · Epoch Transition Steward",
    "lens": "Validator operations, charter, and ratification",
  },
  {
    "institution": "Bridge operator or cross-ledger release authority",
    "priority": "Bridge condition challenge, release proof audit, custody, degraded recovery",
    "pathways": "Bridge Custodian · Bridge Condition Reviewer · Bridge Evidence Auditor · Bridge Recovery Coordinator",
    "lens": "Bridge release, recovery, and cross-ledger assurance",
  },
]

EMPLOYMENT_MODEL_CROSSWALKS = [
  {
    "model": "Permanent desk staffing",
    "purpose": "Stable day-to-day ownership of treasury, registry, or governance functions",
    "pathways": "Treasury Reserve Activation Officer · Entitlement Review Registrar · Control Case Archivist · Validator Continuity Clerk",
    "implication": "Favor continuity-heavy pathways with strong evidence custody and routine decision discipline",
  },
  {
    "model": "Shift operations",
    "purpose": "Rotating floor coverage across settlement, control-room, and validator lanes",
    "pathways": "Treasury Operator · Incident Rotation Lead · Control Room Duty Officer · Validator Operator",
    "implication": "Emphasize handover discipline, alert triage, and repeatable operating posture",
  },
  {
    "model": "Secondment",
    "purpose": "Temporary movement of an experienced holder into an adjacent desk or programme",
    "pathways": "Sovereign Solution Architect · Recovery Readiness Governor · Signing Authority Reviewer · Bridge Condition Reviewer",
    "implication": "Prioritize holders with adjacent-bundle strength and cross-programme literacy",
  },
  {
    "model": "Audit rotation",
    "purpose": "Time-bounded independent review assignments inside assurance or registrar functions",
    "pathways": "Treasury Auditor · Assurance Case Moderator · Control Evidence Custodian · Bridge Evidence Auditor",
    "implication": "Require independence, evidence challenge, and traceable record handling",
  },
  {
    "model": "Incident reserve",
    "purpose": "Standby holders who can be called into degraded-state response or governance duty",
    "pathways": "Incident Commander · Change Freeze Coordinator · Epoch Transition Steward · Bridge Freeze Marshal",
    "implication": "Prefer readiness-oriented pathways that can activate quickly under stress",
  },
  {
    "model": "Surge mobilization",
    "purpose": "Short-notice staffing during cut-off spikes, corridor launches, or backlog clearance",
    "pathways": "Correspondent Settlement Operator · Corridor Readiness Evaluator · Liquidity Exception Adjudicator · Validator Attestation Coordinator",
    "implication": "Favor operators who can absorb temporary load without weakening fail-closed controls",
  },
]

COHORT_PACKAGES = [
  {
    "package": "Treasury control cohort",
    "sponsor": "Bank treasury desk, settlement office, corridor finance unit",
    "spine": "Treasury Operator · Treasury Cut-Off Steward · Treasury Reserve Activation Officer · Liquidity Exception Adjudicator",
    "delivery": "Twelve-week operator core plus reserve and adjudication labs",
  },
  {
    "package": "Identity delegation cohort",
    "sponsor": "KoreID registry, signing office, access-governance desk",
    "spine": "Identity & Signing Administrator · Delegated Signing Registrar · Entitlement Review Registrar · Signing Authority Reviewer",
    "delivery": "Registry operations block plus signer-authority case defence",
  },
  {
    "package": "Service restoration cohort",
    "sponsor": "Control room, SRE desk, incident reserve programme",
    "spine": "Control Room Duty Officer · Incident Rotation Lead · Service Restoration Marshal · Recovery Readiness Governor",
    "delivery": "Shift-based simulations plus restoration sequencing exercises",
  },
  {
    "package": "Assurance waiver cohort",
    "sponsor": "Registrar office, policy board secretariat, assurance team",
    "spine": "Corridor Evidence Analyst · Policy Waiver Registrar · Assurance Case Moderator · Control Case Archivist",
    "delivery": "Case-pack moderation, waiver framing, and adjudication drills",
  },
  {
    "package": "Validator continuity cohort",
    "sponsor": "Validator guild, charter office, DLT operations cell",
    "spine": "Validator Operator · Validator Freeze Coordinator · Validator Attestation Coordinator · Validator Continuity Clerk",
    "delivery": "Quorum-window labs plus freeze and re-entry rehearsals",
  },
  {
    "package": "Bridge reinstatement cohort",
    "sponsor": "Bridge operator, cross-ledger release authority, recovery command",
    "spine": "Bridge Custodian · Bridge Freeze Marshal · Bridge Reinstatement Assessor · Bridge Recovery Coordinator",
    "delivery": "Cross-ledger recovery simulation with reinstatement checkpoints",
  },
]

ASSESSOR_ROUTING_VIEWS = [
  {
    "lane": "Treasury release and queue lane",
    "focus": "Cut-off judgement, deferred-queue handling, liquidity-sensitive release",
    "pathways": "Settlement Queue Controller · Treasury Cut-Off Steward · Liquidity Exception Adjudicator · Settlement Control Assessor",
    "question": "Should queued or liquidity-sensitive movement release now, defer, or fail closed?",
  },
  {
    "lane": "Identity authority lane",
    "focus": "Delegated authority, signer substitution, entitlement challenge",
    "pathways": "Delegated Authority Assessor · Delegated Signing Registrar · Entitlement Review Registrar · Signing Authority Reviewer",
    "question": "Is a proposed signer or authority change doctrine-safe to activate?",
  },
  {
    "lane": "Incident restoration lane",
    "focus": "Incident chronology, restoration readiness, return-to-service evidence",
    "pathways": "Incident Evidence Marshal · Service Restoration Marshal · Recovery Readiness Governor · Corridor Readiness Evaluator",
    "question": "Is the incident record complete enough to restore service safely?",
  },
  {
    "lane": "Assurance escalation lane",
    "focus": "Assurance dispute routing, case readiness, waiver and moderator intake",
    "pathways": "Assurance Escalation Registrar · Policy Waiver Registrar · Assurance Case Moderator · Control Evidence Custodian",
    "question": "Is the case ready for formal assurance review or Board escalation?",
  },
  {
    "lane": "Validator re-entry lane",
    "focus": "Validator freeze exit, re-entry proof, quorum-safe resumption",
    "pathways": "Validator Re-Entry Assessor · Validator Freeze Coordinator · Validator Evidence Reviewer · Validator Attestation Coordinator",
    "question": "Can a validator safely re-enter active duty without weakening quorum integrity?",
  },
  {
    "lane": "Bridge exception lane",
    "focus": "Bridge exception audit, reinstatement, freeze-versus-release evidence",
    "pathways": "Bridge Exception Case Auditor · Bridge Reinstatement Assessor · Bridge Freeze Marshal · Bridge Condition Reviewer",
    "question": "Does the bridge case require continued freeze, recovery, or reinstatement?",
  },
]

SPONSOR_PACKAGE_MATRICES = [
  {
    "package": "Treasury exception governance pack",
    "sponsor": "Bank treasury committee, liquidity control office, corridor finance board",
    "spine": "Settlement Queue Controller · Treasury Exception Router · Liquidity Exception Adjudicator · Treasury Release Governor",
    "shape": "16-seat treasury cohort with exception labs, reserve-routing clinic, and adjudication workshop",
    "pricing": "Premium operator cohort plus governance-clinic uplift",
  },
  {
    "package": "Delegated signing assurance pack",
    "sponsor": "KoreID registry, signing office, access-governance lead",
    "spine": "Delegated Authority Assessor · Signing Delegation Custodian · Delegated Signing Registrar · Signing Authority Reviewer",
    "shape": "12-seat registry cohort with delegated-lineage archive workshop and authority-case defence",
    "pricing": "Mid-size registry cohort plus archive add-on",
  },
  {
    "package": "Change evidence continuity pack",
    "sponsor": "Control room, release management office, SRE programme",
    "spine": "Change Evidence Coordinator · Incident Evidence Marshal · Change Freeze Coordinator · Service Restoration Marshal",
    "shape": "Shift-based simulation block with chronology drills, freeze-state records, and restoration evidence rehearsal",
    "pricing": "Operational bundle plus simulation surcharge",
  },
  {
    "package": "Policy challenge adjudication pack",
    "sponsor": "Assurance office, policy board secretariat, registrar function",
    "spine": "Policy Challenge Moderator · Assurance Escalation Registrar · Policy Waiver Registrar · Control Evidence Custodian",
    "shape": "Board-case clinic with moderation lab, challenge-session facilitation, and adjudication-prep archive",
    "pricing": "Assurance bundle plus adjudication retainer",
  },
  {
    "package": "Validator reinstatement planning pack",
    "sponsor": "Validator guild, charter office, DLT continuity programme",
    "spine": "Validator Re-Entry Assessor · Validator Quorum Reinstatement Planner · Validator Freeze Coordinator · Validator Evidence Reviewer",
    "shape": "Quorum-window rehearsal cohort with reinstatement planning pack and charter evidence review",
    "pricing": "Guild continuity bundle",
  },
  {
    "package": "Bridge release exception pack",
    "sponsor": "Bridge operator, cross-ledger release authority, sovereign recovery command",
    "spine": "Bridge Exception Case Auditor · Bridge Release Exception Governor · Bridge Reinstatement Assessor · Bridge Freeze Marshal",
    "shape": "Cross-ledger scenario lab with freeze-versus-release tabletop and sovereign exception review",
    "pricing": "Sovereign bridge premium bundle",
  },
]

ASSESSOR_STAFFING_RATIOS = [
  {
    "lane": "Treasury reserve and release review",
    "population": "Settlement desks, liquidity controllers, treasury exception queues",
    "ratio": "1 assessor per 8 active treasury or settlement operators",
    "reserve": "Maintain 1 additional assessor per major cut-off window",
    "trigger": "Add a second assessor when reserve-trigger cases exceed 3 concurrent matters",
  },
  {
    "lane": "Delegated signing evidence review",
    "population": "Signing office, delegated authority records, entitlement registrars",
    "ratio": "1 assessor per 10 active signing or delegation custodians",
    "reserve": "Keep 1 archive-capable reserve reviewer for every sovereign signing office",
    "trigger": "Add a second reviewer when authority-change backlog exceeds 12 open records",
  },
  {
    "lane": "Recovery and handover review",
    "population": "Control room, restoration marshal rota, change-freeze leads",
    "ratio": "1 assessor per 12 recovery or handover operators",
    "reserve": "Keep 1 reserve lead for every 24x7 control room lane",
    "trigger": "Add a second reviewer when two or more major incidents overlap a live restoration window",
  },
  {
    "lane": "Assurance escalation review",
    "population": "Assurance moderators, waiver registrars, evidence custodians",
    "ratio": "1 assessor per 6 active assurance or challenge roles",
    "reserve": "Keep 1 Board-ready reserve planner for each adjudication office",
    "trigger": "Add a second reviewer when Board-bound cases exceed 2 in the same review cycle",
  },
  {
    "lane": "Validator rejoin review",
    "population": "Validator freeze, re-entry, and charter evidence lanes",
    "ratio": "1 assessor per 5 validator re-entry or evidence moderators",
    "reserve": "Maintain 1 reserve reviewer for every validator guild or charter office",
    "trigger": "Add a second reviewer when quorum-affecting rejoin cases exceed 2 concurrent validators",
  },
  {
    "lane": "Bridge quorum exception review",
    "population": "Bridge release authorities, freeze marshals, cross-ledger exception planners",
    "ratio": "1 assessor per 4 bridge exception or release-governance roles",
    "reserve": "Keep 1 sovereign reserve reviewer for each cross-ledger command cell",
    "trigger": "Add a second reviewer when a bridge case affects both release and validator quorum assumptions",
  },
]

REGISTRAR_CASE_CAPACITY = [
  {
    "lane": "Treasury escalation registry",
    "mix": "Treasury exceptions, reserve triggers, liquidity challenge files",
    "capacity": "18 active cases per registrar",
    "surge": "Trigger surge mode above 24 active cases or 6 same-day cut-off matters",
    "reserve": "Route overflow to a reserve treasury planner and second governance reviewer",
  },
  {
    "lane": "Signing authority registry",
    "mix": "Authority-change cases, delegated-signing records, signer disputes",
    "capacity": "20 active cases per registrar",
    "surge": "Trigger surge mode above 28 open signing cases or 10 authority-change requests in 48 hours",
    "reserve": "Route overflow to archive-capable reserve registrars with CES support",
  },
  {
    "lane": "Recovery evidence registry",
    "mix": "Incident recovery evidence, handover files, restoration case packs",
    "capacity": "16 active cases per registrar",
    "surge": "Trigger surge mode above 22 active cases or 3 major concurrent restorations",
    "reserve": "Route overflow to recovery reserve leads and assign a second evidence assessor",
  },
  {
    "lane": "Assurance scheduling registry",
    "mix": "Waiver calendars, Board-ready case packs, assurance escalations",
    "capacity": "12 active cases per registrar",
    "surge": "Trigger surge mode above 18 active cases or 4 Board-bound matters in a cycle",
    "reserve": "Route overflow to a reserve escalation planner and Board secretary liaison",
  },
  {
    "lane": "Validator quorum registry",
    "mix": "Rejoin cases, quorum exceptions, charter review files",
    "capacity": "10 active cases per registrar",
    "surge": "Trigger surge mode above 14 active cases or 3 quorum-affecting validator matters",
    "reserve": "Route overflow to reserve validator assessors and charter office review",
  },
  {
    "lane": "Bridge recovery registry",
    "mix": "Bridge exceptions, recovery proofs, reinstatement and freeze cases",
    "capacity": "8 active cases per registrar",
    "surge": "Trigger surge mode above 12 active cases or 2 cross-ledger crises affecting release posture",
    "reserve": "Route overflow to sovereign bridge reserve reviewers with dual-lane oversight",
  },
]


def _uri(path: Path) -> str:
    return path.resolve().as_uri()


CREST = _uri(ASSETS / "crest.png")
WORDMARK = _uri(ASSETS / "wordmark.png")
SEAL = _uri(ASSETS / "seal.png")
WATERMARK = _uri(ASSETS / "watermark.png")
HERO_COVER = _uri(HEROES / "atlas-cover.png")
HERO_ACADEMY = _uri(HEROES / "koreacademy.png")
HERO_CHAIN = _uri(HEROES / "korechain-certification.png")
HERO_ROLES = _uri(HEROES / "korenet-certification-roles.png")


# ---------------------------------------------------------------------------
# Shared CSS
# ---------------------------------------------------------------------------

CSS = r"""
@page { size: A3 portrait; margin: 0; }
:root {
  --navy-deep:#061633; --navy:#0a2250; --navy-mid:#12306a;
  --gold-dark:#8c6a1d; --gold:#c8a24c; --gold-light:#eccb6c;
  --ivory:#f7f0d8; --paper:#fbf9f2; --ink:#14213d;
}
* { box-sizing: border-box; }
html, body { margin:0; padding:0; color:var(--ink); background:#fff; }
body {
  font-family:'Source Serif Pro','EB Garamond',Georgia,serif;
  font-size:12.5pt; line-height:1.6;
  -webkit-font-smoothing:antialiased; text-rendering:geometricPrecision;
}
h1,h2,h3,h4,.display,.eyebrow {
  font-family:'Cinzel','Playfair Display',Georgia,serif;
  letter-spacing:0.04em; color:var(--navy-deep); font-weight:700;
}
h1 { font-size:44pt; line-height:1.05; margin:0 0 10mm 0; }
h2 { font-size:26pt; line-height:1.15; margin:0 0 6mm 0; }
h3 { font-size:15pt; line-height:1.2; margin:0 0 4mm 0; }
h4 { font-size:12pt; line-height:1.3; margin:0 0 3mm 0; letter-spacing:0.12em; text-transform:uppercase; color:var(--gold-dark); }
.eyebrow {
  font-size:9pt; letter-spacing:0.28em; color:var(--gold-dark);
  text-transform:uppercase; margin-bottom:5mm;
}
.page {
  position:relative; width:297mm; height:420mm;
  page-break-after:always; break-after:page;
  overflow:hidden;
}
.page.last { page-break-after:auto; break-after:auto; }
.frame-gold {
  position:absolute; inset:14mm;
  border:1.2pt solid var(--gold);
  pointer-events:none;
}
.frame-gold::after {
  content:""; position:absolute; inset:3mm;
  border:0.3pt solid var(--gold-light); opacity:0.55;
}
.corners span {
  position:absolute; width:6mm; height:6mm; border:1.2pt solid var(--gold);
}
.corners .tl { top:10mm; left:10mm; border-right:none; border-bottom:none; }
.corners .tr { top:10mm; right:10mm; border-left:none; border-bottom:none; }
.corners .bl { bottom:10mm; left:10mm; border-right:none; border-top:none; }
.corners .br { bottom:10mm; right:10mm; border-left:none; border-top:none; }

/* ---------- Cover ---------- */
.cover {
  color:var(--ivory);
  background:
    radial-gradient(ellipse at 50% 22%, rgba(200,162,76,0.28) 0%, rgba(10,34,80,0) 55%),
    linear-gradient(180deg, var(--navy-mid) 0%, var(--navy) 42%, var(--navy-deep) 100%);
}
.cover .frame-gold { border-color: var(--gold-light); }
.cover .corners span { border-color: var(--gold-light); }
.cover h1, .cover h2, .cover h3 { color: var(--ivory); }
.cover .crest {
  position:absolute; top:36mm; left:50%; transform:translateX(-50%);
  width:62mm; height:auto;
}
.cover .title {
  position:absolute; top:116mm; left:0; right:0; text-align:center;
}
.cover .title .display {
  font-size:52pt; letter-spacing:0.10em; color:var(--ivory);
  font-weight:500; line-height:1.05;
}
.cover .title .display.small { font-size:26pt; letter-spacing:0.18em; margin-top:4mm; color:var(--gold-light); }
.cover .title .sub {
  font-size:13pt; letter-spacing:0.32em; color:var(--gold-light);
  margin-top:8mm; text-transform:uppercase;
}
.cover .hero {
  position:absolute; left:50%; top:196mm; transform:translateX(-50%);
  width:228mm; height:auto; border:1pt solid var(--gold-light);
  box-shadow:0 0 30mm rgba(0,0,0,0.35);
}
.cover .footer {
  position:absolute; bottom:22mm; left:0; right:0; text-align:center;
  color:var(--ivory); letter-spacing:0.28em; font-size:10pt;
}
.cover .seal {
  position:absolute; bottom:30mm; right:26mm; width:32mm; height:auto;
  opacity:0.9;
}

/* ---------- Interior page chrome ---------- */
.page.interior {
  background: var(--paper);
  padding: 32mm 28mm 28mm 28mm;
}
.page.interior header.run {
  position:absolute; top:14mm; left:28mm; right:28mm;
  display:flex; justify-content:space-between; align-items:center;
  color:var(--navy); font-size:9pt; letter-spacing:0.28em;
  text-transform:uppercase;
  border-bottom:0.3pt solid var(--gold);
  padding-bottom:4mm;
}
.page.interior footer.run {
  position:absolute; bottom:14mm; left:28mm; right:28mm;
  display:flex; justify-content:space-between; align-items:center;
  color:var(--navy); font-size:9pt; letter-spacing:0.28em;
  text-transform:uppercase;
  border-top:0.3pt solid var(--gold);
  padding-top:4mm;
}
.page.interior .content { position:relative; z-index:2; }
.page.interior .bg-seal {
  position:absolute; bottom:40mm; right:-60mm;
  width:340mm; height:auto; opacity:0.05; pointer-events:none;
  z-index:0;
}

/* ---------- Typography blocks ---------- */
.pull {
  font-family:'Playfair Display',Georgia,serif; font-style:italic;
  font-size:17pt; line-height:1.35; color:var(--navy);
  border-left:2pt solid var(--gold); padding:4mm 0 4mm 8mm;
  margin:8mm 0;
}
.lede {
  font-family:'Source Serif Pro',Georgia,serif;
  font-size:13.5pt; line-height:1.55; color:var(--navy-deep);
  margin:0 0 6mm 0;
}
p { margin: 0 0 4mm 0; }
ul { margin: 0 0 4mm 6mm; }
li { margin: 0 0 2mm 0; }

.two-col { column-count:2; column-gap:10mm; }
.three-col { column-count:3; column-gap:8mm; }

.kicker {
  display:inline-block; padding:2mm 5mm;
  background:var(--navy); color:var(--gold-light);
  letter-spacing:0.28em; font-size:9pt; text-transform:uppercase;
  margin-bottom:6mm;
}

/* ---------- Tables ---------- */
table {
  width:100%; border-collapse:collapse; margin:4mm 0 8mm 0;
  font-size:11pt;
}
th, td {
  text-align:left; padding:3mm 4mm; border-bottom:0.3pt solid var(--gold);
  vertical-align:top;
}
th {
  background:var(--navy); color:var(--gold-light);
  font-family:'Cinzel',serif; letter-spacing:0.12em;
  font-size:9pt; text-transform:uppercase;
}

/* ---------- Unit card ---------- */
.unit {
  border:0.5pt solid var(--gold);
  background:#fff;
  padding:10mm 10mm 8mm 10mm;
  margin-bottom:8mm;
}
.unit .unit-head {
  display:flex; justify-content:space-between; align-items:baseline;
  margin-bottom:3mm; padding-bottom:3mm;
  border-bottom:0.3pt solid var(--gold-light);
}
.unit .unit-head .cred {
  font-family:'Cinzel',serif; font-size:11pt;
  letter-spacing:0.22em; color:var(--gold-dark);
}
.unit .unit-head .ref {
  font-family:'JetBrains Mono',monospace; font-size:9.5pt;
  color:var(--navy);
}
.unit h3 {
  font-size:17pt; margin:0 0 4mm 0; color:var(--navy-deep);
}
.unit .para {
  font-size:11.5pt; line-height:1.55; color:var(--ink);
  margin: 0 0 4mm 0;
}
.unit .facts {
  display:grid; grid-template-columns:1fr 1fr; gap:3mm 8mm;
  font-size:10pt; margin:4mm 0;
}
.unit .facts .label {
  font-family:'Cinzel',serif; font-size:8.5pt;
  letter-spacing:0.16em; text-transform:uppercase;
  color:var(--gold-dark); margin-bottom:1mm;
}
.unit .facts .val {
  font-size:10.5pt; color:var(--navy); line-height:1.4;
}
.unit .facts li { font-size:9.5pt; line-height:1.4; }
.unit .topics { margin-top:4mm; }
.unit .topics .label {
  font-family:'Cinzel',serif; font-size:8.5pt;
  letter-spacing:0.16em; text-transform:uppercase;
  color:var(--gold-dark); margin-bottom:2mm;
}
.unit .topics ul {
  column-count:2; column-gap:8mm; margin:0;
  font-size:10pt; line-height:1.45;
}

/* ---------- Track intro ---------- */
.track-hero {
  background:linear-gradient(135deg, var(--navy-deep) 0%, var(--navy) 70%);
  color:var(--ivory); padding:18mm 16mm;
  border:1pt solid var(--gold); margin-bottom:6mm;
}
.track-hero .code {
  font-family:'Cinzel',serif; font-size:11pt;
  letter-spacing:0.28em; color:var(--gold-light); text-transform:uppercase;
  margin-bottom:3mm;
}
.track-hero h2 { color:var(--ivory); font-size:30pt; margin-bottom:4mm; }
.track-hero .tagline {
  font-family:'Playfair Display',Georgia,serif; font-style:italic;
  font-size:16pt; color:var(--gold-light); line-height:1.4;
  margin-bottom:4mm;
}
.track-hero .pillars { font-size:10.5pt; line-height:1.55; color:var(--ivory); }
.track-hero .pillars ul { margin-left:5mm; }
.track-hero .pillars li { margin-bottom:1.5mm; }

/* ---------- Credential ladder ---------- */
.ladder {
  display:grid; grid-template-columns:repeat(5, 1fr); gap:6mm;
  margin:6mm 0 10mm 0;
}
.ladder .rung {
  background:#fff; border:0.5pt solid var(--gold);
  padding:6mm 5mm; text-align:center;
  position:relative;
}
.ladder .rung .lvl-code {
  font-family:'Cinzel',serif; font-size:14pt; letter-spacing:0.2em;
  color:var(--gold-dark); margin-bottom:2mm;
}
.ladder .rung .lvl-name {
  font-family:'Cinzel',serif; font-size:13pt;
  color:var(--navy-deep); margin-bottom:2mm;
}
.ladder .rung .lvl-tag {
  font-size:9.5pt; line-height:1.35; color:var(--ink);
  min-height:18mm;
}
.ladder .rung .lvl-dur {
  margin-top:3mm; font-size:9pt; color:var(--gold-dark);
  font-family:'Cinzel',serif; letter-spacing:0.14em;
  padding-top:2mm; border-top:0.3pt solid var(--gold-light);
}

/* ---------- Programme overview ---------- */
.programmes {
  display:grid; grid-template-columns:1fr; gap:6mm;
  margin: 4mm 0 8mm 0;
}
.programmes .prog {
  border:0.5pt solid var(--gold); padding:8mm 10mm; background:#fff;
  display:grid; grid-template-columns: 90mm 1fr; gap:10mm;
}
.programmes .prog img {
  width:90mm; height:90mm; object-fit:cover; border:0.5pt solid var(--gold-light);
}
.programmes .prog h3 { font-size:18pt; margin-bottom:2mm; }
.programmes .prog .cnt { color:var(--gold-dark); font-family:'Cinzel',serif; font-size:10pt; letter-spacing:0.18em; margin-bottom:3mm;}
.programmes .prog p { font-size:11.5pt; line-height:1.55; color:var(--ink); margin-bottom:3mm; }

/* ---------- Pathway diagram ---------- */
.pathway {
  margin: 6mm 0;
  background:#fff; border:0.5pt solid var(--gold); padding:8mm;
}
.pathway .row {
  display:grid; grid-template-columns:32mm repeat(5, 1fr) 32mm; gap:2mm;
  align-items:center; margin-bottom:3mm;
}
.pathway .row .head {
  font-family:'Cinzel',serif; font-size:9pt; letter-spacing:0.16em;
  color:var(--gold-dark); text-transform:uppercase; padding:2mm;
}
.pathway .row .cell {
  background:var(--paper); border:0.3pt solid var(--gold-light);
  padding:3mm; text-align:center;
}
.pathway .row .cell.hdr {
  background:var(--navy); color:var(--gold-light);
  font-family:'Cinzel',serif; letter-spacing:0.14em;
  font-size:9pt; text-transform:uppercase;
}
.pathway .row .cell .code {
  font-family:'JetBrains Mono',monospace; font-size:9pt; color:var(--navy);
}
.pathway .row .cell .ttl {
  font-size:9.5pt; color:var(--navy-deep); line-height:1.3;
  margin-top:1.5mm;
}
"""


# ---------------------------------------------------------------------------
# Per-unit course narrative
# ---------------------------------------------------------------------------

LEVEL_NARRATIVE: dict[str, str] = {
    "associate": (
        "An induction-grade unit that establishes sovereign platform literacy and "
        "doctrinal grounding across the track's anchor modules. Candidates learn "
        "the canonical shapes of the track's subsystems, can read and reproduce "
        "the core evidence envelopes, and can describe the track's regulatory "
        "posture at a working level. The cohort is assessed predominantly on "
        "written examination supplemented by a supervised corridor exercise."
    ),
    "practitioner": (
        "An operational unit that builds on the Associate grounding with live "
        "corridor responsibility. Candidates execute end-to-end flows under "
        "supervision, operate the track's runbooks, reconcile evidence across "
        "the five-ledger stack, and participate in incident triage. Assessment "
        "shifts toward laboratory competence and short-form case defence."
    ),
    "engineer": (
        "A design-grade unit that covers system-level hardening, capacity "
        "planning, cryptographic hygiene, and regulatory anchoring. Candidates "
        "design new corridor shapes, harden existing ones against a named threat "
        "model, and ratify the track's policy bundles. Assessment weights are "
        "balanced between laboratory build-work and a written design paper."
    ),
    "architect": (
        "A doctrine-grade unit that licenses the candidate to set and ratify "
        "cross-track sovereign design. Candidates author and defend a sovereign "
        "design document, sit as co-owner on a corridor, and chair at least one "
        "control-plane rotation. Assessment leans on oral defence (viva) and "
        "ratified design artefacts."
    ),
    "sovereign-auditor": (
        "The independent conscience of the Kore Nation. Candidates receive "
        "institutional authority to audit any corridor, any module, any operator "
        "quorum decision, and to publish findings into the sovereign record. "
        "Assessment is weighted heavily on case defence and requires a signed "
        "Bond-of-Honour re-affirmation before the cohort begins."
    ),
    "orientation": (
        "A role-family orientation unit. Candidates receive the doctrinal, "
        "governance, and operating posture of their role family; the unit does "
        "not confer a technical credential but is a mandatory pre-condition for "
        "every role in the family prior to taking up sovereign-corridor duty."
    ),
}


def unit_paragraph(unit: Unit) -> str:
    base = LEVEL_NARRATIVE.get(unit.level_key, LEVEL_NARRATIVE["associate"])
    track = unit.track
    anchors = ", ".join(track.anchor_modules[:3])
    pillar_suffix = track.doctrinal_pillars[0] if track.doctrinal_pillars else ""
    tail = (
        f" Within the {track.name} track, this level is anchored on "
        f"{anchors} and grounded in the sovereign operating doctrine "
        f"(“{pillar_suffix.rstrip('.')}”)."
    )
    return base + tail


def unit_topics(unit: Unit, count: int = 8) -> list[str]:
    """Distil topics covered from track.concepts + doctrinal_pillars."""
    topics: list[str] = []
    topics.extend(
        unit.track.doctrinal_pillars[: min(3, len(unit.track.doctrinal_pillars))]
    )
    for name, desc in unit.track.concepts[: max(0, count - len(topics))]:
        topics.append(f"{name} — {desc}")
    return topics[:count]


def unit_duration(unit: Unit) -> str:
    if unit.level_key == "orientation":
        return "2 weeks · 30 contact hours · 40 self-study hours"
    lvl = unit.level
    return (
        f"{lvl['duration_weeks']} weeks · {lvl['contact_hours']} contact hours"
        f" · {lvl['self_study_hours']} self-study hours"
    )


def unit_prerequisites(unit: Unit) -> list[str]:
    if unit.level_key == "orientation":
        return [
            "KoreID enrolment (CitizenOnly or higher)",
            "Signed Bond-of-Honour on file",
            "Role-family offer or secondment on record",
        ]
    return unit.level["prerequisites"]


def unit_assessment(unit: Unit) -> str:
    if unit.level_key == "orientation":
        return "Pass / fail — attendance + signed attestation (no graded components)"
    lvl = unit.level
    return (
        f"Written {lvl['written_weight']}% · Laboratory {lvl['lab_weight']}%"
        f" · Viva {lvl['viva_weight']}% — pass {lvl['pass_threshold']}%,"
        f" distinction {lvl['distinction_threshold']}%"
    )


# ---------------------------------------------------------------------------
# Page building blocks
# ---------------------------------------------------------------------------


def _page(
    interior: bool, body: str, running: str = "", pageno: str = "", last: bool = False
) -> str:
    cls = "page interior" if interior else "page cover"
    if last:
        cls += " last"
    frame = (
        '<div class="frame-gold"></div>'
        '<div class="corners"><span class="tl"></span><span class="tr"></span>'
        '<span class="bl"></span><span class="br"></span></div>'
    )
    if interior:
        head = (
            f'<header class="run"><span>{html.escape(running)}</span>'
            f"<span>Kore Nation · Course & Certification Prospectus</span></header>"
        )
        foot = (
            f'<footer class="run"><span>Kore Collective (Pty) Ltd · Reg. 2020/118214/07</span>'
            f"<span>{html.escape(pageno)}</span></footer>"
        )
        seal = f'<img class="bg-seal" src="{SEAL}"/>'
        return (
            f'<section class="{cls}">{frame}{head}{seal}'
            f'<div class="content">{body}</div>{foot}</section>'
        )
    return f'<section class="{cls}">{frame}{body}</section>'


# ---------------------------------------------------------------------------
# Content pages
# ---------------------------------------------------------------------------


def cover_page() -> str:
    body = f"""
      <img class="crest" src="{CREST}"/>
      <div class="title">
        <div class="display">KORE NATION</div>
        <div class="display small">ACADEMY</div>
        <div class="sub">Course &amp; Certification Prospectus</div>
      </div>
      <img class="hero" src="{HERO_COVER}"/>
      <div class="footer">Sovereign Edition · 2026 · Kore Collective (Pty) Ltd · Reg. 2020/118214/07</div>
    """
    return _page(False, body)

def foreword_page() -> str:
    body = """
      <div class="kicker">Foreword</div>
      <h1>A Sovereign Academy for a Sovereign Ecosystem</h1>
      <p>The academy rests on a five-rung credential ladder — <strong>Associate → Practitioner → Engineer → Architect → Sovereign Auditor</strong> — that is portable across the three sovereign programmes and all twelve technical tracks. Candidates are not taught about the Kore Nation in abstraction; they are taught the exact subsystems they will later operate — KoreNet.API, KoreVault, RailSync, LICK, KoreID, KoreChain, Sentinel, Hummingbird, KORS.GoLive and the remainder of the module catalogue — under the sovereign operating posture every corridor in production enforces.</p>
      <p class="pull">“Doctrine is the ligament of sovereignty. A credential that is not anchored to live production is ornamental; the Kore Nation does not grant ornamental credentials.”</p>
      <p>Alongside the technical programmes, the academy issues <em>Role-Family Orientations</em> for the four sovereign role families — Technical, Administrative, Governance and Operations — which are mandatory pre-conditions for every role prior to taking up corridor duty. Orientation units are not graded, but an Orientation without a signed Bond-of-Honour is not valid.</p>
      <p>Every unit is continuously re-anchored. If the production codebase advances, the corresponding unit's syllabus, handbook, laboratory runbook, examination bank and case defence scenarios advance with it. Holders of an expired re-attestation are not holders of a live credential; the academy publishes its re-attestation cadence with the same discipline as its primary instruction.</p>
    """
    return _page(True, body, running="Foreword", pageno="I")


def ladder_page() -> str:
    rungs = ""
    for key in [
        "associate",
        "practitioner",
        "engineer",
        "architect",
        "sovereign-auditor",
    ]:
        lvl = LEVELS[key]
        rungs += f"""
          <div class="rung">
            <div class="lvl-code">{html.escape(lvl['code'])}</div>
            <div class="lvl-name">{html.escape(lvl['name'])}</div>
            <div class="lvl-tag">{html.escape(lvl['tagline'])}</div>
            <div class="lvl-dur">{lvl['duration_weeks']}w · {lvl['contact_hours']}h</div>
          </div>
        """
    body = f"""
      <div class="kicker">Credential Ladder</div>
      <h1>Five Rungs of Sovereign Competence</h1>
      <p class="lede">Every Kore Nation technical credential is a rung on one of twelve tracks. The ladder climbs from induction-grade sovereign literacy to the independent-audit authority of the Sovereign Auditor. Tracks are portable within a programme; cross-walk pathways are published for candidates migrating between programmes.</p>
      <div class="ladder">{rungs}</div>
      <table>
        <thead>
          <tr><th>Rung</th><th>Bloom ceiling</th><th>Written / Lab / Viva</th><th>Pass</th><th>Distinction</th></tr>
        </thead>
        <tbody>
          {"".join(
              f"<tr><td>{html.escape(LEVELS[k]['name'])}</td>"
              f"<td>{html.escape(LEVELS[k]['bloom_ceiling'])}</td>"
              f"<td>{LEVELS[k]['written_weight']}% / {LEVELS[k]['lab_weight']}% / {LEVELS[k]['viva_weight']}%</td>"
              f"<td>{LEVELS[k]['pass_threshold']}%</td>"
              f"<td>{LEVELS[k]['distinction_threshold']}%</td></tr>"
              for k in ["associate","practitioner","engineer","architect","sovereign-auditor"]
          )}
        </tbody>
      </table>
      <p class="pull">Every rung re-attests on a published cadence. A credential without a current attestation on the Kore Society ledger is not a live credential, regardless of how it was originally earned.</p>
    """
    return _page(True, body, running="Credential Ladder", pageno="II")


def programmes_page() -> str:
    ka_count = sum(1 for u in UNITS if u.programme == "kore-academy")
    dlt_count = sum(1 for u in UNITS if u.programme == "korechain-dlt")
    rf_count = sum(1 for u in UNITS if u.programme == "role-family")
    body = f"""
      <div class="kicker">Programmes at a Glance</div>
      <h1>Three Programmes, One Ecosystem</h1>
      <p class="lede">The academy credentials three institutional populations: the operators of the sovereign gateway (Kore Academy), the validators and architects of the sovereign ledger (KoreChain-DLT), and the four sovereign role families that staff every Kore Nation operating surface. The three programmes share a single credential ladder and a single evidence discipline, but each carries its own doctrinal centre of gravity.</p>
      <div class="programmes">
        <div class="prog">
          <img src="{HERO_ACADEMY}"/>
          <div>
            <h3>Kore Academy</h3>
            <div class="cnt">{ka_count} units · 7 tracks · 5 levels</div>
            <p>The institutional programme for operators of the sovereign gateway and its orchestration plane. Seven tracks — Core Platform, Identity &amp; Signing, Corridor Technology, Liquidity &amp; Cross-Border, Compliance &amp; Evidence, Operations &amp; Observability, Security &amp; Continuity — cover every working surface of KoreNet.API, KoreVault, RailSync, LICK, KoreID, Sentinel, Hummingbird and KORS.GoLive.</p>
            <p>Kore Academy credentials are the operational licence to sit on a sovereign control plane; they are the pre-condition for every console, every break-glass procedure, and every rail-connector operator seat.</p>
          </div>
        </div>
        <div class="prog">
          <img src="{HERO_CHAIN}"/>
          <div>
            <h3>KoreChain-DLT</h3>
            <div class="cnt">{dlt_count} units · 5 tracks + Sovereign Validator Charter</div>
            <p>The distributed-ledger programme for validators, bridge operators, DLT-application architects, blockchain-assurance auditors and mining-token operators. Covers Ethereum / Besu consortium topology, Bitcoin-fiat relay, atomic swap, double-anchoring, proof-of-authority rotation, and sovereign validator charter duties.</p>
            <p>The <strong>Sovereign Validator Charter</strong> is an institutional credential on the DLT-Validator-Operations track at Architect tier, gated behind an operator-quorum nomination and a Kore Society ratification.</p>
          </div>
        </div>
        <div class="prog">
          <img src="{HERO_ROLES}"/>
          <div>
            <h3>Role Family Orientations</h3>
            <div class="cnt">{rf_count} units · 4 orientations · ungraded, mandatory</div>
            <p>The four sovereign role families — Technical (TEC), Administrative (ADM), Governance (GOV), Operations (OPS) — carry mandatory orientation units that ground every new entrant in doctrine, evidence discipline and Bond-of-Honour obligations before they take up corridor duty.</p>
            <p>Orientation is not graded, but an orientation without a signed Bond-of-Honour is not valid. Holders of a technical credential who change role family re-sit the orientation for the new family.</p>
          </div>
        </div>
      </div>
    """
    return _page(True, body, running="Programmes at a Glance", pageno="III")


def contents_page(entries: list[tuple[str, str]]) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(code)}</td><td>{html.escape(title)}</td></tr>"
        for code, title in entries
    )
    body = f"""
      <div class="kicker">Contents</div>
      <h1>Index</h1>
      <p class="lede">An auditable table of contents for the full academy catalogue. Entries are ordered programme → track → level, matching the canonical ordering in the curriculum matrix.</p>
      <table>
        <thead><tr><th style="width:90mm;">Reference</th><th>Unit</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    """
    return _page(True, body, running="Contents", pageno="IV")


def track_intro_page(track: Track, programme_label: str, pageno: int) -> str:
    pillars = "".join(f"<li>{html.escape(p)}</li>" for p in track.doctrinal_pillars)
    anchors = ", ".join(track.anchor_modules)
    anchors_html = html.escape(anchors)
    regulatory = "".join(f"<li>{html.escape(r)}</li>" for r in track.regulatory_anchors)
    body = f"""
      <div class="kicker">{html.escape(programme_label)} · Track {html.escape(track.code)}</div>
      <div class="track-hero">
        <div class="code">Track {html.escape(track.code)} · {html.escape(track.slug)}</div>
        <h2>{html.escape(track.name)}</h2>
        <div class="tagline">{html.escape(track.tagline)}</div>
        <div class="pillars">
          <h4 style="color:var(--gold-light);">Doctrinal Pillars</h4>
          <ul>{pillars}</ul>
        </div>
      </div>
      <h3>Anchor Modules</h3>
      <p>{anchors_html}</p>
      <h3>Regulatory Anchors</h3>
      <ul>{regulatory}</ul>
      <h3>Concept Spine</h3>
      <p class="lede">{"The concept spine below is the family&#8217;s non-negotiable vocabulary. Every orientation candidate is assessed against their ability to explain, articulate and embody these concepts in the exact language used by the sovereign operating doctrine." if "orientation" in track.levels and len(track.levels) == 1 else "The concept spine below is the track&#8217;s non-negotiable vocabulary. Every unit in the track — from Associate to Sovereign Auditor — is assessed against its ability to explain, apply and defend these concepts in the exact language used by the production codebase."}</p>
      <table>
        <thead><tr><th>Concept</th><th>Canonical description</th></tr></thead>
        <tbody>
          {"".join(f"<tr><td>{html.escape(n)}</td><td>{html.escape(d)}</td></tr>" for n,d in track.concepts[:16])}
        </tbody>
      </table>
    """
    return _page(
        True, body, running=f"{programme_label} · {track.name}", pageno=str(pageno)
    )


def unit_card_page(unit: Unit, programme_label: str, pageno: int) -> str:
    para = unit_paragraph(unit)
    topics = unit_topics(unit, count=10)
    duration = unit_duration(unit)
    prerequisites = unit_prerequisites(unit)
    assessment = unit_assessment(unit)
    anchors = ", ".join(unit.track.anchor_modules)

    topics_html = "".join(f"<li>{html.escape(t)}</li>" for t in topics)
    prereq_html = "".join(f"<li>{html.escape(p)}</li>" for p in prerequisites)

    level_name = (
        unit.level["name"] if unit.level_key != "orientation" else "Orientation"
    )
    level_tag = (
        unit.level["tagline"]
        if unit.level_key != "orientation"
        else "Role-family induction; mandatory pre-condition to corridor duty."
    )

    body = f"""
      <div class="kicker">{html.escape(programme_label)} · Unit</div>
      <h2>{html.escape(unit.track.name)} — {html.escape(level_name)}</h2>
      <p class="lede">{html.escape(level_tag)}</p>

      <div class="unit">
        <div class="unit-head">
          <span class="cred">{html.escape(unit.credential_code)}</span>
          <span class="ref">{html.escape(unit.reference)}</span>
        </div>
        <h3>{html.escape(unit.title)}</h3>
        <p class="para">{html.escape(para)}</p>

        <div class="facts">
          <div>
            <div class="label">Duration</div>
            <div class="val">{html.escape(duration)}</div>
          </div>
          <div>
            <div class="label">Assessment</div>
            <div class="val">{html.escape(assessment)}</div>
          </div>
          <div>
            <div class="label">Prerequisites</div>
            <ul class="val">{prereq_html}</ul>
          </div>
          <div>
            <div class="label">Anchor Modules</div>
            <div class="val">{html.escape(anchors)}</div>
          </div>
        </div>

        <div class="topics">
          <div class="label">Topics Covered</div>
          <ul>{topics_html}</ul>
        </div>
      </div>

      <p class="pull">Artefact pack per unit: 01 · Syllabus &nbsp; 02 · Student Handbook &nbsp; 03 · Laboratory Corridor Runbook &nbsp; 04 · Mock Examination Bank &nbsp; 05 · Case Defence Scenarios &nbsp; 06 · Instructor Facilitator Guide.</p>
    """
    return _page(
        True,
        body,
        running=f"{programme_label} · {unit.track.name} · {level_name}",
        pageno=str(pageno),
    )


def pathway_page(programme: str, label: str, tracks: list[Track], pageno: int) -> str:
    """Renders a per-programme certification pathway grid."""
    rows = ""
    for track in tracks:
        cells = ""
        for lvl_key in [
            "associate",
            "practitioner",
            "engineer",
            "architect",
            "sovereign-auditor",
        ]:
            if lvl_key not in track.levels:
                cells += '<div class="cell">—</div>'
                continue
            lvl = LEVELS[lvl_key]
            prefix = (
                "KN"
                if programme == "kore-academy"
                else "KN-DLT" if programme == "korechain-dlt" else "KN-RF"
            )
            if programme == "kore-academy":
                cred = f"KN-{lvl['code']}-{track.code}"
            elif programme == "korechain-dlt":
                cred = f"KN-{lvl['code']}-DLT-{track.code}"
            else:
                cred = f"KN-RF-{track.code}"
            cells += (
                '<div class="cell">'
                f'<div class="code">{html.escape(cred)}</div>'
                f'<div class="ttl">{html.escape(track.name[:24])}</div>'
                "</div>"
            )
        rows += f"""
          <div class="row">
            <div class="head">{html.escape(track.code)} · {html.escape(track.name[:22])}</div>
            {cells}
            <div class="head">{html.escape(track.name[:22])}</div>
          </div>
        """

    header_row = """
      <div class="row">
        <div class="head">Track</div>
        <div class="cell hdr">Associate</div>
        <div class="cell hdr">Practitioner</div>
        <div class="cell hdr">Engineer</div>
        <div class="cell hdr">Architect</div>
        <div class="cell hdr">Sovereign Auditor</div>
        <div class="head">Track</div>
      </div>
    """
    body = f"""
      <div class="kicker">Pathways</div>
      <h1>{html.escape(label)} — Certification Pathway</h1>
      <p class="lede">The pathway grid below reads left to right: a candidate climbs the ladder at the pace the sovereign operating doctrine and the candidate's employer agree. Gaps (—) indicate a level not offered in that track (for example, Role-Family Orientations are ungraded single units and do not climb the ladder).</p>
      <div class="pathway">
        {header_row}
        {rows}
      </div>
      <p>Cross-track mobility: a holder of an Engineer credential in one track may challenge the Practitioner-grade paper in an adjacent track with a waived prerequisite chain, subject to anchor-module overlap and the Kore Society registrar's ratification.</p>
      <p>Cross-programme mobility: holders of a <em>Kore Academy — Architect (any track)</em> credential may challenge <em>KoreChain-DLT — Practitioner (any track)</em> directly, and vice-versa, provided the candidate has at least twelve months of corridor tenure on the adjacent programme.</p>
    """
    return _page(True, body, running=f"Pathway · {label}", pageno=str(pageno))


def named_pathways_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['issuer'])}</td>"
        f"<td>{html.escape(item['pathway'])}</td>"
        f"<td>{html.escape(item['anchor'])}</td>"
        f"<td>{html.escape(item['combination'])}</td>"
        f"<td>{html.escape(item['bundle'])}</td>"
        f"<td>{html.escape(item['placement'])}</td></tr>"
        for item in NAMED_PATHWAYS
    )
    body = f"""
      <div class="kicker">Named Pathways</div>
      <h1>Named Pathways &amp; Course Combinations</h1>
      <p class="lede">The ladder grids show the constitutional credential matrix. The catalogue below shows the public-facing duty pathways built from that same matrix: a recognised combination of track, level, and role-family doctrine that tells registrars and employers what a holder is ready to do.</p>
      <table>
        <thead>
          <tr>
            <th style="width:28mm;">Issuer</th>
            <th style="width:50mm;">Pathway</th>
            <th style="width:16mm;">Anchor</th>
            <th>Core combination</th>
            <th style="width:34mm;">Preferred bundle</th>
            <th style="width:64mm;">Typical placement</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Named pathways do not create a fourth credential class. They are a registrar-readable and employer-readable portfolio view over already-issued credentials and live role-family claims.</p>
      <p>Where a preferred bundle is missing, the underlying credential remains valid but the named pathway should be presented as partial rather than fully production-ready for the listed placement.</p>
    """
    return _page(True, body, running="Named Pathways & Course Combinations", pageno=str(pageno))


def pathway_families_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['family'])}</td>"
        f"<td>{html.escape(item['pathways'])}</td>"
        f"<td>{html.escape(item['focus'])}</td></tr>"
        for item in PATHWAY_FAMILIES
    )
    body = f"""
      <div class="kicker">Pathway Families</div>
      <h1>Pathway Families</h1>
      <p class="lede">The named pathways do not sit as an undifferentiated list. For staffing and prospectus use, they cluster into family views that match how institutions actually structure desks, registries, control rooms, and governance functions.</p>
      <table>
        <thead>
          <tr>
            <th style="width:52mm;">Family</th>
            <th>Included pathways</th>
            <th style="width:70mm;">Staffing focus</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>These family groupings are descriptive staffing lenses, not substitute credentials. The authoritative facts remain the issued track credential, seniority rung, and live role-family claim in the credential envelope.</p>
    """
    return _page(True, body, running="Pathway Families", pageno=str(pageno))


def sector_crosswalks_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['sector'])}</td>"
        f"<td>{html.escape(item['tracks'])}</td>"
        f"<td>{html.escape(item['families'])}</td>"
        f"<td>{html.escape(item['pathways'])}</td>"
        f"<td>{html.escape(item['question'])}</td></tr>"
        for item in SECTOR_CROSSWALKS
    )
    body = f"""
      <div class="kicker">Sector Crosswalks</div>
      <h1>Sector Crosswalks</h1>
      <p class="lede">Family groupings help employers think about staffing lenses. Sector crosswalks go one step further: they map the pathway catalogue to the desks, registries, control rooms, assurance functions, and DLT operating sectors institutions actually need to staff.</p>
      <table>
        <thead>
          <tr>
            <th style="width:48mm;">Sector</th>
            <th style="width:28mm;">Tracks</th>
            <th style="width:34mm;">Role families</th>
            <th>Representative pathways</th>
            <th style="width:58mm;">Primary staffing question</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>These crosswalks remain descriptive planning tools. Institutions must still validate the holder's live credential envelope, current role-family claim, and corridor-specific entitlements before assigning production duty.</p>
    """
    return _page(True, body, running="Sector Crosswalks", pageno=str(pageno))


def institution_crosswalks_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['institution'])}</td>"
        f"<td>{html.escape(item['priority'])}</td>"
        f"<td>{html.escape(item['pathways'])}</td>"
        f"<td>{html.escape(item['lens'])}</td></tr>"
        for item in INSTITUTION_CROSSWALKS
    )
    body = f"""
      <div class="kicker">Institution Crosswalks</div>
      <h1>Institution-Type Crosswalks</h1>
      <p class="lede">Not every hiring team starts from doctrine. Some start from institutional shape: a bank desk, a regulator, a corridor operator, a signing office, or a validator guild. The crosswalk below maps those institution types to the most representative pathway combinations.</p>
      <table>
        <thead>
          <tr>
            <th style="width:54mm;">Institution type</th>
            <th style="width:60mm;">Operating priority</th>
            <th>Representative pathways</th>
            <th style="width:54mm;">Typical staffing lens</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Institution type is descriptive rather than constitutional. The authoritative facts remain the holder's issued credential, seniority rung, live role-family claim, and any corridor-specific entitlements required for production duty.</p>
    """
    return _page(True, body, running="Institution-Type Crosswalks", pageno=str(pageno))


def employment_model_crosswalks_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['model'])}</td>"
        f"<td>{html.escape(item['purpose'])}</td>"
        f"<td>{html.escape(item['pathways'])}</td>"
        f"<td>{html.escape(item['implication'])}</td></tr>"
        for item in EMPLOYMENT_MODEL_CROSSWALKS
    )
    body = f"""
      <div class="kicker">Employment Models</div>
      <h1>Employment-Model Crosswalks</h1>
      <p class="lede">Some institutions plan staffing by employment model rather than by operating sector. The crosswalk below maps the pathway catalogue to permanent desks, shift rotations, secondments, audit rotation, incident reserve duty, and surge mobilization.</p>
      <table>
        <thead>
          <tr>
            <th style="width:42mm;">Employment model</th>
            <th style="width:62mm;">Operating purpose</th>
            <th>Representative pathways</th>
            <th style="width:56mm;">Planning implication</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Employment model remains a planning convenience layer. Institutions still validate the live credential envelope, current role-family claim, and any corridor-specific entitlements before assigning production or reserve duty.</p>
    """
    return _page(True, body, running="Employment-Model Crosswalks", pageno=str(pageno))


def cohort_packages_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['package'])}</td>"
        f"<td>{html.escape(item['sponsor'])}</td>"
        f"<td>{html.escape(item['spine'])}</td>"
        f"<td>{html.escape(item['delivery'])}</td></tr>"
        for item in COHORT_PACKAGES
    )
    body = f"""
      <div class="kicker">Cohort Packaging</div>
      <h1>Training-Cohort Packaging Views</h1>
      <p class="lede">Institutional sponsors often plan around whole operating functions rather than isolated seats. The packaging view below groups the pathway catalogue into repeatable cohort shapes that match treasury desks, signing offices, control rooms, assurance lanes, validator guilds, and bridge recovery teams.</p>
      <table>
        <thead>
          <tr>
            <th style="width:44mm;">Cohort package</th>
            <th style="width:60mm;">Typical sponsor</th>
            <th>Pathway spine</th>
            <th style="width:58mm;">Delivery shape</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Cohort packaging is a sponsor planning view only. Every seat inside a package still resolves back to the holder's live credential envelope, role-family claim, and any corridor-specific entitlements required for production duty.</p>
    """
    return _page(True, body, running="Training-Cohort Packaging", pageno=str(pageno))


def assessor_routing_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['focus'])}</td>"
        f"<td>{html.escape(item['pathways'])}</td>"
        f"<td>{html.escape(item['question'])}</td></tr>"
        for item in ASSESSOR_ROUTING_VIEWS
    )
    body = f"""
      <div class="kicker">Assessor Routing</div>
      <h1>Assessor-Routing Views</h1>
      <p class="lede">Some institutions need to know not who executes a duty, but which assessor lane should judge readiness, exceptions, reinstatement, or authority changes. The routing view below maps the pathway catalogue to the most common assessor surfaces.</p>
      <table>
        <thead>
          <tr>
            <th style="width:48mm;">Assessor lane</th>
            <th style="width:60mm;">Primary reviewer focus</th>
            <th>Representative pathways</th>
            <th style="width:56mm;">Typical escalation question</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Assessor-routing remains an adjudication aid only. Cases still resolve through the holder's live credential envelope, the active evidence pack, and any corridor-specific entitlements or restrictions recorded on KoreID.</p>
    """
    return _page(True, body, running="Assessor Routing", pageno=str(pageno))


def sponsor_pricing_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['package'])}</td>"
        f"<td>{html.escape(item['sponsor'])}</td>"
        f"<td>{html.escape(item['spine'])}</td>"
        f"<td>{html.escape(item['shape'])}</td>"
        f"<td>{html.escape(item['pricing'])}</td></tr>"
        for item in SPONSOR_PACKAGE_MATRICES
    )
    body = f"""
      <div class="kicker">Sponsor Pricing</div>
      <h1>Sponsor Pricing &amp; Package Matrices</h1>
      <p class="lede">Institutional sponsors usually buy pathway delivery as operating bundles rather than one-off seats. The matrix below converts the pathway catalogue into repeatable package shapes with indicative pricing posture for treasury, registry, operations, assurance, validator, and bridge sponsors.</p>
      <table>
        <thead>
          <tr>
            <th style="width:44mm;">Sponsor package</th>
            <th style="width:56mm;">Target sponsor</th>
            <th>Included pathway spine</th>
            <th style="width:56mm;">Delivery and commercial shape</th>
            <th style="width:42mm;">Indicative pricing posture</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Sponsor pricing matrices are procurement planning tools only. Final commercial terms still vary by seat count, lab intensity, sovereign simulation scope, and whether live-case moderation is included.</p>
    """
    return _page(True, body, running="Sponsor Pricing", pageno=str(pageno))


def assessor_staffing_ratios_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['population'])}</td>"
        f"<td>{html.escape(item['ratio'])}</td>"
        f"<td>{html.escape(item['reserve'])}</td>"
        f"<td>{html.escape(item['trigger'])}</td></tr>"
        for item in ASSESSOR_STAFFING_RATIOS
    )
    body = f"""
      <div class="kicker">Staffing Ratios</div>
      <h1>Assessor Staffing Ratios</h1>
      <p class="lede">Where named pathways and sponsor packages are already known, institutions still need a planning baseline for how many assessors, moderators, or review leads should cover a live operating population. The ratio table below gives a conservative staffing view for review-intensive lanes.</p>
      <table>
        <thead>
          <tr>
            <th style="width:42mm;">Assessor staffing lane</th>
            <th style="width:52mm;">Primary review population</th>
            <th style="width:40mm;">Recommended ratio baseline</th>
            <th style="width:50mm;">Reserve bench guidance</th>
            <th>Escalation trigger</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Staffing ratios are planning baselines only. High-risk corridors may operate denser assessor coverage when local control doctrine, sovereign simulation scope, or live-case concurrency justify it.</p>
    """
    return _page(True, body, running="Assessor Staffing Ratios", pageno=str(pageno))


def registrar_case_capacity_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['mix'])}</td>"
        f"<td>{html.escape(item['capacity'])}</td>"
        f"<td>{html.escape(item['surge'])}</td>"
        f"<td>{html.escape(item['reserve'])}</td></tr>"
        for item in REGISTRAR_CASE_CAPACITY
    )
    body = f"""
      <div class="kicker">Registrar Capacity</div>
      <h1>Registrar Workload &amp; Case-Capacity Matrices</h1>
      <p class="lede">Where staffing ratios answer how many reviewers should exist, workload and case-capacity matrices answer how much active case volume each registrar or review lane should carry before surge controls or reserve routing trigger.</p>
      <table>
        <thead>
          <tr>
            <th style="width:42mm;">Registrar workload lane</th>
            <th style="width:48mm;">Primary case mix</th>
            <th style="width:38mm;">Steady-state case capacity</th>
            <th style="width:50mm;">Surge threshold</th>
            <th>Reserve-routing rule</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Case-capacity matrices are operational planning baselines only. Corridors with higher evidence complexity or more restrictive governance rules may choose lower per-registrar case counts to preserve review quality.</p>
    """
    return _page(True, body, running="Registrar Capacity", pageno=str(pageno))


def decision_sla_windows_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['ack'])}</td>"
        f"<td>{html.escape(item['first_review'])}</td>"
        f"<td>{html.escape(item['decision'])}</td>"
        f"<td>{html.escape(item['breach'])}</td></tr>"
        for item in DECISION_SLA_WINDOWS
    )
    body = f"""
      <div class="kicker">Decision Windows</div>
      <h1>Decision SLA &amp; Escalation Window Matrices</h1>
      <p class="lede">Where case-capacity matrices answer how much active volume a registrar should hold, decision-window matrices answer how quickly each lane should acknowledge, first-review, and resolve an evidence-complete matter before the case must escalate.</p>
      <table>
        <thead>
          <tr>
            <th style="width:38mm;">Decision lane</th>
            <th style="width:38mm;">Acknowledgement target</th>
            <th style="width:36mm;">First review target</th>
            <th style="width:52mm;">Decision window target</th>
            <th>Breach action</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Decision windows are governance baselines only. Local sovereign events may justify shorter targets, but not weaker evidence intake or fail-open release, quorum, or signer decisions.</p>
    """
    return _page(True, body, running="Decision Windows", pageno=str(pageno))


def reserve_escalation_rosters_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['bench'])}</td>"
        f"<td>{html.escape(item['coverage'])}</td>"
        f"<td>{html.escape(item['trigger'])}</td>"
        f"<td>{html.escape(item['handoff'])}</td></tr>"
        for item in RESERVE_ESCALATION_ROSTERS
    )
    body = f"""
      <div class="kicker">Reserve Coverage</div>
      <h1>Reserve Escalation Rosters &amp; Coverage Matrices</h1>
      <p class="lede">Where decision-window matrices answer how quickly a lane should decide, reserve-roster matrices answer which standby bench should activate, how much coverage should exist, and how long surge duty should run before a formal handoff is required.</p>
      <table>
        <thead>
          <tr>
            <th style="width:38mm;">Reserve escalation lane</th>
            <th style="width:44mm;">Primary reserve bench</th>
            <th style="width:44mm;">Standby coverage target</th>
            <th style="width:50mm;">Activation trigger</th>
            <th>Handoff rule</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Reserve rosters are surge-planning baselines only. Sovereign events may require denser coverage, but reserve activation should always preserve current re-attestation, live entitlements, and evidence continuity across handoff boundaries.</p>
    """
    return _page(True, body, running="Reserve Coverage", pageno=str(pageno))


def fallback_command_rosters_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['lead'])}</td>"
        f"<td>{html.escape(item['evidence'])}</td>"
        f"<td>{html.escape(item['window'])}</td>"
        f"<td>{html.escape(item['review'])}</td></tr>"
        for item in FALLBACK_COMMAND_ROSTERS
    )
    body = f"""
      <div class="kicker">Fallback Command</div>
      <h1>Fallback Command Rosters &amp; Duty-Transfer Matrices</h1>
      <p class="lede">Where reserve-roster matrices answer which standby bench should activate, fallback-command matrices answer which alternate lead should inherit command, what transfer evidence must exist, and how long the alternate posture may run before formal sovereign review is required.</p>
      <table>
        <thead>
          <tr>
            <th style="width:38mm;">Fallback command lane</th>
            <th style="width:44mm;">Primary alternate lead</th>
            <th style="width:44mm;">Transfer evidence threshold</th>
            <th style="width:42mm;">Maximum alternate-duty window</th>
            <th>Review trigger</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Fallback command is a continuity control, not a backdoor for weaker review or fail-open decisioning. Alternate leads should inherit duty only with current re-attestation, live entitlements, and an evidence-complete transfer note.</p>
    """
    return _page(True, body, running="Fallback Command", pageno=str(pageno))


def stand_down_thresholds_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['evidence'])}</td>"
        f"<td>{html.escape(item['window'])}</td>"
        f"<td>{html.escape(item['closure'])}</td>"
        f"<td>{html.escape(item['reopen'])}</td></tr>"
        for item in STAND_DOWN_THRESHOLDS
    )
    body = f"""
      <div class="kicker">Stand-Down Thresholds</div>
      <h1>Stand-Down Thresholds &amp; Closure Matrices</h1>
      <p class="lede">Where fallback-command matrices answer who inherits control during continuity transfer, stand-down matrices answer what closure evidence must exist, how long guarded postures may continue, and when a lane must either stand down cleanly or re-enter formal sovereign escalation.</p>
      <table>
        <thead>
          <tr>
            <th style="width:38mm;">Stand-down lane</th>
            <th style="width:44mm;">Closure evidence threshold</th>
            <th style="width:40mm;">Guarded-posture window</th>
            <th style="width:46mm;">Clean closure condition</th>
            <th>Re-escalation trigger</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Stand-down thresholds preserve fail-closed closure discipline. If a guarded-posture lane triggers renewed risk before the closure condition is met, the prior stand-down decision is void and the lane returns to formal review.</p>
    """
    return _page(True, body, running="Stand-Down Thresholds", pageno=str(pageno))


def residual_risk_watchlists_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['trigger'])}</td>"
        f"<td>{html.escape(item['interval'])}</td>"
        f"<td>{html.escape(item['release'])}</td>"
        f"<td>{html.escape(item['reopen'])}</td></tr>"
        for item in RESIDUAL_RISK_WATCHLISTS
    )
    body = f"""
      <div class="kicker">Residual-Risk Watchlists</div>
      <h1>Residual-Risk Watchlists &amp; Audit Sampling Matrices</h1>
      <p class="lede">Where stand-down matrices answer when a lane may close, watchlist matrices answer what post-closure signals must still be sampled, how often audit checks should occur, and what conditions release a lane from guarded observation or force it back into formal review.</p>
      <table>
        <thead>
          <tr>
            <th style="width:38mm;">Watchlist lane</th>
            <th style="width:44mm;">Post-closure watch trigger</th>
            <th style="width:40mm;">Audit sample interval</th>
            <th style="width:46mm;">Release-from-watch condition</th>
            <th>Forced re-open indicator</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Watchlists are bounded post-closure controls, not a silent extension of unresolved cases. If a forced re-open indicator appears, the lane exits watchlist status immediately and re-enters formal sovereign review.</p>
    """
    return _page(True, body, running="Residual-Risk Watchlists", pageno=str(pageno))


def reopen_adjudication_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['threshold'])}</td>"
        f"<td>{html.escape(item['recycling'])}</td>"
        f"<td>{html.escape(item['reentry'])}</td>"
        f"<td>{html.escape(item['escalate'])}</td></tr>"
        for item in REOPEN_ADJUDICATION_LANES
    )
    body = f"""
      <div class="kicker">Re-Open Adjudication</div>
      <h1>Re-Open Adjudication &amp; Exception Recycling Matrices</h1>
      <p class="lede">Where watchlists identify what must still be sampled after closure, re-open adjudication matrices answer which breaches justify formal case re-entry, how reopened exceptions are recycled into prior lanes, and when a matter must bypass recycled routing and escalate directly into sovereign review.</p>
      <table>
        <thead>
          <tr>
            <th style="width:36mm;">Re-open lane</th>
            <th style="width:42mm;">Re-open intake threshold</th>
            <th style="width:40mm;">Exception recycling target</th>
            <th style="width:44mm;">Re-entry authority condition</th>
            <th>Escalate-instead indicator</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Re-open adjudication preserves fail-closed governance after a lane has already closed once. Recycled routing is valid only when chronology, authority, and evidence boundaries remain intact; otherwise the case must escalate immediately.</p>
    """
    return _page(True, body, running="Re-Open Adjudication", pageno=str(pageno))


def closure_records_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['evidence'])}</td>"
        f"<td>{html.escape(item['checkpoint'])}</td>"
        f"<td>{html.escape(item['clean'])}</td>"
        f"<td>{html.escape(item['defect'])}</td></tr>"
        for item in CLOSURE_RECORD_LANES
    )
    body = f"""
      <div class="kicker">Closure Records</div>
      <h1>Closure Records &amp; Outcome Certification Matrices</h1>
      <p class="lede">Where re-open matrices answer when a matter must return to formal review, closure-record matrices answer what final disposition evidence must exist after re-open resolution, how the final outcome record is certified, and which defects force a supposedly closed matter back into challenge.</p>
      <table>
        <thead>
          <tr>
            <th style="width:35mm;">Closure-record lane</th>
            <th style="width:42mm;">Final disposition evidence threshold</th>
            <th style="width:40mm;">Outcome certification checkpoint</th>
            <th style="width:43mm;">Clean-record condition</th>
            <th>Record-defect re-open indicator</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Closure-record certification is the final fail-closed control for recycled exceptions. A matter is not finally retired just because it was re-opened and re-routed once; the final disposition must still be evidence-safe, reviewable, and internally coherent.</p>
    """
    return _page(True, body, running="Closure Records", pageno=str(pageno))


def precedent_indexes_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['threshold'])}</td>"
        f"<td>{html.escape(item['routing'])}</td>"
        f"<td>{html.escape(item['valid'])}</td>"
        f"<td>{html.escape(item['reject'])}</td></tr>"
        for item in PRECEDENT_INDEX_LANES
    )
    body = f"""
      <div class="kicker">Precedent Indexes</div>
      <h1>Precedent Indexes &amp; Doctrine Feedback Routing Matrices</h1>
      <p class="lede">Where closure-record matrices answer whether a matter is finally certified, precedent-index matrices answer how completed matters are classified into reusable references, how material lessons are routed back into doctrine, and what defects prevent a closed matter from being treated as valid precedent.</p>
      <table>
        <thead>
          <tr>
            <th style="width:34mm;">Precedent lane</th>
            <th style="width:41mm;">Index-entry threshold</th>
            <th style="width:41mm;">Doctrine feedback routing target</th>
            <th style="width:43mm;">Valid precedent condition</th>
            <th>Reject-from-index indicator</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Precedent indexing is not automatic archival convenience. A matter becomes reusable doctrine only when its final disposition is stable enough to teach from without silently importing unresolved contradictions into future guidance.</p>
    """
    return _page(True, body, running="Precedent Indexes", pageno=str(pageno))


def amendment_control_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['threshold'])}</td>"
        f"<td>{html.escape(item['routing'])}</td>"
        f"<td>{html.escape(item['ready'])}</td>"
        f"<td>{html.escape(item['block'])}</td></tr>"
        for item in AMENDMENT_CONTROL_LANES
    )
    body = f"""
      <div class="kicker">Amendment Control</div>
      <h1>Doctrine Amendment Control Matrices</h1>
      <p class="lede">Where precedent-index matrices answer which lessons are reusable, amendment-control matrices answer what evidence is required before doctrine itself may be changed, how amendment proposals are routed for controlled review, and what conditions block a proposed doctrine change from advancing.</p>
      <table>
        <thead>
          <tr>
            <th style="width:34mm;">Amendment lane</th>
            <th style="width:41mm;">Amendment proposal threshold</th>
            <th style="width:41mm;">Controlled review routing target</th>
            <th style="width:43mm;">Amendment-ready condition</th>
            <th>Block-amendment indicator</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Doctrine amendment is a controlled sovereign act, not an editorial convenience. Stable precedent can justify refinement, but no amendment may advance if it weakens a fail-closed boundary or leans on unstable case history.</p>
    """
    return _page(True, body, running="Amendment Control", pageno=str(pageno))


def correction_routing_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['trigger'])}</td>"
        f"<td>{html.escape(item['routing'])}</td>"
        f"<td>{html.escape(item['clean'])}</td>"
        f"<td>{html.escape(item['stale'])}</td></tr>"
        for item in CORRECTION_ROUTING_LANES
    )
    body = f"""
      <div class="kicker">Correction Routing</div>
      <h1>Precedent Withdrawal &amp; Correction Routing Matrices</h1>
      <p class="lede">Where amendment-control matrices answer when doctrine may change, correction-routing matrices answer how stale or unsafe precedents are withdrawn, how dependent guidance is corrected, and what conditions prevent a bad precedent from lingering in active doctrine.</p>
      <table>
        <thead>
          <tr>
            <th style="width:34mm;">Correction lane</th>
            <th style="width:41mm;">Withdrawal-or-correction trigger</th>
            <th style="width:41mm;">Dependent-guidance routing target</th>
            <th style="width:43mm;">Clean-correction condition</th>
            <th>Stale-precedent persistence indicator</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>Once a precedent is invalidated, the sovereign obligation is not merely to note the defect but to route every dependent guidance surface to a corrected state. Stale precedent is itself a governance failure.</p>
    """
    return _page(True, body, running="Correction Routing", pageno=str(pageno))


def publication_ratification_page(pageno: int) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(item['lane'])}</td>"
        f"<td>{html.escape(item['threshold'])}</td>"
        f"<td>{html.escape(item['routing'])}</td>"
        f"<td>{html.escape(item['ready'])}</td>"
        f"<td>{html.escape(item['hold'])}</td></tr>"
        for item in PUBLICATION_RATIFICATION_LANES
    )
    body = f"""
      <div class="kicker">Publication Ratification</div>
      <h1>Publication Ratification &amp; Release Matrices</h1>
      <p class="lede">Where correction-routing matrices answer how stale doctrine is cleaned up, publication-ratification matrices answer when the full doctrine stack is ready for authoritative release, who must ratify that release, and what defects keep the package from being published as current sovereign guidance.</p>
      <table>
        <thead>
          <tr>
            <th style="width:34mm;">Ratification lane</th>
            <th style="width:41mm;">Publication-readiness threshold</th>
            <th style="width:41mm;">Final ratification routing target</th>
            <th style="width:43mm;">Release-ready condition</th>
            <th>Hold-from-release indicator</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <p>No doctrine package is current sovereign guidance until publication ratification closes every amendment and correction dependency against a specific releasable version.</p>
    """
    return _page(True, body, running="Publication Ratification", pageno=str(pageno))


def admissions_page() -> str:
    body = """
      <div class="kicker">Admissions</div>
      <h1>Admissions, Fees &amp; Cadence</h1>
      <h3>Entry requirements</h3>
      <p>Every Kore Nation credential is gated on a KoreID enrolment (CitizenOnly or higher), a signed Bond-of-Honour on file, and, for the non-induction levels, the appropriate prerequisite credential or cross-walk. Candidates without an existing KoreID persona complete enrolment before their cohort induction day.</p>
      <h3>Cohorts and delivery</h3>
      <p>Technical programmes (Kore Academy, KoreChain-DLT) run four cohorts per calendar year, aligned to the Kore Nation operational quarters. Each cohort runs synchronously with live corridor exposure; self-paced completion of some artefacts is permitted up to the published cohort gate, but the gate is firm.</p>
      <h3>Fees</h3>
      <p>Published per cohort by the Kore Society registrar; institutional sponsorship via sovereign corridor operators is available for every technical credential. Role-Family Orientations are fully sponsored by the Kore Collective for all new entrants to a sovereign corridor role.</p>
      <h3>Re-attestation cadence</h3>
      <p>Associate 24 months · Practitioner 18 months · Engineer 18 months · Architect 12 months · Sovereign Auditor 12 months. Orientation units re-sit on role-family change (never expiring while the role family is unchanged).</p>
      <h3>Appeals</h3>
      <p>Candidates who fail a gate may appeal to the Board of Examiners within ten working days. The appeal ledger is maintained by the Kore Society registrar and is published in summary to the sovereign record every quarter. Appeals are heard in the language of the original assessment.</p>
      <h3>Exceptional access</h3>
      <p>The Board of Examiners may, by two-thirds vote, admit a candidate who does not carry the nominal prerequisite but whose sovereign operating history demonstrates equivalent competence. Such admissions are recorded on the sovereign record with the Board's citation.</p>
    """
    return _page(True, body, running="Admissions, Fees & Cadence", pageno="V")


def glossary_page() -> str:
    body = """
      <div class="kicker">Glossary</div>
      <h1>Glossary of Sovereign Terms</h1>
      <div class="two-col">
        <p><strong>APO Pipeline.</strong> Four-state sovereign spendability ladder: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE. Enforced by RailSync on every cross-boundary envelope.</p>
        <p><strong>Bond of Honour.</strong> The sovereign undertaking every operator signs on admission and re-affirms on every step of the credential ladder. A breach is recorded on the Kore Society's Honour Ledger.</p>
        <p><strong>Cohort gate.</strong> The published date after which a cohort's live delivery window closes. Work not submitted by the gate is not assessed.</p>
        <p><strong>Corridor.</strong> A named sovereign flow between two Kore Nation surfaces, with its own policy bundle, entitlement matrix, enforcement state and regulatory posture.</p>
        <p><strong>Credential code.</strong> Short identifier for a unit: KN-{level}-{track} for Kore Academy; KN-{level}-DLT-{track} for KoreChain-DLT; KN-RF-{family} for Role-Family Orientations; KN-SVC for the Sovereign Validator Charter.</p>
        <p><strong>Cross-walk.</strong> An acknowledged mapping of a non-Kore-Nation credential (institutional or academic) onto a Kore Nation rung, ratified by the Board of Examiners.</p>
        <p><strong>Evidence envelope.</strong> A signed message carrying a sovereign event across the mesh. Anchored to KoreChain and retrievable from OmniView.</p>
        <p><strong>KoreChain.</strong> The double-anchored institutional ledger. Authoritative reference for every evidence envelope.</p>
        <p><strong>KoreID.</strong> The sovereign persona, entitlement and attestation service. Binds every signed envelope to a signer certificate.</p>
        <p><strong>LICK.</strong> Liquidity Instrument Control Kernel. The sovereign signing floor; every cross-boundary envelope is LICK-signed.</p>
        <p><strong>OmniView.</strong> The multi-tier ledger visibility plane. Reconciles across the five ledger tiers.</p>
        <p><strong>Orientation.</strong> Mandatory pre-corridor role-family induction unit. Ungraded; invalid without a signed Bond-of-Honour.</p>
        <p><strong>Re-attestation.</strong> Periodic re-sit of a portion of the original assessment, on a published cadence, to maintain a live credential.</p>
        <p><strong>RailSync.</strong> The rail dispatcher and APO enforcement plane. Owns corridor-level spendability.</p>
        <p><strong>Sentinel.</strong> The evidence-driven transaction monitor. Owns corridor state and enforcement posture; dual-enum model (TransactionState 0–12, SentinelState tier escalation).</p>
        <p><strong>Sovereign Auditor.</strong> The independent conscience of the Kore Nation. Authority to audit any corridor, any module, any operator-quorum decision.</p>
        <p><strong>Sovereign Validator Charter.</strong> The institutional KoreChain-DLT credential on the Validator-Operations track at Architect tier, gated by Kore Society ratification.</p>
        <p><strong>UETR.</strong> Unique End-to-End Transaction Reference (UUIDv4). The canonical key on every evidence envelope.</p>
      </div>
    """
    return _page(True, body, running="Glossary", pageno="VI")


def references_page() -> str:
    body = """
      <div class="kicker">References</div>
      <h1>Sovereign References</h1>
      <h3>Published white papers</h3>
      <ul>
        <li><code>docs/whitepapers/koreacademy.md</code> — Kore Academy programme charter</li>
        <li><code>docs/whitepapers/korechain-certification.md</code> — KoreChain-DLT programme charter</li>
        <li><code>docs/whitepapers/korenet-certification-roles.md</code> — Role-family orientation charter</li>
        <li><code>docs/whitepapers/certification-pathways.md</code> — named pathways and course-combination doctrine</li>
        <li><code>docs/whitepapers/certification-pathway-employer-matrix.md</code> — employer-facing staffing and hiring matrix</li>
        <li><code>docs/whitepapers/koreid.md</code>, <code>korevault.md</code>, <code>korechain.md</code>, <code>railsync.md</code>, <code>sentinel.md</code>, <code>hummingbird.md</code>, <code>paylockx.md</code>, <code>kors-golive.md</code> — anchor-module white papers</li>
      </ul>
      <h3>Regulatory &amp; standards anchors</h3>
      <ul>
        <li>ISO 20022 — CBPR+ usage guidelines (PACS.008, PACS.009, CAMT.053, CAMT.054)</li>
        <li>SWIFT CSP — Customer Security Programme</li>
        <li>FATF Recommendation 16 — Wire Transfer Rule</li>
        <li>PSD2 / PSD3 — strong-customer-authentication</li>
        <li>FIPS 140-3 — cryptographic module validation</li>
        <li>NIST SP 800-52 — TLS configuration</li>
        <li>NIST SP 800-63-3 — digital identity guidelines</li>
        <li>PCI-DSS v4 — payment-card data protection</li>
        <li>eIDAS — electronic identification &amp; trust services (EU)</li>
        <li>POPIA · GDPR · MiCA · DORA — data-protection, crypto-asset and digital-operational-resilience regimes</li>
        <li>ICC Uniform Customs &amp; Practice (UCP 600) — documentary credits</li>
        <li>BIS Principles for Financial Market Infrastructures</li>
      </ul>
      <h3>Institutional anchors</h3>
      <ul>
        <li>Kore Collective (Pty) Ltd — Reg. <strong>2020/118214/07</strong></li>
        <li>KoreNet monorepo — <code>github.com/Kore-Collective-Pty-Ltd/KoreNet</code></li>
        <li>Kore Society Sovereign DAO — constitutional membership, Honour Ledger, registrar</li>
        <li>Board of Examiners — appeals, exceptional access, ratifications</li>
      </ul>
      <h3>Colophon</h3>
      <p>Typography: Cinzel and Playfair Display for display, Source Serif Pro for running text, JetBrains Mono for reference codes. Palette: sovereign navy (#0a2250), antique gold (#c8a24c), ivory (#f7f0d8), paper (#fbf9f2). Rendered to A3 portrait, full-bleed, at 300 DPI print quality. Authored from the canonical curriculum matrix in <code>docs/whitepapers/build/courses/curriculum.py</code>; no placeholder content.</p>
    """
    return _page(True, body, running="References", pageno="VII", last=True)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def build_html() -> str:
    pages: list[str] = []

    # Front matter
    pages.append(cover_page())
    pages.append(foreword_page())
    pages.append(ladder_page())
    pages.append(programmes_page())

    # Index (all 65 units)
    entries = [(u.reference, u.title) for u in UNITS]
    pages.append(contents_page(entries))

    pageno = 1

    # Part I — Kore Academy
    for track in KORE_ACADEMY_TRACKS:
        pages.append(track_intro_page(track, "Kore Academy", pageno))
        pageno += 1
        for lvl_key in track.levels:
            unit = next(
                u
                for u in UNITS
                if u.programme == "kore-academy"
                and u.track.code == track.code
                and u.level_key == lvl_key
            )
            pages.append(unit_card_page(unit, "Kore Academy", pageno))
            pageno += 1

    # Part II — KoreChain-DLT
    for track in KORECHAIN_DLT_TRACKS:
        pages.append(track_intro_page(track, "KoreChain-DLT", pageno))
        pageno += 1
        for lvl_key in track.levels:
            unit = next(
                u
                for u in UNITS
                if u.programme == "korechain-dlt"
                and u.track.code == track.code
                and u.level_key == lvl_key
                and u.slug != "dlt-svc-charter"
            )
            pages.append(unit_card_page(unit, "KoreChain-DLT", pageno))
            pageno += 1

    # Sovereign Validator Charter
    svc = next(u for u in UNITS if u.slug == "dlt-svc-charter")
    pages.append(
        unit_card_page(svc, "KoreChain-DLT · Sovereign Validator Charter", pageno)
    )
    pageno += 1

    # Part III — Role Family Orientations
    for family in ROLE_FAMILIES:
        pages.append(track_intro_page(family, "Role Family Orientations", pageno))
        pageno += 1
        unit = next(
            u
            for u in UNITS
            if u.programme == "role-family" and u.track.code == family.code
        )
        pages.append(unit_card_page(unit, "Role Family Orientation", pageno))
        pageno += 1

    # Certification pathways
    pages.append(
        pathway_page("kore-academy", "Kore Academy", KORE_ACADEMY_TRACKS, pageno)
    )
    pageno += 1
    pages.append(
        pathway_page("korechain-dlt", "KoreChain-DLT", KORECHAIN_DLT_TRACKS, pageno)
    )
    pageno += 1
    pages.append(named_pathways_page(pageno))
    pageno += 1
    pages.append(pathway_families_page(pageno))
    pageno += 1
    pages.append(sector_crosswalks_page(pageno))
    pageno += 1
    pages.append(institution_crosswalks_page(pageno))
    pageno += 1
    pages.append(employment_model_crosswalks_page(pageno))
    pageno += 1
    pages.append(cohort_packages_page(pageno))
    pageno += 1
    pages.append(assessor_routing_page(pageno))
    pageno += 1
    pages.append(sponsor_pricing_page(pageno))
    pageno += 1
    pages.append(assessor_staffing_ratios_page(pageno))
    pageno += 1
    pages.append(registrar_case_capacity_page(pageno))
    pageno += 1
    pages.append(decision_sla_windows_page(pageno))
    pageno += 1
    pages.append(reserve_escalation_rosters_page(pageno))
    pageno += 1
    pages.append(fallback_command_rosters_page(pageno))
    pageno += 1
    pages.append(stand_down_thresholds_page(pageno))
    pageno += 1
    pages.append(residual_risk_watchlists_page(pageno))
    pageno += 1
    pages.append(reopen_adjudication_page(pageno))
    pageno += 1
    pages.append(closure_records_page(pageno))
    pageno += 1
    pages.append(precedent_indexes_page(pageno))
    pageno += 1
    pages.append(amendment_control_page(pageno))
    pageno += 1
    pages.append(correction_routing_page(pageno))
    pageno += 1
    pages.append(publication_ratification_page(pageno))
    pageno += 1

    # Back matter
    pages.append(admissions_page())
    pages.append(glossary_page())
    pages.append(references_page())

    return (
        "<!doctype html><html><head><meta charset='utf-8'/>"
        "<link href='https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;700&family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Source+Serif+Pro:ital,wght@0,400;0,600;1,400&family=JetBrains+Mono:wght@400;500&display=swap' rel='stylesheet'/>"
        f"<style>{CSS}</style>"
        "</head><body>" + "".join(pages) + "</body></html>"
    )


async def render_pdf() -> Path:
    html_str = build_html()
    html_path = STAGING / "prospectus.html"
    html_path.write_text(html_str, encoding="utf-8")
    pdf_path = PROSPECTUS_DIR / "korenation-prospectus.pdf"
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            page = await browser.new_page()
            await page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
            await page.wait_for_timeout(1500)
            await page.emulate_media(media="print")
            await page.pdf(
                path=str(pdf_path),
                width="297mm",
                height="420mm",
                print_background=True,
                prefer_css_page_size=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            )
        finally:
            await browser.close()
    size_kb = pdf_path.stat().st_size / 1024
    print(f"[prospectus] {pdf_path} ({size_kb:.1f} KB)")
    return pdf_path


def main() -> int:
    asyncio.run(render_pdf())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
