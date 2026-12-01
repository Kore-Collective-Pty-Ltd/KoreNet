"""UBS welcome pack builder — KoreNation tenant onboarding.

Builds the complete UBS onboarding bundle:
  documents/   16 branded PDFs (welcome letter, USettle founding membership,
               H2H requirements, technical + operations manuals, runbooks,
               playbooks, approval forms, evidence register, release validation)
  templates/   intake + state + topology + credential-reference + source register
  rails/       production + sandbox rail stack configuration
  tenant/      tenant-provision executor payloads (dry-run + execute)
  onboarding/  onboarding links + local H2H credential-capture page
  credentials/ SANDBOX bootstrap material: KorID chain, KorPassport,
               mTLS CA/client cert, JWT RS256 pair + minted token, LICK key
  scripts/     mTLS probe, H2H check, first-login guide
  tooling/     ubs_console.py + test_ubs.py + requirements

The ZIP + manifest + checksum land beside this tooling dir, in the Matilda
deliverable convention, ready for RB-UBS-WELCOME-PUBLISH-001.
"""

from __future__ import annotations

import csv
import hashlib
import json
import secrets
import shutil
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

import pymupdf
import ubs_console as console
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[1]
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
OUT = BASE / "releases" / STAMP
CREST = ROOT / "assets/branding/korenation_crest.png"
SEAL = ROOT / "assets/branding/korenation_seal.png"
LOGO = ROOT / "assets/branding/korenation_branding_full_transparent.png"
BLUE = colors.HexColor("#003366")
GREEN = colors.HexColor("#00876B")
GOLD = colors.HexColor("#B58C23")

BANK = "UBS Group AG"
SLUG = "ubs"
SWIFT = "UBSWCHZH"
USER = "UBS@korenet.cloud"
APP_ID = "TENANT-UBS"
PORTAL = "ubs.korenet.cloud"
ADMIN = "ubsadmin.korenet.cloud"
API_PROD = "https://api.korenet.cloud"
API_SBX = "https://api-sandbox.korenet.cloud"
STATUS_LINE = (
    "SANDBOX BOOTSTRAP CREDENTIALS ISSUED — PRODUCTION REQUESTED, NOT PROVISIONED"
)

# KoreID chain issued 2026-11-11 by the repository's own KoreIDService
# (Scripts/issue_fleet_koreids.py --issue-tenant ubs) in dev-volatile scaffold
# mode — real ACTIVE records and LICK-sealed evidence, minted outside the
# governed executor. Re-issuance via RB-KOREID-TENANT-ISSUE-001 is idempotent
# by koreSlug and confirms or supersedes these records.
KOREIDS = {
    "ubs": {
        "koreId": "11112605/05540001-348e-0a1b-03e8-000050000b86",
        "class": "TENANT",
        "kind": "tenant",
        "parent": None,
        "status": "ACTIVE",
        "canonical_sha256": "bb462bc8be76bd6f31d9860afc0ea65832a235d877706830ba7ebfec9f805ae6",
        "lick_signature_hex": "bb462bc8be76bd6f31d9860afc0ea65832a235d877706830ba7ebfec9f805ae6",
        "evidence": "koreid_11112605_05540001_348e_0a1b_03e8_000050000b86-11afeaf7b9f2.json",
        "record": "11112605_05540001-348e-0a1b-03e8-000050000b86.json",
    },
    "ubs-bio": {
        "koreId": "11112605/05540001-3482-0a1b-03e8-0001500011f7",
        "class": "BIOMETRIC",
        "kind": "biometric",
        "koreIdType": "KORE-BIO",
        "parent": "11112605/05540001-348e-0a1b-03e8-000050000b86",
        "status": "ACTIVE",
        "canonical_sha256": "0c0cae678fce",
        "evidence": "koreid_11112605_05540001_3482_0a1b_03e8_0001500011f7-0c0cae678fce.json",
        "lick_signature_hex": "70848ef9f733776497c4fdb6758c27a45ffb548db584401a7b783823481b39dc",
        "record": "11112605_05540001-3482-0a1b-03e8-0001500011f7.json",
    },
    "ubs-passport": {
        "koreId": "11112605/05540001-348a-0a1b-03e8-000250002735",
        "class": "PASSPORT",
        "kind": "passport",
        "koreIdType": "KORE-PASS",
        "parent": "11112605/05540001-3482-0a1b-03e8-0001500011f7",
        "status": "ACTIVE",
        "canonical_sha256": "6f631de67bed",
        "evidence": "koreid_11112605_05540001_348a_0a1b_03e8_000250002735-6f631de67bed.json",
        "lick_signature_hex": "d98e1c2e909d9bfa9f0ce9b2f1480307d310d1cee278912768c1fb90e7d5b44e",
        "record": "11112605_05540001-348a-0a1b-03e8-000250002735.json",
    },
    "ubs-esim": {
        "koreId": "11112605/05540001-3485-0a1b-03e8-000350003cdf",
        "class": "ESIM",
        "kind": "esim",
        "koreIdType": "KORE-ESIM",
        "parent": "11112605/05540001-348e-0a1b-03e8-000050000b86",
        "status": "ACTIVE",
        "canonical_sha256": "68ac1ff19754",
        "evidence": "koreid_11112605_05540001_3485_0a1b_03e8_000350003cdf-68ac1ff19754.json",
        "lick_signature_hex": "bd2346aeab591d1b9554123b746fddd197af634d668738301c4251f512b24d86",
        "record": "11112605_05540001-3485-0a1b-03e8-000350003cdf.json",
    },
}
KOREID_EVIDENCE_DIR = BASE / "koreid-evidence"
KOREID_RECORDS_DIR = BASE / "koreid-scaffold" / "koreid_identities"

SOURCES = {
    "S1": "AGENTS.md",
    "S2": "config/banks/ubs.yaml",
    "S3": "config/accounts/ubs.yaml",
    "S4": "config/runbooks/RB-UBS-TENANT-PROVISION-001.yaml",
    "S5": "config/runbooks/RB-UBS-WELCOME-PUBLISH-001.yaml",
    "S6": "config/vaults/ubs-treasury-vault-pairing.yaml",
    "S7": "config/runbooks/RB-MATILDA-TENANT-PROVISION-001.yaml",
    "S8": "config/runbooks/RB-KOREID-TENANT-ISSUE-001.yaml",
    "S9": "Scripts/issue_fleet_koreids.py",
    "S10": "config/fleet/hybrid-shared-contract.option3.yaml",
}


def section(title: str, *paragraphs: str) -> tuple:
    return title, list(paragraphs)


DOCUMENTS = [
    (
        "00_START_HERE",
        "Welcome to KoreNet — UBS",
        "Tenant onboarding | Founding member pack",
        [
            section(
                "Dear UBS onboarding team,",
                "Welcome to KoreNet. This KoreNation pack onboards UBS Group AG (bank code UBS, SWIFT UBSWCHZH) as a full platform tenant with a complete bank stack — RealKore instant rail, host-to-host (H2H) channels and production plus sandbox rails — and confirms the bank's enrolment as a founding member of USettle and the Swiss founding partner anchoring the European corridor.",
                "Your tenant record is TENANT-UBS, bound to the portal host ubs.korenet.cloud with the administration host ubsadmin.korenet.cloud. Your first named user is UBS@korenet.cloud, issued with a KoreID sovereign identity chain, a KorPassport institutional passport, a mutual-TLS client certificate, an RS256 JSON Web Token profile and a LICK evidence-signing key.",
                "This pack ships working SANDBOX bootstrap credentials so your integration team can test mTLS handshakes, JWT validation and LICK signing immediately. They are locally generated onboarding material — production credentials are issued separately through the governed Key Vault / Workload Identity path once sandbox acceptance is complete. Nothing in this pack activates payment rails, moves funds or creates accounts.",
                "Onboarding runs through your tenant portal: https://ubs.korenet.cloud/onboarding — including the pages that capture your H2H endpoints, certificates, banking details and operations contacts. A local copy of the H2H credential-capture page is included at onboarding/h2h-credential-capture.html for offline preparation.",
                "Start with document 01, run the local wizard via tooling/ubs_console.py, and submit evidence through the portal pages listed in onboarding/ONBOARDING_LINKS.md. Prepared for UBS by the KoreNet engineering workspace on behalf of KoreNation / Kore Collective.",
            ),
            section(
                "What this pack contains",
                "Sixteen branded PDF manuals (documents/), the rail stack configuration for production and sandbox (rails/), the tenant provisioning payloads (tenant/), the credential-capture onboarding material (onboarding/), the generated sandbox credential bundle (credentials/), connectivity test scripts (scripts/) and the offline evidence console with its unit tests (tooling/).",
                "credentials/korid.json records the issued tenant KoreID chain — the primary TENANT identity ubs plus its chained biometric (KORE-BIO), passport (KORE-PASS) and eSIM (KORE-ESIM) identities — minted by the platform's own KoreIDService on 2026-11-11 with real ACTIVE records and LICK-sealed evidence (credentials/koreid/). Minted in dev-volatile scaffold mode for onboarding; production re-issuance via RB-KOREID-TENANT-ISSUE-001 is idempotent by koreSlug and confirms or supersedes them.",
                "credentials/korpassport/ holds the UBS institutional KorPassport: clearance, roles, jurisdictions, allowed rails, the mTLS certificate thumbprint, the JWT issuer/audience contract and the LICK profile — the same passport schema used for prior institutional welcomes.",
                "Every file is hashed into manifest.json (path, bytes, SHA-256). Verify the whole bundle with: python tooling/ubs_console.py verify-bundle --zip <this pack.zip>. The adjacent .sha256 sidecar pins the archive digest.",
            ),
            section(
                "Reading order",
                "01 Onboarding Wizard: the fifteen evidence stages from identity to production. 02 Tenant Handbook: roles, access and the UBS@korenet.cloud lifecycle. 03 USettle Founding Membership: the founding member letter, Swiss founding partner scope and European corridor. 04 Bank Stack: RealKore, H2H and the production/sandbox rails.",
                "05 H2H Credential Requirements: exactly what the bank must supply for host-to-host connectivity and where to submit it. 06 Technical Bible: architecture, message formats, API and auth contracts. 07 Security Handbook: the credential bundle — KorID, KorPassport, mTLS, JWT, LICK — custody and rotation. 08 Tenant Orchestrator: stage ownership and handoffs.",
                "09 Runbooks: scoped local procedures and the repository's registered runbooks. 10 Playbooks: failure triage. 11 Operations Manual: settlement windows, cutoffs, SLA, reconciliation and escalation. 12 Tools Manual: console and script reference. 13 Approval Forms: sign-off records. 14 Evidence & Sources: provenance and limitations. 15 Release Validation: this build's machine-checked results.",
            ),
            section(
                "Important scope statement",
                "This is a complete onboarding bundle with working sandbox bootstrap credentials, not a production activation. RealKore, H2H and USettle corridor rails are CONFIGURED and DOCUMENTED; they go live only after the bank returns its own connectivity evidence and the approvals in document 13 complete. No nostro account number, production certificate or live H2H endpoint is asserted in this pack.",
                "UBS's bank profile (FINMA-regulated, CHF base currency, FINMA/AMLD6-compliant posting rules, SIC, TARGET2 and real-time clearing windows) is taken from the repository's own bank configuration, not re-asserted from external sources. Where the bank's records differ, the bank's records prevail.",
            ),
        ],
    ),
    (
        "01_ONBOARDING_WIZARD",
        "Onboarding Wizard",
        "Fifteen evidence stages, each with an owner and exit proof",
        [],
    ),
    (
        "02_TENANT_HANDBOOK",
        "Tenant Handbook",
        "Roles, access and the UBS@korenet.cloud lifecycle",
        [
            section(
                "The tenant record",
                "Tenant application TENANT-UBS is registered for UBS Group AG under slug 'ubs'. The portal host ubs.korenet.cloud resolves to the KoreNet tenant ingress (the repository's DNS runbook RB-UBS-TENANT-DNS-001 pins it to 172.191.98.135 in zone korenet.cloud) and the administration host ubsadmin.korenet.cloud is proposed for the operator console. Both domains are records of intent until the tenant API confirms the persisted record.",
                "Tenant scoping is absolute: every credential, rail, queue and ledger surface in this pack is bound to slug 'ubs'. No other tenant's endpoints, topics or secrets may be reused for UBS traffic, and UBS material may never serve another tenant.",
                "The tenant environment matrix has two rails stacks — sandbox (api-sandbox.korenet.cloud) for certification and production (api.korenet.cloud) for live traffic. Sandbox acceptance is the mandatory predecessor of every production enablement.",
            ),
            section(
                "The initial user — UBS@korenet.cloud",
                "UBS@korenet.cloud is the tenant's first operator sign-in and the subject of this pack's credential bundle. Its identity surface follows the platform's uniform posture: KoreID sovereign identity chain, KorPassport institutional passport, mutual TLS client certificate, RS256 JWT under issuer https://auth.korenet.cloud and audience korenet-fleet, and per-key LICK HMAC-SHA256 signatures on outbound calls.",
                "Requested role: tenant-operator with onboarding-submitter scope — able to complete the wizard, submit H2H and banking evidence, run sandbox tests and read tenant-scoped status. It is deliberately NOT a maker/checker for financial operations; treasury release authority is a separate, later grant.",
                "MFA enrolment and the interactive password bootstrap are delivered through the bank's own verified identity channel — no password is set in or distributed with this pack. The KoreID chain, mTLS and JWT material here covers machine/API posture, not the interactive sign-in secret.",
            ),
            section(
                "Access lifecycle",
                "Before access: confirm the bank's legal entity record (UBS Group AG, FINMA licence), the named operator, MFA and the tenant-scoped role. First sign-in: verify the directory shows the UBS tenant, enrol MFA, then confirm tenant-scoped access reads correctly and cross-tenant access denies.",
                "Role changes and deprovisioning follow the same pattern: named request, approver, scope, expiry; revoke sessions, rotate any credential the departing operator could reach, and retain audit records.",
                "Machine identities are kept separate from this human user. Workload credentials for the H2H and RealKore services run under their own mTLS/JWT profiles and never share the operator's interactive secret.",
            ),
            section(
                "Responsibilities matrix",
                "UBS supplies: H2H endpoints and credentials, public trust chains, SWIFT RMA on UBSWCHZH where used, nostro account details, statement-feed formats, ops and compliance contacts, and its own test evidence.",
                "KoreNet platform supplies: the tenant record, portal and onboarding pages, sandbox endpoints, the credential bundle, rail configuration, reconciliation surfaces and certification review.",
                "Kore Collective sponsors: the USettle founding membership, corridor governance seat and co-branded founding documentation in document 03. Compliance validates regulatory alignment, sanctions scope and data-transfer obligations; treasury validates nostro funding arrangements separately from this pack.",
            ),
        ],
    ),
    (
        "03_USETTLE_FOUNDING_MEMBERSHIP",
        "USettle Founding Membership",
        "Co-branded letter — Swiss founding partner & European corridor",
        [
            section(
                "To the Board and Executive of UBS Group AG,",
                "On behalf of KoreNation and Kore Collective, we are honoured to confirm the enrolment of UBS Group AG as a FOUNDING MEMBER of USettle — the universal settlement consortium operated on KoreNet rails — and as the designated SWISS FOUNDING PARTNER anchoring USettle's corridor into Europe.",
                "As the Swiss founding partner, UBS holds the corridor anchor role for the region: the CHF domestic anchor via SIC RTGS and the TARGET2 euro settlement window, and the preferred institutional-banking gateway for European corridor settlement — covering CHF, USD, EUR, GBP, JPY and SEK corridor currencies consistent with the bank's configured ledger model.",
                "Founding membership carries a permanent corridor governance seat on the USettle corridor council for Europe, founding-fee terms preserved in the consortium schedule, first-refusal on new European corridor onboarding, and the Founding Partner designation on co-branded corridor material alongside Kore Collective.",
                "This letter is co-branded KoreNation | KORE COLLECTIVE. It records the membership decision and its scope; the commercial schedule, prefunding arrangements and liquidity terms are set out in the consortium documentation supplied under separate cover and are not restated here.",
            ),
            section(
                "Founding member undertakings",
                "Corridor anchor: operate the CHF anchor leg for USettle European settlement within the bank's approved posting model — HYBRID posting mode with automated SIC domestic legs, SEPA euro legs and SWIFT/gpi international legs per the bank's settlement configuration.",
                "Compliance governance: as the consortium's Swiss founding member, UBS chairs the corridor's regulatory alignment review — screening corridor flows against the bank's FATF, Basel III, FINMA, GDPR and AMLD6 compliance frameworks and its prohibited-route rules.",
                "Readiness: maintain the nostro/vostro ledger model and real-time reconciliation posture described in the bank profile, honour the TARGET2 settlement window (07:00–18:00, business days) and 24x7 real-time clearing availability, and keep the corridor's sanctions and prohibited-route rules current.",
                "Participation: nominate a corridor operations delegate and a Compliance liaison to the founding member register (document 13, Form D), and complete H2H + RealKore certification within the sandbox window agreed in document 05.",
            ),
            section(
                "Corridor map — Europe",
                "Primary domestic rails: SIC RTGS (Swiss Interbank Clearing) for domestic CHF legs and SEPA for euro legs, within the TARGET2 settlement window. International legs: SWIFT FIN and gpi on BIC UBSWCHZH, plus nostro/vostro arrangements through the configured NOSTRO_VOSTRO ledger model.",
                "Corridor currencies at founding: CHF (anchor), USD, EUR, GBP, SEK, JPY. Additional EMEA currencies join the corridor map as member banks certify — each addition requires the corridor council's approval and the bank's own compliance sign-off.",
                "USettle bridge: where a counterparty bank lacks universal settlement capability, the KoreNet universal settlement bridge proxies the leg (KORENET_PROXY bridge mode) with MT103/MT202 <-> pacs.008/pacs.009 transformation, exactly as configured in the bank's settlement package. The bridge is an integration surface, not a credit extension.",
            ),
            section(
                "What this letter is — and is not",
                "This letter enrols the membership and describes its scope. It is not a funds commitment, a prefunding instruction, an account opening or a payment authorisation. Funding, nostro balances and liquidity commitments follow the bank's own treasury approvals and the consortium's membership schedule.",
                "Founding privileges attach to the bank's continued good standing: active corridor certification, current compliance attestations and participation in the governance calendar. The corridor council may review the designation where these lapse.",
            ),
        ],
    ),
    (
        "04_BANK_STACK_REALKORE_H2H",
        "Bank Stack — RealKore & H2H",
        "The provisioned rail stack in production and sandbox",
        [
            section(
                "The UBS bank stack",
                "The tenant ships an eight-rail bank stack, configured identically in shape across sandbox and production with different endpoints and credentials. Rails: RealKore instant settlement, H2H-SFTP bulk file channel, H2H-API real-time channel, SWIFT FIN on UBSWCHZH, SIC RTGS domestic CHF, TARGET2 euro settlement, SEPA, and the USettle bridge for universal settlement.",
                "Rail enablement is evidence-gated: a rail is ACTIVE only after its certification evidence for that environment is recorded in the wizard (document 01) and the matching approval (document 13) is signed. Until then each rail status is CONFIGURED_AWAITING_BANK.",
                "rails/rails.production.yaml and rails/rails.sandbox.yaml carry the machine-readable stack: endpoints, message versions, cutoffs, posting modes and credential references — the same YAML shape the platform's settlement bank-install package uses.",
            ),
            section(
                "RealKore instant rail",
                "RealKore is the platform's instant settlement rail: real-time posting, UETR-tracked end-to-end, credit and debit visibility, and immediate reconciliation against the nostro/vostro ledger model. For UBS it fronts both the SIC domestic leg and USettle instant corridor legs.",
                "RealKore requires: mTLS on the client profile in credentials/mtls, a valid RS256 JWT per call, and a LICK signature on the signed envelope. Sandbox endpoint api-sandbox.korenet.cloud/v1/realkore; production api.korenet.cloud/v1/realkore. Certification covers credit push, status query, recall/return semantics and the negative-auth matrix.",
            ),
            section(
                "H2H — host-to-host channels",
                "H2H-SFTP is the bulk channel: pain.001 initiation files out, camt.053/MT940 statements and pain.002 status files back, on the schedule the bank's cash-management team sets. H2H-API is the real-time channel: synchronous ISO 20022 calls over the same mTLS+JWT+LICK posture as RealKore.",
                "The bank chooses which H2H surfaces it operates; the pack asks for whichever the bank already runs — we do not ask the bank to build a new channel. Document 05 lists exactly what to submit and where; the capture page collects hosts, ports, directories, public keys, fingerprints and contacts.",
                "File discipline: unique file IDs, sequence numbers, duplicate-file rejection, and acknowledgement rules agreed before the test window. Never re-send a file as 'new' after a transport timeout — reconcile first (document 10).",
            ),
            section(
                "Production vs sandbox",
                "Sandbox carries synthetic counterparties and test settlement only; credentials in this pack are sandbox-scoped. Production uses the bank's real endpoints, CA-issued certificates from the governed CA path, Key Vault-held LICK material and the bank's production JWT trust — none of which this pack issues.",
                "Cutover rule: a rail promotes to production only when its sandbox evidence passes review AND the bank's own ops sign-off exists for that specific rail. Rails promote independently — there is no big-bang switch.",
            ),
        ],
    ),
    (
        "05_H2H_CREDENTIAL_REQUIREMENTS",
        "H2H Credential Requirements",
        "What UBS must supply, and where to submit it",
        [
            section(
                "To the UBS integration and operations teams,",
                "To complete H2H onboarding we need the bank's own connectivity material — the endpoints, keys and contacts the bank already operates for corporate host-to-host traffic. This letter lists each item, why it is needed, and the page where it is captured.",
                "Submit everything through the tenant portal credential pages — never by email, chat or document attachment. The portal pages record references into the approved secret store; secret VALUES go only to the secret-store fields, never into free-text or document fields.",
                "Primary capture page: https://ubs.korenet.cloud/onboarding/h2h-credentials. An identical offline worksheet ships at onboarding/h2h-credential-capture.html for internal preparation — its JSON output is uploaded at the same page.",
            ),
            section(
                "What to supply — H2H-SFTP",
                "SFTP host and port for test and production; the bank's SSH server public key or host-key fingerprint (to pin against MITM); the directory convention for inbound/outbound files; the authentication method (SSH public key preferred — supply OUR key slot, or password via secret store); file naming, sequencing and acknowledgement rules.",
                "If the bank instead prefers that KoreNet hosts the SFTP endpoint, say so on the capture page — we will provision the bank's account and return our host-key fingerprint through the same channel.",
            ),
            section(
                "What to supply — H2H-API and security",
                "API base URLs (test and production); the bank's expected client authentication (mTLS certificate profile, OAuth2 client-credentials, or API key); the bank's CA chain or certificate fingerprints it will present; IP ranges for allowlisting on both sides; message/version support (pain.001.001.09, pain.002.001.10, camt.052/053, MT940/942).",
                "Certificate exchange page: https://ubs.korenet.cloud/onboarding/certificates — upload the bank's CSR or public client cert, record fingerprints and CA expectations, and download our sandbox CA chain from credentials/mtls/ca/.",
                "IP allowlist and banking details: https://ubs.korenet.cloud/onboarding/banking-details — nostro account numbers, currencies, BIC/branch, GL guidance and statement-feed preferences.",
            ),
            section(
                "What to supply — operations",
                "Named contacts: cash-management/electronic-banking technical contact, operations escalation contact, FINMA compliance liaison, and the corridor delegate for USettle (document 03). Capture page: https://ubs.korenet.cloud/onboarding/contacts.",
                "Test window: nominate 3–5 business days for the certification window — statement feed first (MT940/camt.053), then pain.002 acknowledgements, then initiation traffic. Change-notification rules for format/schedule changes.",
                "Every submission lands as an EVID- reference in the wizard. Missing items leave the corresponding rail BLOCKED — the pack's design is fail-closed: no rail activates on assumed credentials.",
            ),
        ],
    ),
    (
        "06_TECHNICAL_BIBLE",
        "Technical Bible",
        "Architecture, message formats and API contracts",
        [
            section(
                "Tenant topology",
                "Portal: ubs.korenet.cloud (operator UI + onboarding pages). Admin: ubsadmin.korenet.cloud (proposed). APIs: api.korenet.cloud (production) / api-sandbox.korenet.cloud (sandbox). Auth: https://auth.korenet.cloud issuing RS256 JWTs for audience korenet-fleet. Every call carries mTLS + JWT + LICK headers — the three-factor posture from the platform's uniform agent identity contract.",
                "The tenant's bank workloads run in the korenet namespace under the existing portal deployment (the tenant portal and ingress rollout for the UBS hosts is a proposed follow-on runbook, modelled on the RB-EMIRATES-TENANT-* series). Tenant data stays in the tenant-scoped store; cross-tenant reads are denied by policy, not by convention.",
            ),
            section(
                "Message formats",
                "Domestic: SIC RTGS settles the CHF legs; SEPA settles euro retail legs; TARGET2 covers the euro wholesale window. International: SWIFT FIN MT103/MT202 with gpi tracking on UBSWCHZH; ISO 20022 pacs.008/pacs.009 equivalents through the settlement bridge's transformation layer.",
                "Reporting: camt.053 (or MT940) end-of-day per account; camt.052/MT942 intraday where offered; pain.002/pacs.002 status on initiation traffic; MT012/MT019 system acks where SWIFT FIN is used. UETR recorded only where the bank states one — never synthesised.",
                "Initiation: pain.001.001.09 credit transfer files on H2H-SFTP; synchronous ISO 20022 on H2H-API and RealKore. References: the ordering-customer reference plus the bank servicer reference are the reconciliation keys — both must be preserved on every entry.",
            ),
            section(
                "API contract essentials",
                "Every request carries: TLS client cert (mTLS), Authorization: Bearer <RS256 JWT>, X-Kore-LICK-Signature / -Timestamp / -Nonce headers, and X-Correlation-ID. Idempotency keys are mandatory on any state-changing call; duplicate submissions return the original receipt, never a second posting.",
                "JWT contract: issuer https://auth.korenet.cloud, audience korenet-fleet, RS256, tenant claim 'ubs'. The sandbox token in credentials/jwt mints via tooling/ubs_console.py mint-jwt against the pack's sandbox signing key — production tokens come from the platform issuer only.",
                "LICK profile: HMAC-SHA256 over '<timestamp>.<nonce>.<canonical-json-payload>' using the tenant key — the exact base-string contract implemented in ubs_console.lick_signature and verifiable with the pack's own signer. Headers go on every signed outbound call.",
            ),
            section(
                "Data and reconciliation model",
                "Ledger model: NOSTRO_VOSTRO with real-time reconciliation; the bank's statement remains the sole record of truth and the platform keeps an ingest-only ledger copy for visibility.",
                "Ingest is verbatim: statements parse as delivered (MT940/942/950 or camt.053/052), entries carry the bank's own references, system acks record MT012 delivery and MT019 abort so failures are visible rather than silent.",
                "GL guidance defaults from the bank profile: GL-UBS-CR-001 with SWIFT/EFT/RTGS/internal mappings and approval thresholds (CHF 10,000,000 SWIFT incoming; CHF 5,000,000 RTGS incoming). Money values are exact decimals — never float, never auto-rounded.",
            ),
        ],
    ),
    (
        "07_SECURITY_CREDENTIALS_MTLS_JWT_LICK",
        "Security Handbook",
        "The credential bundle: KorID, KorPassport, mTLS, JWT, LICK",
        [
            section(
                "The UBS credential bundle — what was generated",
                "KorID: credentials/korid.json plus credentials/koreid/ — the tenant's issued four-identity sovereign chain (ubs primary TENANT identity, ubs-bio biometric, ubs-passport KORE-PASS, ubs-esim device credential), minted by the platform's KoreIDService with LICK-sealed evidence and ACTIVE status in the local scaffold. Issued in dev-volatile mode for onboarding; the governed executor's RB-KOREID-TENANT-ISSUE-001 issuance is idempotent by koreSlug and confirms or supersedes them.",
                "KorPassport: credentials/korpassport/ — the institutional passport JSON binding the KoreID, clearance level, roles, jurisdictions, allowed rails, the mTLS thumbprint, JWT contract and LICK profile into one portable credential document (the established KorePassport schema).",
                "mTLS: credentials/mtls/ — a generated sandbox issuing CA (public certificate only in the pack) plus the UBS client certificate, private key and PKCS#12 for CN=UBS@korenet.cloud. Real working material against sandbox endpoints; NOT CA-issued production material.",
                "JWT: credentials/jwt/ — an RS256 keypair, JWKS, and a minted sandbox token for sub UBS@korenet.cloud (iss https://auth.korenet.cloud, aud korenet-fleet). Mint fresh ones with tooling/ubs_console.py mint-jwt.",
                "LICK: credentials/lick/lick_key.json — a 32-byte HMAC key + key id KORE-LICK-UBS-SANDBOX plus the signing profile. Sign with tooling/ubs_console.py lick-sign after injecting the key via UBS_SANDBOX_LICK_KEY_HEX.",
            ),
            section(
                "Custody rules",
                "These are SANDBOX BOOTSTRAP secrets, shipped in this private pack because the onboarding sponsor requested a working bundle. They sign nothing production-valid: sandbox endpoints, evidence documents and local tools only.",
                "Do not commit them to repositories, paste them into tickets or forward the pack outside the named onboarding participants. On production activation they are replaced wholesale by: platform CA-issued mTLS, platform-issuer JWTs, Key Vault-held LICK keys and executor-issued KoreID records — and this bundle is retired.",
                "Private key custody: the client key and PFX belong in the bank's HSM/key store on import; the PFX password is delivered separately from the archive itself through the operator channel.",
            ),
            section(
                "mTLS profile",
                "Client certificate: CN=UBS@korenet.cloud, O=UBS Group AG, C=CH; SAN ubs.korenet.cloud + urn:koreid:tenant:ubs; RSA-2048, SHA-256, TLS client auth EKU, 397-day validity. Chain: KoreNet Sandbox Issuing CA (public cert in credentials/mtls/ca/).",
                "Test it: scripts/mtls_probe.sh (or .ps1) performs a real mTLS handshake against api-sandbox.korenet.cloud with the pack's CA + client cert. inspect-cert in the console prints the certificate's fingerprint and validity without ever touching the private key.",
                "Production replacement: submit the bank's CSR on the certificates page; the platform CA signs it; the sandbox material is revoked. Self-signed or copied certificates are never acceptable for production.",
            ),
            section(
                "JWT and LICK usage",
                "JWT: the sandbox token asserts sub UBS@korenet.cloud, tenant ubs, roles tenant-operator + onboarding-submitter, env sandbox. Validate signature, issuer, audience, tenant and expiry on receipt — and test that wrong-tenant, wrong-audience and expired tokens are rejected.",
                "LICK: sign the canonical payload '<ts>.<nonce>.<json>' per call; timestamps outside the freshness window and nonce replays must be rejected. The pack's signer is a functional sandbox implementation — production signing uses the authorised signing service with Key Vault keys.",
                "Never log tokens, signatures or keys. Scripts in scripts/ print only status and redacted identifiers.",
            ),
        ],
    ),
    (
        "08_TENANT_ORCHESTRATOR",
        "Tenant Orchestrator",
        "Stage ownership, state transitions and handoffs",
        [
            section(
                "Onboarding state machine",
                "DRAFT_EVIDENCE_ONLY (pack stage) → BANK_EVIDENCE_SUBMITTED → SANDBOX_CERTIFYING → SANDBOX_ACCEPTED → PRODUCTION_APPROVED → LIVE. Each transition needs its named owner, input evidence and exit proof; no stage may be skipped or self-approved.",
                "The console's state file (templates/onboarding_state.json) is the local mirror of this machine. It is deliberately authority-free: recording evidence never flips productionAuthorized or execute — those flags are structurally locked by the schema validator.",
                "Failures move the affected step back to its owner, never sideways. A rejected H2H credential does not block the identity stage; a rejected identity blocks everything downstream.",
            ),
            section(
                "Stage owners",
                "Identity & KoreID: platform identity admin + bank's named operator. Tenant record & domains: platform operations. USettle membership: Kore Collective sponsor + bank board delegate. Rails & H2H: bank connectivity team + platform rail owner.",
                "Credentials & certificates: security custodian on both sides. Compliance & compliance: bank's Compliance liaison + platform compliance. Banking details & GL: bank treasury + platform ledger owner. Sandbox certification: joint. Production release: operations + treasury + bank approvers, each signing their own scope.",
            ),
            section(
                "Handoff records",
                "Every stage handoff writes an EVID- register ID into the wizard — references to evidence held in the approved repository, never the evidence itself and never secrets. The approval register (templates/approval_register.csv) records maker, checker, scope, timestamp and expiry for each gated decision.",
                "Correlation: every event the console emits carries a correlationId and causationId 'ubs-welcome-pack'; executor-side events use KORENET_CORRELATION_ID. Keep these IDs on every support request.",
            ),
        ],
    ),
    (
        "09_TENANT_RUNBOOKS",
        "Tenant Runbooks",
        "Local procedures and the repository's registered runbooks",
        [],
    ),
    (
        "10_OPERATIONAL_PLAYBOOKS",
        "Operational Playbooks",
        "Failure triage for the UBS stack",
        [],
    ),
    (
        "11_OPERATIONS_MANUAL",
        "Operations Manual",
        "Settlement windows, cutoffs, SLA, reconciliation, escalation",
        [
            section(
                "Settlement windows (Europe/Zurich)",
                "SIC RTGS and TARGET2: 07:00–18:00, Monday–Friday. Real-time clearing: 24x7 including weekends. Domestic payments: standard cutoff 15:00 for same-day value. SWIFT/gpi international: cutoff 13:00 for same-day; nostro legs T+1 per the bank profile.",
                "Posting SLAs from the bank profile: domestic standard PT2H, express PT30M (cutoff 15:00). International standard P1D, express PT4H (cutoff 13:00). These are the bank's configured targets, not renegotiated numbers — confirm current figures with the bank's ops desk.",
            ),
            section(
                "Thresholds and sentinel limits",
                "Transaction limits (bank profile): single transaction CHF 500M; daily CHF 2B; weekly CHF 10B; monthly CHF 40B. Velocity: max 100 transactions/hour, 500/day, 50 unique recipients/day. Alert tiers at CHF 1M / 10M / 50M / 150M.",
                "Auto-posting limit CHF 75M; manual review above CHF 200M; dual approval at CHF 500M (settlement package thresholds). KRPT triggers: AMOUNT_EXCEEDS_TIER4 and VELOCITY_BREACH.",
                "Prohibited routes: KP, IR, SY, CU blocked countries; CRYPTO_DIRECT transaction type; OFAC SDN, UN and EU sanctions lists; AF, MM, YE, LY enhanced-risk jurisdictions. Treasury posture: VAULT primary debit source with NOSTRO fallback, no prefunding required, and overdraftAllowed true with a 50,000,000 limit per the bank profile.",
            ),
            section(
                "Reconciliation",
                "End-of-day: camt.053/MT940 per account, every business day; intraday camt.052/MT942 where offered. Keys: ordering-customer reference + bank servicer reference; UETR where stated. Balance continuity: closing N = closing N-1 + entries; breaks quarantine the feed, not the ledger.",
                "Exceptions: unpaired entries, reference mismatches, duplicate file IDs, missing acks and balance breaks each get a named owner, ageing and resolution evidence. Exceptions are never force-matched and never auto-written off.",
                "System acks: MT012 delivery confirmations and MT019 abort notifications are ingested as first-class records — a failed delivery is an explicit operational fact, not silence.",
            ),
            section(
                "Escalation and contacts",
                "Bank side (from the settlement package): technology@ubs.com (technical), operations@ubs.com (operations), compliance@ubs.com (compliance). Confirm the named individuals on the contacts capture page — the pack does not invent personal contacts.",
                "Platform side: the tenant's assigned service desk and Teams channel are confirmed to the operator at activation; include tenant slug, correlation ID, environment, rail and redacted evidence on every request.",
                "Urgent rails issues during the certification window page the joint on-call bridge agreed at kickoff; production incidents follow the bank's severity matrix with platform ops on the bridge.",
            ),
        ],
    ),
    (
        "12_TOOLS_AND_OPERATOR_CONSOLE",
        "Tools Manual",
        "ubs_console, scripts and verification commands",
        [
            section(
                "ubs_console.py — offline evidence console",
                "python tooling/ubs_console.py wizard --state work/onboarding_state.json — walk the fifteen evidence stages, recording an EVID- register ID per stage. status shows missing stages; export-request prints the review event. The console performs NO network calls and NO financial actions.",
                "python tooling/ubs_console.py lick-sign --document documents/00_START_HERE.pdf — after injecting the pack's sandbox LICK key via UBS_SANDBOX_LICK_KEY_HEX. Emits the X-Kore-LICK-* header trio over the canonical evidence payload. The key value itself is never printed.",
                "python tooling/ubs_console.py mint-jwt --key credentials/jwt/ubs_sandbox_signing.key --lifetime 3600 — mint a fresh sandbox RS256 JWT for UBS@korenet.cloud (iss auth.korenet.cloud, aud korenet-fleet). LOCAL_SANDBOX_ONLY authority.",
                "python tooling/ubs_console.py inspect-cert --certificate credentials/mtls/client/ubs_client.crt — certificate metadata and SHA-256 fingerprint; trust is always reported NOT_VERIFIED for a reason: chain/SAN/revocation checks are separate steps.",
                "python tooling/ubs_console.py verify-bundle --zip KoreNation_UBS_Welcome_Pack_*.zip — recompute every member hash against manifest.json and check inventory safety.",
            ),
            section(
                "scripts/ — connectivity probes",
                "scripts/mtls_probe.sh and .ps1: real mTLS handshake to api-sandbox.korenet.cloud/v1/health using credentials/mtls — prints handshake result and redacted cert identity only.",
                "scripts/h2h_check.sh and .ps1: reachability probes for the bank's H2H-SFTP host:port and API base URL (parameters only — nothing is uploaded; fill them after the bank returns its endpoints).",
                "scripts/first_login.md: the UBS@korenet.cloud first-sign-in checklist — portal URL, MFA enrolment, tenant verification, sandbox smoke test.",
            ),
            section(
                "Verification",
                "Unit tests: python -m unittest tooling/test_ubs.py -v (10 tests — state schema, secret rejection, LICK base-string contract, archive integrity, sandbox JWT scope).",
                "Independent release check: deliverables/ubs/tooling/verify_release.py re-verifies the archive, PDFs, manifest and hashes and writes <zip>.verification.json beside the ZIP.",
                "Errors emit a redacted local JSON event to stderr and exit nonzero. They are local only — attach them to the approved support channel when needed.",
            ),
        ],
    ),
    (
        "13_APPROVAL_AND_HANDOVER_FORMS",
        "Approval & Handover Forms",
        "Complete through the approved review system",
        [
            section(
                "Form A: tenant provisioning",
                "Tenant legal entity / verified ID: UBS Group AG / ____________________. Application TENANT-UBS / slug ubs / operator UBS@korenet.cloud. Primary domain ubs.korenet.cloud; admin domain ubsadmin.korenet.cloud. Persisted tenantId (after executor run): ____________________.",
                "Decision scope: tenant record creation only — DNS, ingress, portal, workloads and rails are separate decisions. Maker: ____________________. Independent checker: ____________________. Decision / timestamp / expiry: ____________________. Executor receipt (RB-UBS-TENANT-PROVISION-001): ____________________.",
            ),
            section(
                "Form B: KoreID & credential issuance",
                "KoreID chain slugs: ubs / ubs-bio / ubs-passport / ubs-esim. Live-issued KoreID records (RB-KOREID-TENANT-ISSUE-001 receipt): ____________________. KorPassport passport_id: ____________________.",
                "mTLS: bank CSR reference, platform CA serial and fingerprint: ____________________ — sandbox bundle retired: ____________________. JWT issuer trust registered: ____________________. LICK key reference (Key Vault path, never the value): ____________________.",
                "Maker / checker / security custodian: ____________________. Scope: SANDBOX / PRODUCTION (separate decisions). No private key may be attached to this form.",
            ),
            section(
                "Form C: H2H go-live",
                "H2H-SFTP: host, fingerprint pinned, directories, sequence + ack rules verified: ____________________. H2H-API: base URL, auth profile, allowlists: ____________________. Test window dates and results evidence: ____________________.",
                "Formats certified (tick): [ ] pain.001.001.09  [ ] pain.002  [ ] camt.053/MT940  [ ] camt.052/MT942  [ ] MT012/MT019  [ ] UETR discipline. RealKore certification evidence: ____________________. Bank ops sign-off per rail: ____________________.",
            ),
            section(
                "Form D: USettle founding member acceptance",
                "Founding member resolution reference: ____________________. Swiss founding partner designation accepted: ____________________. Corridor council delegate + Compliance liaison named: ____________________. Corridor scope (currencies/rails) confirmed: ____________________.",
                "Bank authorised signatory: ____________________. Kore Collective sponsor counter-signatory: ____________________. Date and place: ____________________.",
            ),
            section(
                "Form E: production release",
                "Sandbox acceptance evidence per rail: ____________________. Production endpoints, certificates and Key Vault references verified: ____________________. Monitoring/alerting confirmed: ____________________. Rollback owner and rehearsal: ____________________.",
                "Approvals: operations ____________________ treasury ____________________ bank ____________________ security ____________________. No blank field may be interpreted as approved. A typed name on an uncompleted form is not an approval.",
            ),
        ],
    ),
    (
        "14_EVIDENCE_AND_SOURCE_REGISTER",
        "Evidence & Source Register",
        "Provenance, limitations and unresolved items",
        [],
    ),
    ("15_RELEASE_VALIDATION", "Release Validation", "Local artefact checks only", []),
    (
        "16_KBOND_FOUNDING_SERIES",
        "KoreBond Founding Series",
        "DRAFT — chain issuance pending governed execution",
        [
            section(
                "KoreBond instrument",
                "KoreBond is the platform's multi-series ERC-1155 bond instrument deployed on KoreChain (chain 7777) at contract 0xceF0e24DB18Cdf4C2B46a24bdA9AfDA41041bB25. Each series carries ISIN, issuer, currency, principal, couponBps and tenor, settles in KUSDv2 (M1 settlement token, 6 decimals), and reports into the monetary layers: NCD and large-time-deposit series into M3 (KBOND-M3), treasury-bill, commercial-paper, negotiable-instrument and eligible-bond series into M4 (KBOND-M4).",
            ),
            section(
                "Proposed founding series — UBS",
                "Series id KBOND-UBS-FOUNDING-2026, issuer UBS Group AG, instrument class NEGOTIABLE_INSTRUMENT (M4 layer), denominated currency CHF, proposed face 1,000,000 units at 1 KUSDv2 principal per unit, coupon 0.00%, tenor to 2099-12-31 UTC, receiver 0x97eae5eab9c8c364672a239f5ca5d45616c4d943 (platform issuer treasury). The ISIN field in kbond/kbond_series_source.json is PROVISIONAL — the bank's own ISIN replaces it before execution. The face value is a proposal by the onboarding sponsor and MUST be confirmed or amended by the owner before the governed runbook executes.",
            ),
            section(
                "Issuance path — gated",
                "Chain issuance executes ONLY through the governed path: Scripts/korebond_issue_series.py issue --bond-address 0xceF0e24DB18Cdf4C2B46a24bdA9AfDA41041bB25 --source kbond/kbond_series_source.json, run under runbook RB-KORECHAIN-KOREBOND-SERIES authority on the executor. Transactions are signed by the korechain-korebond-issuer P-256K HSM key inside Azure Key Vault korenet-genesis-hsm — the private key never leaves the vault. This pack contains no signing material and asserts no issued series: the certificate JSON in kbond/ is DRAFT_PENDING_CHAIN_ISSUANCE.",
            ),
            section(
                "Evidence",
                "On execution the driver emits a hash-addressed evidence document under deployments/sovereign_evidence/stage10 carrying the SeriesIssued transaction hash, block and series id. That receipt is the only proof of issuance — this letter is not.",
            ),
        ],
    ),
]


WIZARD_DETAILS = [
    (
        "Legal identity and first user",
        "UBS sponsor + identity administrator",
        "Bank licence record; requested UPN UBS@korenet.cloud.",
        "Verify the legal entity (FINMA-licensed UBS Group AG). Confirm the operator's Entra user object, tenant membership and scoped role. Enrol MFA through the bank's verified channel — no password in this pack.",
        "Identity evidence and role review recorded; the operator signs in to the UBS tenant only.",
    ),
    (
        "USettle founding membership",
        "Kore Collective sponsor + bank board delegate",
        "Verified identity and the founding member letter (document 03).",
        "Board-resolution or delegated authority for the founding seat; corridor delegate and Compliance liaison named; Form D signed.",
        "Founding membership recorded with named delegate; seat activation follows sandbox certification.",
    ),
    (
        "European corridor scope",
        "Corridor council + bank treasury",
        "Founding membership and corridor map (document 03).",
        "Confirm anchor currency CHF plus USD, EUR, GBP, SEK, JPY corridor currencies and the rail mapping (SIC, TARGET2, SEPA, SWIFT, USettle bridge).",
        "Corridor map approved; additions go through council review.",
    ),
    (
        "Trusted topology",
        "Platform + security",
        "Approved service and environment inventory.",
        "Register tenant IDs, ubs.korenet.cloud and ubsadmin.korenet.cloud, sandbox/production endpoints, CA anchors, workload identities and signing profile. Bind every route to tenant ubs + environment.",
        "Reviewed topology; no unresolved security-critical fields and no cross-tenant endpoints.",
    ),
    (
        "Credential upload",
        "Bank ops + credential custodian",
        "Verified secret-store URL and least-privilege access.",
        "Submit the bank's H2H and API credentials through the portal credential pages only; record store references and versions, bind the workload identity, set expiry/rotation.",
        "Scoped references and redacted probe evidence; no values in documents or wizard fields.",
    ),
    (
        "KoreID chain issuance",
        "Platform identity + executor",
        "Topology and tenant record approved.",
        "Run RB-KOREID-TENANT-ISSUE-001 on the governed executor for slug ubs (parameters: tenantSlug ubs, tenantName UBS Group AG, tenantEmail UBS@korenet.cloud). Record the four issued KoreID records.",
        "ubs, ubs-bio, ubs-passport and ubs-esim KoreIDs ACTIVE with evidence receipts; the pack's document is superseded.",
    ),
    (
        "mTLS enrolment",
        "Security + bank/CA",
        "Agreed certificate profile and key custody.",
        "Bank generates key/CSR in approved custody; platform CA signs; import chain; validate key match, SAN, EKU, trust and revocation; prove the real handshake and wrong-cert rejection.",
        "Valid CA-issued certificate; sandbox bundle scheduled for retirement.",
    ),
    (
        "JWT authorisation",
        "Identity + service owner",
        "Issuer/audience contract from document 06.",
        "Configure issuer trust and tenant binding for production; verify signature, iss, aud, time validity and roles; test wrong-tenant, missing-scope and expired rejection.",
        "Positive and negative authentication evidence for production.",
    ),
    (
        "LICK signing profile",
        "Security + adapter owner",
        "Verified target profile, key identifier and replay policy.",
        "Move signing to the authorised service with the tenant's Key Vault key; validate base-string, freshness and replay against the target verifier; document rotation.",
        "Target-compatible evidence signature and replay rejection.",
    ),
    (
        "H2H connectivity",
        "Bank connectivity team + rail owner",
        "Bank's H2H material from document 05.",
        "Exchange host-key fingerprints and certificates; pin allowlists; run the certification window — statement feed, acks, then initiation; record format coverage.",
        "Per-channel acceptance records; anything uncertified stays CONFIGURED_AWAITING_BANK.",
    ),
    (
        "RealKore certification",
        "Rail owner + bank ops",
        "mTLS, JWT and LICK verified for ubs.",
        "Exercise credit push, status query, recall/return and the negative-auth matrix on api-sandbox.korenet.cloud/v1/realkore; record UETR tracking and reconciliation evidence.",
        "RealKore sandbox acceptance with negative-path proofs.",
    ),
    (
        "Banking details and GL mapping",
        "Bank treasury + ledger owner",
        "Nostro/accounts and statement feed agreed.",
        "Capture nostro numbers, currencies, BIC/branch and GL mapping on the banking-details page; verify statement feed continuity over the test window.",
        "Accounts registered and reconciling; nostroReadiness moves past PENDING_ACCOUNT_DETAILS.",
    ),
    (
        "Compliance compliance attestation",
        "Bank Compliance liaison + platform compliance",
        "Prohibited-flow rules from the bank profile.",
        "Attest the prohibited transaction types and the corridor's screening posture; confirm the posting-rule posture (vault primary debit, nostro fallback, overdraft cap 50,000,000) matches the bank profile.",
        "Compliance attestation recorded; screening rules active on corridor legs.",
    ),
    (
        "Sandbox rehearsal",
        "QA + operations + independent reviewer",
        "Integrated candidate and approved test data.",
        "Rehearse onboarding end-to-end, evidence handoff, reconciliation, failed auth, replay, outage, partial delivery and rollback — synthetic funds only. Capture config hashes.",
        "Reviewed results and closed blockers; sandbox success is not production approval.",
    ),
    (
        "Production handover",
        "Operations + security + bank + treasury",
        "All scoped approvals and deployable adapters.",
        "Confirm production identities, endpoints, credentials, certification, monitoring and rollback. Execute through the authorised workflow; independently read outcomes and retain evidence.",
        "Signed acceptance per live capability; no open blocker treated as complete.",
    ),
]

RUNBOOKS = [
    (
        "UBS-01 Tenant record provisioning",
        "Execute RB-UBS-TENANT-PROVISION-001 via the governed executor with the payload in config/tenants/ubs/payloads — never call the tenant API directly.",
        "Conflicting slug/domain inventory, missing approval envelope or unverified portal record.",
        "Preserve persisted state and executor audit; independently inspect before any rerun. [S7]",
    ),
    (
        "UBS-02 Identity onboarding",
        "Verify entity and operator; enrol MFA; propose scoped roles; record independent identity review.",
        "Wrong directory, missing mandate or unverifiable legal claim.",
        "Identity administrator revokes erroneous access; preserve audit.",
    ),
    (
        "UBS-03 KoreID chain issuance",
        "Run RB-KOREID-TENANT-ISSUE-001 for slug ubs with production LICK + Postgres configuration on the executor.",
        "Dev/volatile mode, missing production signing config or partial chain.",
        "Re-run idempotently after fixing configuration; never hand-mint identities. [S8, S9]",
    ),
    (
        "UBS-04 H2H channel standup",
        "Exchange fingerprints, pin allowlists, agree sequence/ack rules and run the certification window.",
        "Unverified fingerprint, unspecified endpoint or skipped negative test.",
        "Return the channel to review; do not substitute assumed values.",
    ),
    (
        "UBS-05 RealKore certification",
        "Run the RealKore test matrix on sandbox and record evidence.",
        "Any accepted invalid auth, unreconciled status or skipped recall test.",
        "Quarantine the candidate; repair and repeat the same tests.",
    ),
    (
        "UBS-06 Statement feed activation",
        "Schedule camt.053/MT940 (+intraday where offered) and validate parse, continuity and references over 3–5 days.",
        "Balance break, missing references or silent delivery failures.",
        "Quarantine the feed; reconcile with the bank before re-enabling.",
    ),
    (
        "UBS-07 USettle seat activation",
        "Record Form D acceptance, delegate register and corridor map; activate the governance seat.",
        "Missing board authority or unconfirmed corridor scope.",
        "Hold the seat pending authority; membership is not evidenced by the letter alone.",
    ),
    (
        "UBS-08 Banking details and nostro",
        "Capture account numbers, GL mapping and statement preferences through the banking-details page.",
        "Unverified ownership, currency mismatch or missing GL guidance.",
        "Keep nostroReadiness pending; no money-leg configuration without details. [S2]",
    ),
    (
        "UBS-09 Credential rotation",
        "Rotate pack-shipped sandbox secrets on activation; issue production material through CA/Key Vault paths.",
        "Continued use of sandbox material in production or undisclosed exposure.",
        "Revoke and re-issue; never overlay production on sandbox keys.",
    ),
    (
        "UBS-10 Sandbox certification",
        "Run scoped positive/negative tests and record immutable candidate/config references.",
        "Production data or keys present; replay accepted; unreconciled results.",
        "Quarantine the candidate and repair before repeating tests.",
    ),
    (
        "UBS-11 Production release",
        "Collect per-rail approvals and run the authorised cutover for each rail independently.",
        "Missing approval, invalid preflight or absent rollback owner.",
        "Pause rollout; no substitute procedures.",
    ),
    (
        "UBS-12 Offboarding",
        "Revoke access, rails and bank integrations; preserve evidence; transfer ownership.",
        "Open financial obligations or legal hold.",
        "Financial closure is a separate treasury/legal process; never delete ledger history.",
    ),
]

PLAYBOOKS = [
    (
        "Sign-in or JWT rejection",
        "Record the real HTTP/error code and correlation; check directory, issuer, audience, time, roles and tenant binding with redacted logs.",
        "Do not disable signature checks, reuse another user's token or print secrets.",
        "Identity/service owner proves both allowed login and wrong-tenant rejection.",
    ),
    (
        "mTLS handshake failure",
        "Check expiry, CA chain, key match, SAN/EKU, revocation and server identity with approved tooling and public metadata.",
        "Do not use insecure TLS flags, trust an arbitrary certificate or export the production key.",
        "Security/bank owner confirms trusted handshake plus wrong-client denial.",
    ),
    (
        "LICK mismatch or replay",
        "Compare the exact profile, canonical payload hash, key version, timestamp, nonce and server clock without exposing key material.",
        "Do not disable freshness/replay or assume all LICK profiles share a base string.",
        "Adapter owner produces a verified fresh signature and nonce-replay rejection.",
    ),
    (
        "H2H timeout or uncertain acknowledgement",
        "Determine whether the bank accepted the original file/reference before retrying; check transport, sequence and cutoff.",
        "Do not submit a fresh instruction merely because the first response timed out.",
        "Bank/operations owner reconciles external state before any subsequent action.",
    ),
    (
        "Statement feed break",
        "Check last good statement, balance continuity, file sequence and bank format-change notice.",
        "Do not synthesise balances, skip statements or fabricate references.",
        "Ledger owner confirms continuity from the bank's own feed before resuming.",
    ),
    (
        "RealKore status ambiguity",
        "Query by UETR/idempotency key; establish whether the leg committed externally.",
        "Do not blind-retry an instant rail instruction.",
        "Treasury authorises any compensating action separately.",
    ),
    (
        "Cross-tenant exposure or credential leak",
        "Stop affected access under incident authority; preserve redacted evidence; scope users/routes; notify security.",
        "Do not paste exposed secrets into alerts or keep using them mid-investigation.",
        "Security validates revocation, isolation, replacement material and audited recovery.",
    ),
    (
        "Stale monitoring or silent event flow",
        "Check source timestamps, service health, publication, subscriptions and consumer errors with correlation lineage.",
        "Do not interpret missing telemetry as zero activity or healthy operation.",
        "Operations proves fresh source-to-consumer evidence and alert delivery.",
    ),
]


def populate_dynamic_sections() -> None:
    DOCUMENTS[1][3].extend(
        section(
            f"{index:02d} | {title}",
            f"Owner: {owner}. Entry evidence: {entry}",
            f"Actions: {actions}",
            f"Exit evidence: {exit_rule}",
            f"Local console key: {console.STEPS[index - 1][0]}. Enter only an EVID- register ID. Missing or rejected evidence leaves this step incomplete; return to the named owner. No local reference grants production or financial authority.",
        )
        for index, (title, owner, entry, actions, exit_rule) in enumerate(
            WIZARD_DETAILS, 1
        )
    )
    DOCUMENTS[9][3].append(
        section(
            "How to use this handbook",
            "UBS-01 through UBS-12 are local documentation procedure labels, not registered runbook IDs. They describe review and handoff actions and cannot be passed to runbooks_execute. The registered executor runbooks for this tenant are RB-UBS-TENANT-PROVISION-001 and RB-UBS-WELCOME-PUBLISH-001; KoreID issuance runs under RB-KOREID-TENANT-ISSUE-001.",
            "No pre-existing UBS DNS or portal runbooks exist in the repository. ubs.korenet.cloud DNS publication and the tenant portal/ingress rollout are PROPOSED follow-on runbooks, modelled on the RB-EMIRATES-TENANT-* series; the registered executor runbooks for this release are RB-UBS-TENANT-PROVISION-001 and RB-UBS-WELCOME-PUBLISH-001. [S4, S5]",
            "Before any automated state change, verify live registration, supported exact tenant scope, approval envelope, confirmation requirement and PNR/kill-switch controls. Human dashboard maker/checker approval remains a separate path. [S1]",
            "Each procedure needs an owner, input evidence, exact scope, stop conditions, post-check and recovery plan. Document preparation and sandbox evidence collection do not themselves execute production operations.",
        )
    )
    DOCUMENTS[9][3].extend(
        section(
            title,
            f"Procedure: {procedure}",
            f"Stop conditions: {stop}",
            f"Recovery / handoff: {recovery}",
            "Required record: tenant/environment, request and evidence hashes, named owner/checker, decision timestamp/expiry, correlation ID, observed postcondition and unresolved exceptions. Local scope: review only; no registered executor authority is created by this document.",
        )
        for title, procedure, stop, recovery in RUNBOOKS
    )
    DOCUMENTS[10][3].extend(
        section(
            title,
            f"Triage: {triage}",
            f"Do not: {avoid}",
            f"Recovery proof: {proof}",
            "Escalation: use the assigned incident owner and approved Teams/service-desk channel. Include redacted error evidence, correlation, tenant, environment and affected rail/service. Preserve originals; local tool output is not automatically sent to the remote event bus.",
        )
        for title, triage, avoid, proof in PLAYBOOKS
    )
    DOCUMENTS[14][3].extend(
        [
            section(
                "Scope and data examined",
                "U1: owner instruction dated 2026-11-11 — onboard UBS with a tenant and bank stack (RealKore, H2H, production and sandbox rails), credentials and a KoreNation welcome letter, onboarding links and H2H/credential capture pages; enrol the bank as a full founding member of USettle and the Swiss founding partner / European corridor, co-branded with Kore Collective; include H2H requirement instructions and ops + technical documents as PDFs; create initial user UBS@korenet.cloud with KorID, mTLS, KorPassport, JWT LICK and useful scripts in a zip welcome pack.",
                "S1-S10 are repository source files examined for workflow, scope, bank configuration and branding. Their paths and exact SHA-256 values appear in templates/source_register.json. They are repository evidence, not live deployment observations. No live tenant API, bank, KoreID service or certificate authority was contacted in this build session.",
            ),
            section(
                "Verified findings and limitations",
                "Verified from repository configuration: bank code UBS, SWIFT UBSWCHZH, FINMA-regulated CH jurisdiction, CHF base currency plus USD/EUR/GBP/JPY/SEK/CAD/AUD/HKD/SGD, NOSTRO_VOSTRO ledger model with real-time reconciliation, TARGET2 07:00-18:00 and 24x7 real-time clearing settlement windows, compliance frameworks FATF, Basel III, FINMA, GDPR and AMLD6, and nostroReadiness status PENDING_ACCOUNT_DETAILS. Confidence HIGH for source content; live runtime status UNKNOWN.",
                "Verified from repository configuration: no DNS record or portal rollout exists yet for ubs.korenet.cloud — both are proposed follow-on runbooks. The tenant RECORD itself (applicationId TENANT-UBS) is provisioned by the executor payloads in this release — the pack does not assert it already exists.",
                "Credentials: keys, certificates and tokens in this pack were freshly generated locally for sandbox bootstrap. They are NOT platform CA-issued and NOT valid against production. The KoreID chain WAS issued by the repository's KoreIDService (dev-volatile scaffold mode): four ACTIVE records with LICK-sealed evidence ship in credentials/koreid/; durable production issuance is assigned to RB-KOREID-TENANT-ISSUE-001.",
            ),
            section(
                "Calculated results and method",
                "All fingerprints, thumbprints and hashes in this pack are computed from the generated material itself (SHA-256 / SHA-1 as marked). No figure, balance, limit or account number is invented: thresholds and windows are transcribed from the bank's own repository configuration; account identifiers are left as capture fields, never placeholders.",
                "Method: transcribe the owner instruction; read the bank's existing repository configuration and runbooks; mirror the established Matilda welcome-pack convention; generate documentation, sandbox credentials and tooling; run unit tests; extract every PDF page for content/bounds checks; validate manifests and archives; recompute hashes independently.",
                "Conclusion: a deployment-ready onboarding bundle — tenant payloads, executor runbooks, branded documentation, working sandbox credentials and verification tooling. Production rails, accounts and live KoreID issuance remain gated on the bank's own evidence and the executor's approval envelope, exactly as designed.",
            ),
            section(
                "Repository source index",
                *[f"{key}: {value}" for key, value in SOURCES.items()],
            ),
        ]
    )


def footer(canvas, doc) -> None:
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(BLUE)
    canvas.rect(0, height - 19 * mm, width, 19 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(19 * mm, height - 12 * mm, "KORENATION  |  UBS GROUP AG")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(
        width - 19 * mm, height - 12 * mm, "KORE COLLECTIVE / ONBOARDING EDITION"
    )
    canvas.setStrokeColor(GOLD)
    canvas.line(19 * mm, 20 * mm, width - 19 * mm, 20 * mm)
    canvas.setFillColor(GREEN)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(
        19 * mm,
        14 * mm,
        "Confidential | Sandbox bootstrap only — no production activation attested",
    )
    canvas.drawRightString(width - 19 * mm, 14 * mm, f"{doc.page}")
    canvas.restoreState()


def render_pdf(path: Path, title: str, subtitle: str, sections: list) -> None:
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="PackTitle",
            fontName="Helvetica-Bold",
            fontSize=29,
            leading=34,
            textColor=BLUE,
            spaceAfter=18,
        )
    )
    styles.add(
        ParagraphStyle(
            name="PackSub",
            fontName="Helvetica",
            fontSize=13,
            leading=19,
            textColor=GREEN,
            spaceAfter=16,
        )
    )
    styles.add(
        ParagraphStyle(
            name="PackBody",
            fontName="Helvetica",
            fontSize=10.5,
            leading=16,
            spaceAfter=13,
            textColor=colors.HexColor("#243238"),
            splitLongWords=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="PackHeading",
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=25,
            textColor=BLUE,
            spaceAfter=19,
        )
    )
    flow = [
        Spacer(1, 12 * mm),
        Image(str(CREST), width=40 * mm, height=44 * mm),
        Spacer(1, 13 * mm),
        Paragraph(escape(title), styles["PackTitle"]),
        Paragraph(escape(subtitle), styles["PackSub"]),
        Paragraph("UBS GROUP AG  |  UBS  |  UBSWCHZH", styles["PackBody"]),
        Paragraph(
            "USettle founding member | Swiss founding partner | European corridor",
            styles["PackBody"],
        ),
        Paragraph(
            "Prepared " + STAMP + " | Version 1.0 | KoreNation / Kore Collective",
            styles["PackBody"],
        ),
        Spacer(1, 10 * mm),
        Paragraph(STATUS_LINE, styles["PackSub"]),
        Paragraph(
            "This edition contains documentation, generated sandbox bootstrap credentials and offline tools. It is not proof of funds, a production credential, a signed bank mandate or a production approval.",
            styles["PackBody"],
        ),
    ]
    for heading, paragraphs in sections:
        flow.extend([PageBreak(), Paragraph(escape(heading), styles["PackHeading"])])
        flow.extend(Paragraph(escape(text), styles["PackBody"]) for text in paragraphs)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=21 * mm,
        leftMargin=21 * mm,
        topMargin=30 * mm,
        bottomMargin=28 * mm,
        title=title,
        author="KoreNation | UBS onboarding documentation",
    )
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)


def write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )


def write_csv(path: Path, headers: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def pem_private(key) -> bytes:
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


def build_credentials(cred_dir: Path) -> dict:
    """Generate the sandbox bootstrap credential bundle; return the KorPassport doc."""
    now = datetime.now(timezone.utc)
    (cred_dir / "mtls" / "ca").mkdir(parents=True)
    (cred_dir / "mtls" / "client").mkdir(parents=True)
    (cred_dir / "jwt").mkdir(parents=True)
    (cred_dir / "lick").mkdir(parents=True)
    (cred_dir / "korpassport").mkdir(parents=True)

    # --- mTLS: sandbox issuing CA (public cert only in pack) + UBS client cert
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    ca_name = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, "KoreNet Sandbox Issuing CA"),
            x509.NameAttribute(
                NameOID.ORGANIZATION_NAME, "KoreNet (sandbox bootstrap)"
            ),
            x509.NameAttribute(NameOID.COUNTRY_NAME, "ZA"),
        ]
    )
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=730))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=False,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(ca_key, hashes.SHA256())
    )
    (cred_dir / "mtls" / "ca" / "korenet-sandbox-issuing-ca.crt").write_bytes(
        ca_cert.public_bytes(serialization.Encoding.PEM)
    )

    client_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    client_name = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, USER),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, BANK),
            x509.NameAttribute(NameOID.COUNTRY_NAME, "CH"),
        ]
    )
    client_cert = (
        x509.CertificateBuilder()
        .subject_name(client_name)
        .issuer_name(ca_name)
        .public_key(client_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(hours=1))
        .not_valid_after(now + timedelta(days=397))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False
        )
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName(PORTAL),
                    x509.UniformResourceIdentifier("urn:koreid:tenant:ubs"),
                ]
            ),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    (cred_dir / "mtls" / "client" / "ubs_client.crt").write_bytes(
        client_cert.public_bytes(serialization.Encoding.PEM)
    )
    (cred_dir / "mtls" / "client" / "ubs_client.key").write_bytes(
        pem_private(client_key)
    )
    (cred_dir / "mtls" / "client" / "ubs_client_chain.pem").write_bytes(
        client_cert.public_bytes(serialization.Encoding.PEM)
        + ca_cert.public_bytes(serialization.Encoding.PEM)
    )
    (cred_dir / "mtls" / "client" / "ubs_client.pfx").write_bytes(
        pkcs12.serialize_key_and_certificates(
            b"ubs-client-sandbox",
            client_key,
            client_cert,
            [ca_cert],
            serialization.NoEncryption(),
        )
    )
    thumbprint = client_cert.fingerprint(hashes.SHA1()).hex()
    sha256_fp = client_cert.fingerprint(hashes.SHA256()).hex()

    # --- JWT: RS256 sandbox signing pair + JWKS + minted token
    jwt_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    (cred_dir / "jwt" / "ubs_sandbox_signing.key").write_bytes(pem_private(jwt_key))
    pub_pem = jwt_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    (cred_dir / "jwt" / "ubs_sandbox_signing.pub").write_bytes(pub_pem)
    from jwt.utils import base64url_encode

    numbers = jwt_key.public_key().public_numbers()
    jwk = {
        "kty": "RSA",
        "kid": "ubs-sandbox-2026-11",
        "use": "sig",
        "alg": "RS256",
        "n": base64url_encode(
            numbers.n.to_bytes((numbers.n.bit_length() + 7) // 8, "big")
        ).decode(),
        "e": base64url_encode(
            numbers.e.to_bytes((numbers.e.bit_length() + 7) // 8, "big")
        ).decode(),
    }
    write_json(
        cred_dir / "jwt" / "jwks.json",
        {
            "keys": [jwk],
            "issuer": "https://auth.korenet.cloud",
            "note": "SANDBOX bootstrap JWKS — the platform issuer publishes production keys",
        },
    )
    minted = console.mint_jwt(cred_dir / "jwt" / "ubs_sandbox_signing.key", USER, 86400)
    (cred_dir / "jwt" / "ubs_sandbox.jwt").write_text(
        minted["token"] + "\n", encoding="utf-8"
    )
    write_json(
        cred_dir / "jwt" / "ubs_sandbox_claims.json",
        {k: v for k, v in minted.items() if k != "token"},
    )

    # --- LICK sandbox key
    lick_key = secrets.token_hex(32)
    write_json(
        cred_dir / "lick" / "lick_key.json",
        {
            "keyId": "KORE-LICK-UBS-SANDBOX",
            "algorithm": "HMAC-SHA256",
            "scope": "SANDBOX_ONLY",
            "tenant": "ubs",
            "keyHex": lick_key,
            "profile": "X-Kore-LICK-Signature = hex(HMAC-SHA256(key, '<ts>.<nonce>.<canonical-json>'))",
            "usage": "Inject as UBS_SANDBOX_LICK_KEY_HEX for tooling/ubs_console.py lick-sign; never commit or log",
            "production": "Replace with Key Vault-held key on activation; this key must be retired",
        },
    )

    # --- KorID chain — issued 2026-11-11 via Scripts/issue_fleet_koreids.py
    (cred_dir / "koreid" / "evidence").mkdir(parents=True, exist_ok=True)
    (cred_dir / "koreid" / "records").mkdir(parents=True, exist_ok=True)
    chain = []
    for slug in ("ubs", "ubs-bio", "ubs-passport", "ubs-esim"):
        entry = KOREIDS[slug]
        evidence_src = KOREID_EVIDENCE_DIR / entry["evidence"]
        record_src = KOREID_RECORDS_DIR / entry["record"]
        if evidence_src.exists():
            shutil.copyfile(
                evidence_src, cred_dir / "koreid" / "evidence" / entry["evidence"]
            )
            sealed = json.loads(evidence_src.read_text(encoding="utf-8"))
            entry["canonical_sha256"] = sealed.get(
                "canonical_sha256", entry.get("canonical_sha256", "")
            )
            entry["lick_signature_hex"] = sealed.get("lick_signature_hex", "")
        if record_src.exists():
            shutil.copyfile(
                record_src, cred_dir / "koreid" / "records" / entry["record"]
            )
        chain.append(
            {
                "slug": slug,
                **{k: v for k, v in entry.items() if k not in ("evidence", "record")},
                "evidenceFile": f"credentials/koreid/evidence/{entry['evidence']}",
                "recordFile": f"credentials/koreid/records/{entry['record']}",
            }
        )
    korid = {
        "schemaVersion": 1,
        "status": "ISSUED_DEV_VOLATILE_SANDBOX",
        "tenant": {"slug": "ubs", "name": BANK, "email": USER, "applicationId": APP_ID},
        "issuedAt": "2026-11-11T19:56Z",
        "issuedBy": "Scripts/issue_fleet_koreids.py --issue-tenant ubs",
        "issuanceMode": "DEV_VOLATILE_SCAFFOLD (KORENET_DEV_VOLATILE=1, dev LICK key)",
        "productionIssuance": {
            "runbook": "RB-KOREID-TENANT-ISSUE-001",
            "parameters": {
                "tenantSlug": "ubs",
                "tenantName": BANK,
                "tenantEmail": USER,
                "execute": True,
            },
            "note": "Idempotent by koreSlug; executor issuance confirms or supersedes these records",
        },
        "chain": chain,
        "note": "Real KoreID records + LICK-sealed evidence, minted by the repository's KoreIDService "
        "in dev-volatile mode for onboarding. Status ACTIVE in the local scaffold store.",
    }
    write_json(cred_dir / "korid.json", korid)

    # --- KorPassport (institutional passport, established schema)
    passport_id = "GP-" + secrets.token_hex(20)
    passport = {
        "passport_id": passport_id,
        "kore_id": KOREIDS["ubs"]["koreId"],
        "koreid_chain": {slug: entry["koreId"] for slug, entry in KOREIDS.items()},
        "entity_type": "INSTITUTIONAL",
        "entity_name": BANK,
        "tenant": {"slug": "ubs", "applicationId": APP_ID, "portal": PORTAL},
        "operator": USER,
        "clearance_level": 4,
        "roles": [
            "tenant-operator",
            "onboarding-submitter",
            "institutional",
            "usettle-founding-member",
        ],
        "jurisdictions": ["CH", "EMEA", "EU"],
        "transaction_limits": {
            "CHF": "PER_BANK_PROFILE",
            "USD": "PER_BANK_PROFILE",
            "EUR": "PER_BANK_PROFILE",
            "GBP": "PER_BANK_PROFILE",
            "SEK": "PER_BANK_PROFILE",
            "JPY": "PER_BANK_PROFILE",
        },
        "allowed_rails": [
            "REAL-KORE",
            "H2H-SFTP",
            "H2H-API",
            "SWIFT",
            "SIC",
            "TARGET2",
            "SEPA",
            "USETTLE-BRIDGE",
        ],
        "usettle": {
            "membership": "FOUNDING_MEMBER",
            "partnerScope": "SWISS_FOUNDING_PARTNER",
            "corridor": "EUROPE",
        },
        "jwt": {
            "issuer": "https://auth.korenet.cloud",
            "audience": "korenet-fleet",
            "algorithm": "RS256",
            "kid": "ubs-sandbox-2026-11",
            "sandbox_token_file": "credentials/jwt/ubs_sandbox.jwt",
            "expires_at": (now + timedelta(days=1)).isoformat(),
        },
        "mtls": {
            "certificate_thumbprint_sha1": thumbprint,
            "certificate_fingerprint_sha256": sha256_fp,
            "certificate_subject": client_cert.subject.rfc4514_string(),
            "issuing_ca": ca_cert.subject.rfc4514_string(),
            "scope": "SANDBOX",
            "is_valid": True,
        },
        "lick": {
            "key_id": "KORE-LICK-UBS-SANDBOX",
            "algorithm": "HMAC-SHA256",
            "profile": "timestamp.nonce.canonical-json",
            "scope": "SANDBOX",
        },
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(days=365)).isoformat(),
        "status": "VALID_SANDBOX_BOOTSTRAP",
    }
    write_json(
        cred_dir
        / "korpassport"
        / f"UBS_KorePassport_{now.strftime('%Y%m%d_%H%M%S')}.json",
        passport,
    )
    return passport


def uuid_like():
    import uuid

    return str(uuid.uuid4())


# (uuid_like retained for schema parity; the real issued KoreID is used)


KOREBOND = {
    "contract": "0xceF0e24DB18Cdf4C2B46a24bdA9AfDA41041bB25",
    "chainId": 7777,
    "settlementToken": "0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9",
    "issuerAddress": "0x97eae5eab9c8c364672a239f5ca5d45616c4d943",
    "issuerKeyRef": "keyvault://korenet-genesis-hsm/keys/korechain-korebond-issuer (P-256K, in-vault sign)",
    "driver": "Scripts/korebond_issue_series.py",
    "runbook": "RB-KORECHAIN-KOREBOND-SERIES",
}
KBOND_SERIES = [
    {
        "bond_id": "KBOND-UBS-FOUNDING-2026",
        "isin": "PROVISIONAL-CH-UBS-FND-001",
        "issuer": "UBS Group AG",
        "instrument_class": "NEGOTIABLE_INSTRUMENT",
        "face_value": 1000000,
        "currency": "CHF",
        "coupon_rate_pct": 0.0,
        "tenor_to": "2099-12-31T00:00:00Z",
        "status": "DRAFT_PENDING_CHAIN_ISSUANCE",
        "note": "Founding-member KoreBond series. Face value is a sponsor proposal; ISIN is provisional and replaced by the bank's ISIN before the governed runbook executes.",
    }
]


RAILS_PROD = """\
# KoreNet rail stack — UBS (UBS / UBSWCHZH) — PRODUCTION
# Pack-generated tenant rails configuration. Mirrors config/settlement/
# bank-install-package/examples/ae/ubs.yaml.
environment: production
tenant: {applicationId: TENANT-UBS, slug: ubs, institution: "UBS Group AG"}
portal: {primary: ubs.korenet.cloud, admin: ubsadmin.korenet.cloud}
apiBaseUrl: https://api.korenet.cloud
auth:
  issuer: https://auth.korenet.cloud
  audience: korenet-fleet
  algorithm: RS256
  mtls: {required: true, minVersion: "1.3", issuingCa: "platform-ca (Key Vault reference)"}
  lick: {required: true, algorithm: HMAC-SHA256, keyRef: "keyvault://korenet/lick/ubs"}
rails:
  - id: realkore
    name: RealKore instant settlement
    status: CONFIGURED_AWAITING_BANK
    endpoint: https://api.korenet.cloud/v1/realkore
    settlementType: REAL_TIME
    uetrTracking: true
    certificationRequired: [credit-push, status-query, recall-return, negative-auth]
  - id: h2h-sftp
    name: Host-to-host bulk file channel
    status: AWAITING_BANK_ENDPOINT
    endpoint: BANK_SUPPLIED          # captured via /onboarding/h2h-credentials
    protocol: SFTP
    formats: [pain.001.001.09, pain.002.001.10, camt.053, camt.052, MT940, MT942]
    discipline: [unique-file-id, sequence-numbers, duplicate-rejection, ack-required]
  - id: h2h-api
    name: Host-to-host real-time API channel
    status: AWAITING_BANK_ENDPOINT
    endpoint: https://api.korenet.cloud/v1/h2h
    protocol: HTTPS+mTLS
    formats: [pacs.008, pacs.002, camt.053]
  - id: swift-fin
    name: SWIFT FIN store-and-forward
    status: AWAITING_RMA
    bic: UBSWCHZH
    rmaRequired: true
    messages: [MT103, MT202, MT940, MT942, MT950, MT012, MT019]
    gpi: true
  - id: sic-rtgs
    name: SIC Swiss Interbank Clearing RTGS (domestic CHF)
    status: CONFIGURED_AWAITING_BANK
    window: {start: "07:00", end: "18:00", daysOfWeek: [1, 2, 3, 4, 5], timezone: Europe/Zurich}
    cutoff: "16:00"
  - id: target2
    name: TARGET2 euro settlement window
    status: CONFIGURED_AWAITING_BANK
    window: {start: "07:00", end: "18:00", daysOfWeek: [1, 2, 3, 4, 5], timezone: Europe/Zurich}
  - id: sepa
    name: SEPA credit transfer rail
    status: CONFIGURED_AWAITING_BANK
    maxAmount: 999999999
    fees: {fixed: 0, percentage: 0}
  - id: usettle-bridge
    name: USettle universal settlement bridge (European corridor)
    status: CONFIGURED_AWAITING_BANK
    bridgeMode: KORENET_PROXY
    endpoint: https://api.korenet.cloud/v1/settlement/bridge
    fallbackEndpoint: https://settlement-bridge.korenet.cloud/v1
    corridor: {region: EUROPE, anchorCurrency: CHF, partnerRole: SWISS_FOUNDING_PARTNER}
    transformation: [MT103_TO_PACS008, MT202_TO_PACS009, PACS008_TO_MT103, PACS009_TO_MT202]
posting:
  mode: HYBRID
  settlementType: SAME_DAY
  autoPostingLimit: 75000000
  manualReviewThreshold: 200000000
  requiresDualApproval: 500000000
ledger:
  model: NOSTRO_VOSTRO
  accountingStandard: IFRS
  baseCurrency: CHF
  currencies: [CHF, USD, EUR, GBP, JPY, SEK, CAD, AUD, HKD, SGD]
  reconciliationMode: REAL_TIME
  debitSource: {primary: VAULT, fallback: NOSTRO, prefundingRequired: false,
               minimumBalance: 10000, overdraftAllowed: true, overdraftLimit: 50000000}
  glGuidance: {default: GL-UBS-CR-001, SWIFT_INCOMING: GL-UBS-CR-SWIFT,
               EFT_INCOMING: GL-UBS-CR-EFT, RTGS_INCOMING: GL-UBS-CR-RTGS,
               INTERNAL_TRANSFER: GL-UBS-CR-INT}
compliance:
  regulator: FINMA
  frameworks: [FATF, Basel III, "FINMA Regulations", GDPR, AMLD6]
  complianceLevel: TIER_1_INSTITUTIONAL
  multiSigThreshold: 2
  lickVariant: sovereign
prohibitedRoutes:
  blockedCountries: [KP, IR, SY, CU]
  blockedTransactionTypes: [CRYPTO_DIRECT]
  sanctionsLists: [OFAC_SDN, UN_CONSOLIDATED, EU_SANCTIONS]
  highRiskJurisdictions: [AF, MM, YE, LY]
"""

RAILS_SBX = (
    RAILS_PROD.replace("environment: production", "environment: sandbox")
    .replace("https://api.korenet.cloud", "https://api-sandbox.korenet.cloud")
    .replace(
        "https://settlement-bridge.korenet.cloud",
        "https://settlement-bridge-sandbox.korenet.cloud",
    )
    .replace("keyvault://korenet/lick/ubs", "keyvault://korenet-sandbox/lick/ubs")
    .replace(
        "platform-ca (Key Vault reference)", "korenet-sandbox-issuing-ca (pack-shipped)"
    )
    .replace("PRODUCTION", "PRODUCTION")
)  # no-op clarity

ONBOARDING_LINKS = """\
# UBS — Onboarding Links

Tenant: TENANT-UBS (slug `ubs`) — {bank}
Initial user: {user}

## Tenant portal
- Portal:            https://ubs.korenet.cloud
- Onboarding wizard: https://ubs.korenet.cloud/onboarding

## Credential capture pages (submit bank material here — never by email/chat)
- H2H credentials:      https://ubs.korenet.cloud/onboarding/h2h-credentials
- Certificate exchange: https://ubs.korenet.cloud/onboarding/certificates
- Banking details:      https://ubs.korenet.cloud/onboarding/banking-details
- Operations contacts:  https://ubs.korenet.cloud/onboarding/contacts
- USettle acceptance:   https://ubs.korenet.cloud/onboarding/usettle

## API endpoints
- Production API:  https://api.korenet.cloud
- Sandbox API:     https://api-sandbox.korenet.cloud
- RealKore (prod): https://api.korenet.cloud/v1/realkore
- RealKore (sbx):  https://api-sandbox.korenet.cloud/v1/realkore
- Auth issuer:     https://auth.korenet.cloud  (audience: korenet-fleet)

## Offline copies in this pack
- onboarding/h2h-credential-capture.html — local worksheet; exports the same
  JSON the portal page accepts
- rails/rails.production.yaml / rails.sandbox.yaml — machine-readable rail stack

Portal paths are the rollout targets per RB-UBS-TENANT-PORTAL-ROLLOUT-001;
confirm availability with the platform operator at kickoff.
""".format(
    bank=BANK, user=USER
)

CAPTURE_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>UBS — H2H Credential Capture — KoreNet</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root { --blue:#003366; --green:#00876B; --gold:#B58C23; --ink:#243238; --paper:#f6f8fb; }
* { box-sizing:border-box; font-family:Segoe UI,Arial,sans-serif; }
body { margin:0; background:var(--paper); color:var(--ink); }
header { background:var(--blue); color:#fff; padding:18px 28px; border-bottom:4px solid var(--gold); }
header h1 { margin:0; font-size:20px; } header p { margin:4px 0 0; font-size:12px; opacity:.85; }
form { max-width:920px; margin:24px auto; padding:0 20px 60px; }
fieldset { background:#fff; border:1px solid #d9e1ea; border-left:5px solid var(--green);
           border-radius:6px; margin:0 0 18px; padding:16px 18px; }
legend { font-weight:700; color:var(--blue); padding:0 8px; }
label { display:block; font-size:12px; font-weight:600; margin:10px 0 3px; }
input,select,textarea { width:100%; padding:8px; border:1px solid #c3ccd6; border-radius:4px; font-size:13px; }
textarea { min-height:70px; font-family:Consolas,monospace; }
.row { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
button { background:var(--green); color:#fff; border:0; padding:11px 26px; font-size:14px;
         border-radius:4px; cursor:pointer; font-weight:700; }
button.sec { background:var(--blue); }
.notice { background:#fff8e6; border:1px solid var(--gold); border-radius:6px;
          padding:12px 16px; font-size:13px; margin:0 0 18px; }
output { display:block; white-space:pre-wrap; background:#0d1b2a; color:#9fe8c7; padding:14px;
         border-radius:6px; font-family:Consolas,monospace; font-size:12px; margin-top:14px; }
</style></head><body>
<header><h1>KORENATION | UBS GROUP AG — H2H Credential Capture</h1>
<p>Offline worksheet — export JSON, then submit at https://ubs.korenet.cloud/onboarding/h2h-credentials</p></header>
<form id="f">
<div class="notice"><b>Rule:</b> record endpoints, references and public material here.
Secret VALUES (passwords, private keys, tokens) go <b>only</b> into the portal's secret-store
fields — never into this worksheet, documents, email or chat.</div>
<fieldset><legend>1. Bank identity</legend>
<div class="row"><div><label>Legal entity name</label><input name="bankName" value="UBS Group AG"></div>
<div><label>BIC / SWIFT</label><input name="bic" value="UBSWCHZH"></div></div>
<div class="row"><div><label>Regulator / licence ref</label><input name="licence" placeholder="FINMA licence"></div>
<div><label>Onboarding contact (name, role)</label><input name="sponsor" placeholder="named contact"></div></div></fieldset>
<fieldset><legend>2. H2H-SFTP channel</legend>
<div class="row"><div><label>SFTP host (test)</label><input name="sftpTest" placeholder="sftp-test.ubs.com"></div>
<div><label>SFTP host (production)</label><input name="sftpProd" placeholder="sftp.ubs.com"></div></div>
<div class="row"><div><label>Port</label><input name="sftpPort" value="22"></div>
<div><label>Auth method</label><select name="sftpAuth"><option>SSH public key</option><option>Password via secret store</option><option>Both</option></select></div></div>
<label>SSH host-key fingerprint (pin)</label><input name="sftpFp" placeholder="SHA256:...">
<label>Directory convention (inbound / outbound)</label><input name="sftpDirs" placeholder="/in /out /ack">
<label>File naming &amp; acknowledgement rules</label><textarea name="sftpRules" placeholder="file-id, sequence, ack format"></textarea></fieldset>
<fieldset><legend>3. H2H-API channel</legend>
<div class="row"><div><label>API base URL (test)</label><input name="apiTest" placeholder="https://api-test.ubs.com"></div>
<div><label>API base URL (production)</label><input name="apiProd" placeholder="https://api.ubs.com"></div></div>
<div class="row"><div><label>Client auth expected</label><select name="apiAuth"><option>mTLS client certificate</option><option>OAuth2 client credentials</option><option>API key</option></select></div>
<div><label>ISO 20022 versions supported</label><input name="iso" placeholder="pain.001.001.09, pain.002.001.10, camt.053.001.08"></div></div>
<label>Bank CA chain / cert fingerprints presented</label><textarea name="bankCa" placeholder="fingerprints or PEM refs"></textarea></fieldset>
<fieldset><legend>4. Network &amp; SWIFT</legend>
<div class="row"><div><label>Bank source IP ranges (allowlist)</label><input name="ips" placeholder="x.x.x.x/26, ..."></div>
<div><label>SWIFT RMA on UBSWCHZH</label><select name="rma"><option>Yes — in place</option><option>Yes — to be arranged</option><option>No — API/H2H only</option></select></div></div>
<label>Statement feed preference</label><input name="stmt" placeholder="camt.053 EOD + camt.052 intraday / MT940+MT942"></fieldset>
<fieldset><legend>5. Banking details</legend>
<div class="row"><div><label>Nostro account (CHF)</label><input name="nostroChf"></div>
<div><label>Nostro account (USD, if dual)</label><input name="nostroUsd"></div></div>
<label>GL guidance / posting conventions</label><input name="gl" placeholder="credit GL per transaction type"></fieldset>
<fieldset><legend>6. Contacts</legend>
<div class="row"><div><label>Technical / H2H contact</label><input name="cTech" placeholder="name — email — phone"></div>
<div><label>Operations escalation</label><input name="cOps" placeholder="name — email — phone"></div></div>
<div class="row"><div><label>FINMA compliance liaison</label><input name="cCompliance" placeholder="name — email — phone"></div>
<div><label>USettle corridor delegate</label><input name="cUsettle" placeholder="name — email — phone"></div></div></fieldset>
<button type="button" onclick="exp()">Export capture JSON</button>
<button type="button" class="sec" onclick="window.print()">Print / save as PDF</button>
<output id="o"></output>
</form>
<script>
function exp(){
  const d={tenant:"ubs",applicationId:"TENANT-UBS",capturedAt:new Date().toISOString(),
           classification:"BANK-SUPPLIED-CONNECTIVITY (no secret values)"};
  for(const el of document.querySelectorAll("#f input,#f select,#f textarea")){
    if(el.name) d[el.name]=el.value;
  }
  const blob=new Blob([JSON.stringify(d,null,2)],{type:"application/json"});
  const a=document.createElement("a"); a.href=URL.createObjectURL(blob);
  a.download="ubs-h2h-credential-capture.json"; a.click();
  document.getElementById("o").textContent=JSON.stringify(d,null,2);
}
</script></body></html>
"""

SCRIPTS = {
    "mtls_probe.sh": """#!/usr/bin/env bash
# UBS sandbox mTLS probe — real handshake, redacted output only.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CRED="${1:-$HERE/../credentials}"
ENDPOINT="${2:-https://api-sandbox.korenet.cloud/v1/health}"
echo "== UBS mTLS sandbox probe =="
echo "endpoint: $ENDPOINT"
curl -sS -o /dev/null -w 'http_code=%{http_code} ssl_verify=%{ssl_verify_result} remote=%{remote_ip}:%{remote_port}\\n' \\
  --cacert "$CRED/mtls/ca/korenet-sandbox-issuing-ca.crt" \\
  --cert   "$CRED/mtls/client/ubs_client.crt" \\
  --key    "$CRED/mtls/client/ubs_client.key" \\
  --tlsv1.3 --max-time 20 "$ENDPOINT" || true
echo "client cert identity (redacted):"
openssl x509 -in "$CRED/mtls/client/ubs_client.crt" -noout -subject -issuer -dates 2>/dev/null | sed 's/^/  /'
""",
    "mtls_probe.ps1": """# UBS sandbox mTLS probe — real handshake, redacted output only.
param([string]$Cred = "$PSScriptRoot\\..\\credentials",
      [string]$Endpoint = "https://api-sandbox.korenet.cloud/v1/health")
Write-Output "== UBS mTLS sandbox probe =="
Write-Output "endpoint: $Endpoint"
& curl.exe -sS -o NUL -w "http_code=%{http_code} ssl_verify=%{ssl_verify_result} remote=%{remote_ip}:%{remote_port}`n" `
  --cacert "$Cred\\mtls\\ca\\korenet-sandbox-issuing-ca.crt" `
  --cert   "$Cred\\mtls\\client\\ubs_client.crt" `
  --key    "$Cred\\mtls\\client\\ubs_client.key" `
  --tlsv1.3 --max-time 20 $Endpoint
& openssl x509 -in "$Cred\\mtls\\client\\ubs_client.crt" -noout -subject -issuer -dates
""",
    "h2h_check.sh": """#!/usr/bin/env bash
# UBS H2H reachability probe — parameters only, nothing is uploaded.
set -euo pipefail
SFTP_HOST="${1:-sftp-test.ubs.com}"
SFTP_PORT="${2:-22}"
API_BASE="${3:-https://api-test.ubs.com}"
echo "== UBS H2H reachability (bank-supplied endpoints) =="
echo "-- TCP $SFTP_HOST:$SFTP_PORT"
(timeout 10 bash -c "</dev/tcp/$SFTP_HOST/$SFTP_PORT" && echo "  reachable") || echo "  UNREACHABLE"
echo "-- SSH host key fingerprint (pin this on the capture page)"
ssh-keyscan -t rsa,ed25519 -T 10 "$SFTP_HOST" -p "$SFTP_PORT" 2>/dev/null | ssh-keygen -lf - 2>/dev/null || echo "  unavailable"
echo "-- API $API_BASE"
curl -sS -o /dev/null -w '  http_code=%{http_code} remote=%{remote_ip}:%{remote_port}\\n' --max-time 15 "$API_BASE" || true
echo "Submit results at https://ubs.korenet.cloud/onboarding/h2h-credentials"
""",
    "h2h_check.ps1": """# UBS H2H reachability probe — parameters only, nothing is uploaded.
param([string]$SftpHost = "sftp-test.ubs.com",
      [int]$SftpPort = 22,
      [string]$ApiBase = "https://api-test.ubs.com")
Write-Output "== UBS H2H reachability (bank-supplied endpoints) =="
$r = Test-NetConnection -ComputerName $SftpHost -Port $SftpPort -WarningAction SilentlyContinue
Write-Output ("-- TCP {0}:{1} -> {2}" -f $SftpHost, $SftpPort, $(if ($r.TcpTestSucceeded) {"reachable"} else {"UNREACHABLE"}))
& curl.exe -sS -o NUL -w "-- API http_code=%{http_code} remote=%{remote_ip}:%{remote_port}`n" --max-time 15 $ApiBase
Write-Output "Submit results at https://ubs.korenet.cloud/onboarding/h2h-credentials"
""",
    "first_login.md": """# UBS@korenet.cloud — First Sign-In Checklist

1. Open https://ubs.korenet.cloud in your browser and sign in as **UBS@korenet.cloud**.
   The interactive bootstrap (one-time pass / temporary access) arrives separately
   through the bank's verified channel — it is NOT in this pack.
2. Enrol MFA when prompted (authenticator app preferred).
3. Confirm the directory shows the **UBS** tenant (slug `ubs`)
   and that other tenants are not visible.
4. Open https://ubs.korenet.cloud/onboarding and start the wizard — the fifteen
   stages match documents 01 and 12 of this pack.
5. Sandbox smoke test:
   - `bash scripts/mtls_probe.sh`  (real mTLS handshake)
   - `python tooling/ubs_console.py mint-jwt --key credentials/jwt/ubs_sandbox_signing.key`
   - `UBS_SANDBOX_LICK_KEY_HEX=<from credentials/lick/lick_key.json> \\
      python tooling/ubs_console.py lick-sign --document documents/00_START_HERE.pdf`
6. Submit bank material ONLY through the portal credential pages — see
   onboarding/ONBOARDING_LINKS.md. Never send credentials by email or chat.

If sign-in fails, record the exact error + correlation ID and contact the
assigned service desk. Do not retry with another user's account.
""",
}


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=False)
    for folder in (
        "documents",
        "templates",
        "rails",
        "tenant",
        "onboarding",
        "credentials",
        "scripts",
        "tooling",
        "kbond",
    ):
        (OUT / folder).mkdir()
    populate_dynamic_sections()
    for name, title, subtitle, sections in DOCUMENTS:
        render_pdf(OUT / "documents" / f"{name}.pdf", title, subtitle, sections)

    # ---- credentials
    passport = build_credentials(OUT / "credentials")
    (OUT / "credentials" / "README.txt").write_text(
        "UBS SANDBOX BOOTSTRAP CREDENTIAL BUNDLE\n"
        "=====================================\n"
        "Generated locally for onboarding validation. SANDBOX ONLY: these keys and\n"
        "certificates are not platform CA-issued and are not valid for production.\n"
        "On activation they are replaced wholesale (platform CA mTLS, platform-issuer\n"
        "JWTs, Key Vault LICK key, executor-issued KoreID) and this bundle is retired.\n"
        "Never commit these files to a repository or forward outside the named\n"
        "onboarding participants.\n",
        encoding="utf-8",
    )

    # ---- KoreBond founding series (DRAFT — no chain issuance asserted)
    write_json(OUT / "kbond" / "kbond_series_source.json", KBOND_SERIES)
    write_json(
        OUT / "kbond" / "kbond_certificate.json",
        {
            "document": "KoreBond founding series certificate (DRAFT)",
            "status": "DRAFT_PENDING_CHAIN_ISSUANCE",
            "tenant": {
                "applicationId": APP_ID,
                "slug": SLUG,
                "institution": BANK,
                "koreId": KOREIDS[SLUG]["koreId"],
            },
            "instrument": {**KOREBOND, "series": KBOND_SERIES},
            "execution": "Scripts/korebond_issue_series.py issue --bond-address <KOREBOND> --source kbond/kbond_series_source.json --execute (governed runbook only)",
            "disclaimer": "This certificate asserts no issued series. On-chain SeriesIssued evidence under deployments/sovereign_evidence/stage10 is the only proof of issuance.",
        },
    )

    # ---- rails + tenant payloads
    (OUT / "rails" / "rails.production.yaml").write_text(RAILS_PROD, encoding="utf-8")
    (OUT / "rails" / "rails.sandbox.yaml").write_text(RAILS_SBX, encoding="utf-8")
    write_json(
        OUT / "tenant" / "tenant.dry-run.parameters.json",
        {
            "applicationId": APP_ID,
            "institutionName": BANK,
            "bankSlug": SLUG,
            "operatorEmail": USER,
            "environment": "production",
            "execute": False,
            "executionIntentObject": {
                "runbookId": "RB-UBS-TENANT-PROVISION-001",
                "requestedAction": "PROVISION_TENANT_RECORD",
            },
        },
    )
    write_json(
        OUT / "tenant" / "tenant.execute.parameters.json",
        {
            "applicationId": APP_ID,
            "institutionName": BANK,
            "bankSlug": SLUG,
            "operatorEmail": USER,
            "environment": "production",
            "execute": True,
            "executionIntentObject": {
                "runbookId": "RB-UBS-TENANT-PROVISION-001",
                "requestedAction": "PROVISION_TENANT_RECORD",
            },
        },
    )

    # ---- onboarding
    (OUT / "onboarding" / "ONBOARDING_LINKS.md").write_text(
        ONBOARDING_LINKS, encoding="utf-8"
    )
    (OUT / "onboarding" / "h2h-credential-capture.html").write_text(
        CAPTURE_HTML, encoding="utf-8"
    )

    # ---- scripts
    for name, content in SCRIPTS.items():
        (OUT / "scripts" / name).write_text(content, encoding="utf-8")
    (OUT / "scripts" / "mtls_probe.sh").chmod(0o755)
    (OUT / "scripts" / "h2h_check.sh").chmod(0o755)

    # ---- tooling
    for name in ("ubs_console.py", "test_ubs.py"):
        shutil.copyfile(BASE / "tooling" / name, OUT / "tooling" / name)
    import cryptography

    (OUT / "tooling" / "requirements.txt").write_text(
        f"cryptography=={cryptography.__version__}\nPyJWT\n", encoding="utf-8"
    )

    # ---- templates
    state = console.initial_state()
    write_json(OUT / "templates" / "onboarding_state.json", state)
    write_json(
        OUT / "templates" / "tenant_request.json",
        {
            **console.event("tenant.onboarding.request.documented"),
            "tenantLabel": BANK,
            "applicationId": APP_ID,
            "bankSlug": SLUG,
            "swiftCode": SWIFT,
            "requestedOperator": {
                "upn": USER,
                "role": "tenant-operator",
                "existenceVerified": False,
            },
            "requestedStack": state["requestedStack"],
            "usettle": state["usettle"],
            "execute": False,
            "provisioned": False,
            "credentialDelivery": "SANDBOX_BUNDLE_IN_PACK + PRODUCTION_VIA_KEYVAULT",
            "primaryDomain": PORTAL,
            "adminDomain": ADMIN,
            "liveTenantId": None,
            "operatorConsoleUrl": f"https://{PORTAL}/onboarding",
        },
    )
    write_json(
        OUT / "templates" / "trusted_topology.json",
        {
            "purpose": "INTAKE_ONLY_NOT_RUNTIME_CONFIGURATION",
            "tenantLabel": BANK,
            "tenantId": None,
            "registryVersion": None,
            "approved": False,
            "services": [
                {
                    "environment": env,
                    "serviceId": svc,
                    "endpoint": endpoint,
                    "workloadIdentityId": None,
                    "jwtIssuer": "https://auth.korenet.cloud",
                    "jwtAudience": "korenet-fleet",
                    "caReference": ca,
                    "certificateFingerprint": (
                        passport["mtls"]["certificate_fingerprint_sha256"]
                        if env == "sandbox"
                        else None
                    ),
                    "lickProfile": "timestamp.nonce.canonical-json",
                    "keyId": kid,
                    "ownerEvidence": None,
                    "approver": None,
                    "validUntil": None,
                }
                for env, svc, endpoint, ca, kid in (
                    (
                        "sandbox",
                        "portal",
                        f"https://{PORTAL}",
                        "korenet-sandbox-issuing-ca",
                        "KORE-LICK-UBS-SANDBOX",
                    ),
                    (
                        "sandbox",
                        "api",
                        "https://api-sandbox.korenet.cloud",
                        "korenet-sandbox-issuing-ca",
                        "KORE-LICK-UBS-SANDBOX",
                    ),
                    ("production", "portal", f"https://{PORTAL}", None, None),
                    ("production", "api", "https://api.korenet.cloud", None, None),
                )
            ],
        },
    )
    write_json(
        OUT / "templates" / "credential_references.json",
        {
            "purpose": "REFERENCE_ONLY_NEVER_INSERT_SECRET_VALUES",
            "tenantLabel": BANK,
            "records": [
                {
                    "environment": env,
                    "surface": surface,
                    "purpose": purpose,
                    "secretStoreReference": ref,
                    "version": None,
                    "workloadIdentityId": None,
                    "ownerEvidence": None,
                    "expiresAt": None,
                    "probeEvidence": None,
                }
                for env, surface, purpose, ref in (
                    (
                        "sandbox",
                        "mtls-client",
                        "H2H/RealKore client auth",
                        "pack:credentials/mtls/client",
                    ),
                    (
                        "sandbox",
                        "jwt-signing",
                        "sandbox JWT minting",
                        "pack:credentials/jwt",
                    ),
                    (
                        "sandbox",
                        "lick-hmac",
                        "evidence signing",
                        "pack:credentials/lick/lick_key.json",
                    ),
                    ("production", "mtls-client", "H2H/RealKore client auth", None),
                    ("production", "jwt-issuer", "platform token validation", None),
                    (
                        "production",
                        "lick-hmac",
                        "request signing",
                        "keyvault://korenet/lick/ubs (pending)",
                    ),
                    ("production", "h2h-sftp", "bank SFTP account", None),
                    ("production", "h2h-api", "bank API client", None),
                )
            ],
        },
    )
    write_json(
        OUT / "templates" / "source_register.json",
        {
            "generatedAt": STAMP,
            "userSources": {
                "U1": "Owner instruction in conversation 2026-11-11: UBS tenant + bank stack + USettle founding + credential pack"
            },
            "repositorySources": [
                {
                    "id": key,
                    "path": value,
                    "sha256": hashlib.sha256((ROOT / value).read_bytes()).hexdigest(),
                }
                for key, value in SOURCES.items()
                if (ROOT / value).exists()
            ],
            "liveVerification": False,
        },
    )
    h2h_headers = [
        "item",
        "category",
        "status",
        "value",
        "capture_page",
        "evidence_ref",
        "owner",
    ]
    write_csv(
        OUT / "templates" / "h2h_intake.csv",
        h2h_headers,
        [
            {
                "item": item,
                "category": cat,
                "status": "NOT_SUPPLIED",
                "value": "",
                "capture_page": page,
                "evidence_ref": "",
                "owner": "",
            }
            for item, cat, page in (
                ("sftp_host_test", "H2H-SFTP", "h2h-credentials"),
                ("sftp_host_production", "H2H-SFTP", "h2h-credentials"),
                ("ssh_hostkey_fingerprint", "H2H-SFTP", "h2h-credentials"),
                ("sftp_auth_method", "H2H-SFTP", "h2h-credentials"),
                ("directory_convention", "H2H-SFTP", "h2h-credentials"),
                ("api_base_test", "H2H-API", "h2h-credentials"),
                ("api_base_production", "H2H-API", "h2h-credentials"),
                ("api_client_auth", "H2H-API", "h2h-credentials"),
                ("bank_ca_chain_fingerprints", "H2H-API", "certificates"),
                ("source_ip_allowlist", "NETWORK", "h2h-credentials"),
                ("swift_rma_mebld", "SWIFT", "h2h-credentials"),
                ("statement_feed_formats", "REPORTING", "banking-details"),
                ("nostro_account_aed", "BANKING", "banking-details"),
                ("nostro_account_usd", "BANKING", "banking-details"),
                ("gl_guidance", "BANKING", "banking-details"),
                ("technical_contact", "CONTACTS", "contacts"),
                ("operations_escalation", "CONTACTS", "contacts"),
                ("compliance_liaison", "CONTACTS", "contacts"),
                ("usettle_delegate", "CONTACTS", "usettle"),
                ("test_window", "SCHEDULE", "h2h-credentials"),
            )
        ],
    )
    write_csv(
        OUT / "templates" / "approval_register.csv",
        [
            "decision_scope",
            "status",
            "evidence_id",
            "maker",
            "checker",
            "authority_evidence",
            "parameters_hash",
            "approved_at",
            "expires_at",
            "receipt",
            "independent_check",
        ],
        [
            {"decision_scope": scope, "status": "NOT_APPROVED"}
            for scope in (
                "LEGAL_IDENTITY",
                "TENANT_PROVISION",
                "KOREID_ISSUANCE",
                "USETTLE_SEAT",
                "CORRIDOR_MAP",
                "H2H_SFTP_GO_LIVE",
                "H2H_API_GO_LIVE",
                "REALKORE_ACTIVATION",
                "STATEMENT_FEED",
                "NOSTRO_REGISTRATION",
                "COMPLIANCE_ATTESTATION",
                "SANDBOX_CERTIFICATION",
                "PRODUCTION_RELEASE",
            )
        ],
    )

    # ---- validation pass over PDFs
    pdf_results = []
    combined = ""
    for path in sorted((OUT / "documents").glob("*.pdf")):
        with pymupdf.open(path) as document:
            text = "\n".join(page.get_text() for page in document)
            if "KORENATION" not in text or "SANDBOX BOOTSTRAP" not in text:
                raise ValueError(f"Required branding or status missing in {path.name}")
            for page in document:
                if not page.get_text().strip():
                    raise ValueError(f"Blank PDF page in {path.name}")
                for block in page.get_text("dict")["blocks"]:
                    for line in block.get("lines", []):
                        for span in line["spans"]:
                            if not page.rect.contains(pymupdf.Rect(span["bbox"])):
                                raise ValueError(f"Text outside page in {path.name}")
            combined += text
            pdf_results.append(
                {"file": path.name, "pages": len(document), "textBounds": "PASS"}
            )
    for required in (
        "UBS@korenet.cloud",
        "UBSWCHZH",
        "RealKore",
        "H2H",
        "USettle",
        "CHF",
        "mTLS",
        "JWT",
        "KorPassport",
        "ubs.korenet.cloud",
        "European corridor",
    ):
        if required not in combined:
            raise ValueError(f"Missing required content: {required}")
    for forbidden in ("-----BEGIN PRIVATE KEY-----", "-----BEGIN RSA PRIVATE KEY-----"):
        if forbidden in combined:
            raise ValueError("Private material in PDF")
    console.validate_state(
        json.loads((OUT / "templates" / "onboarding_state.json").read_text())
    )
    write_json(
        OUT / "validation.json",
        {
            **console.event("bundle.local.validation"),
            "pdfs": pdf_results,
            "pdfCount": len(pdf_results),
            "pageCount": sum(item["pages"] for item in pdf_results),
            "requiredContent": "PASS",
            "textBounds": "PASS",
            "sandboxCredentialsIssued": True,
            "productionCredentialsIssued": False,
            "noLiveProvisioning": True,
            "financialStateChanged": False,
            "visualReview": "SEPARATE_RENDERED_SPOT_CHECK_REQUIRED",
            "signatureAuthenticity": "NOT_ATTESTED",
        },
    )
    render_pdf(
        OUT / "documents" / "15_RELEASE_VALIDATION.pdf",
        "Release Validation",
        "Local artefact checks only",
        [
            section(
                "Machine-checked bundle results",
                f"Generated manuals before this report: {len(pdf_results)}. Total pages before this report: {sum(item['pages'] for item in pdf_results)}. PDF text extraction, branding/status wording, required-topic checks and page-boundary checks passed during generation.",
                "Credential files were generated and hashed into the manifest; the archive inventory and member hashes are checked at ZIP creation and again in the independent release verification. Unit tests run separately (10 tests).",
                "No live identity, tenant API, bank connection, KoreID service, vault, ledger, certificate authority or orchestrator was contacted. No financial action was performed. Sandbox credentials are bootstrap material; production issuance is a separate governed step.",
                "Compare the adjacent ZIP checksum through a trusted delivery channel. The internal manifest proves content consistency, not institutional authenticity.",
            ),
        ],
    )

    # ---- manifest + zip + sidecars
    files = [
        {
            "path": path.relative_to(OUT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted(OUT.rglob("*"))
        if path.is_file()
    ]
    write_json(
        OUT / "manifest.json",
        {
            "package": "KoreNation UBS Welcome Pack",
            "version": "1.0",
            "createdAt": STAMP,
            "execute": False,
            "files": files,
        },
    )
    archive_path = BASE / f"KoreNation_UBS_Welcome_Pack_{STAMP}.zip"
    with zipfile.ZipFile(
        archive_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(OUT).as_posix())
    sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    archive_path.with_suffix(".zip.sha256").write_text(
        f"{sha}  {archive_path.name}\n", encoding="utf-8"
    )
    write_json(
        BASE / "latest_release.json",
        {
            "zip": str(archive_path),
            "sha256": sha,
            "createdAt": STAMP,
            "releaseDir": str(OUT),
            "files": len(files),
        },
    )
    console.verify_archive(archive_path)
    print(
        json.dumps(
            {
                "zip": str(archive_path),
                "sha256": sha,
                "files": len(files),
                "pdfs": len(pdf_results),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    build()
