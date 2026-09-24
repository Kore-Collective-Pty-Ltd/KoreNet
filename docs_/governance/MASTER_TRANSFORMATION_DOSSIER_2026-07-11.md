# KoreNet Master Transformation Dossier

**Decision date:** 11 July 2026  
**Classification:** Board, regulator, auditor and banking-partner controlled  
**Accountable executive:** Group CEO  
**Executive owner:** Chief Transformation Officer (CTO2)  
**Assurance owners:** Chief Risk Officer (CRO), Chief Compliance Officer (CCO), Chief Information Security Officer (CISO), Internal Audit  
**Status rule:** `CONFIRMED` means executable code plus test or runtime evidence; `PARTIAL` means a real component exists but the end-to-end control is incomplete; `CATALOGUE` means declaration, interface, flag, script or manifest only; `MISSING` means no adequate implementation evidence. No status implies production approval.

**Implementation milestone (11 July 2026):** all 30 ranked capabilities now have implemented, executable control cores and focused validation; no ranked capability remains `MISSING`. All 30 remain `PARTIAL` because production completion requires one or more external/durable gates stated in its row: live data adapters, durable stores, Azure deployment, independent keys/signatures, counterparties, legal approvals, regulator/scheme/venue certification, runtime evidence or independent assurance. This milestone authorises no deployment, payment, trade, card issuance, mint, burn, custody movement, freeze or regulatory submission.

## 1. Executive Master Summary

KoreNet has credible control primitives: exact-phrase runbook confirmation, RS256 approval envelopes, PNR fail-closed preflight, LICK signing, structured EventBus error routing, fleet identity contracts, card services, treasury services and deployment inventories. It does not yet have one independently evidenced, consistently enforced operating system across governance, deployment, trading, card scheme operations and digital assets. The principal failure is the gap between declared capability and proven capability. Interfaces, feature flags, generated manifests and scripts have sometimes been treated as if they were operationally complete.

This is happening because service growth has outrun domain ownership, release evidence, schema authority and production certification. Manual endpoint pinning, mutable image practices, environment-variable bypasses, naming collisions, incomplete cross-domain approval provenance and residual credentials demonstrate that policy exists but is not uniformly encoded at every boundary.

The danger is not merely outage. It is loss of authority-chain integrity, unauthorised or irreconstructable action, inaccurate financial reporting, regulatory breach, unreconciled balances, uncontrolled minting, cardholder loss and inability to prove who approved what. “Pandora” is unverified and has no authority. Any command attributed to Pandora is contested input and must be quarantined.

**Do immediately:** freeze expansion; establish incident command; reset the authority registry; disable unverified identities; remove production bypass variables; rotate residual credentials; make PNR discovery self-healing; pin images by digest; reconcile all financial stores; and establish signed daily evidence packs.

**Stop immediately:** treating catalogue entries as implemented; direct production changes outside approved runbooks; runtime dependency installation; mutable tags; selector-less critical services; shared credentials; manual OTP relaying; approval through chat alone; new card/trading/mint activation; and claims of regulatory readiness without independent evidence.

**Accelerate:** durable approval provenance, evidence brokerage, schema governance, reconciliation controls, immutable deployment attestations, sanctions integration, reserve attestations, card processor certification and trading control-plane implementation.

**Solid way forward:** operate a 30-day controlled recovery, then build only through domain-owned, policy-gated, evidence-producing services. Every critical request must pass identity, authority, policy, segregation-of-duties and evidence checks before execution. No feature advances stages without executable tests, signed deployment proof, reconciliation evidence and accountable acceptance.

## 2. Current System Issues: Full Register

Financial impact uses directional exposure because quantified loss data was not supplied. The CFO must quantify each exposure within seven days.

| ID / class / state | Description and root cause | Business, financial, security and governance impact | Urgency and containment | Permanent fix / owner |
|---|---|---|---|---|
| I01 Governance and authority / PARTIAL | Policy is documented, but enforcement varies by service; growth outpaced control-plane adoption. | Inconsistent decisions; loss or delay exposure; bypass risk; board cannot prove uniform control. | Critical: change freeze and authority reset in 24h. | Central Policy Decision Point (PDP), Policy Enforcement Points (PEPs), certification gate / CCO+CISO. |
| I02 Approval/trust chain / PARTIAL | RS256 envelopes, durable atomic nonce consumption and bounded integrity-verified accepted-approval queries exist; cross-domain execution chains, external immutability, historical key-version verification and chat/OTP governance remain incomplete. | Coerced or disputed approval; unauthorised loss; impersonation; defective mandate. | Critical: single-use OTP quarantine, two-person verification and retained authority-key versions. | Externally anchored provenance ledger with HSM-backed authority history / Identity & Authority Lead. |
| I03 Pandora / MISSING | Pandora has no verified identity, mandate, key, legal role or approved interface. | Command confusion; direct financial loss; impersonation; approval-chain corruption. | Critical: deny and isolate every Pandora-attributed command. | Keep permanently untrusted unless board-approved onboarding completes / Corporate Secretary+CISO. |
| I04 Architecture fragmentation / PARTIAL | Duplicate APIs, thin modules, scripts and distributed service claims lack bounded ownership. | Slow recovery; duplicate spend; larger attack surface; unclear accountability. | High: freeze duplicate creation and publish canonical service map. | Domain architecture, API contracts and retirement programme / Chief Architect. |
| I05 Environment/deployment drift / PARTIAL | Pinned Argo revisions, generated/source divergence, mutable pull behaviour and runtime installs. | Outages and delayed releases; operational cost; supply-chain risk; uncontrolled change. | Critical: digest pinning, no runtime install, signed release inventory. | GitOps evidence gate with provenance and rollback proof / Platform SRE. |
| I06 Integration gaps / PARTIAL | PNR endpoint pinning, incomplete bank identifiers and unverified external connectors. | Failed gates and partner delays; trapped liquidity; spoofed endpoints; unclear acceptance. | Critical: selector-based discovery and connector quarantine. | Certified connector framework with conformance tests / Integration Lead. |
| I07 Operational instability / PARTIAL | Pod churn, naming collisions, capacity pressure and noisy registry failures increase manual recovery. | Availability loss; recovery expense; operator error; weak change governance. | Critical: incident command and safe topology cleanup. | SLO-led SRE, capacity model, fault injection and automated rollback / SRE Lead. |
| I08 Audit/observability / PARTIAL | Structured logs and topics exist, but end-to-end evidence completeness and alert destinations are not proven. | Audit qualification; investigation cost; tampering undetected; non-repudiation gap. | Critical: evidence completeness scan and invalid alert-destination removal. | WORM evidence broker, trace graph and daily completeness proof / Audit Platform Lead. |
| I09 Treasury/liquidity / PARTIAL | Optimisation services exist; independent limit, valuation and actual bank-balance proof are incomplete. | Liquidity shortfall; misstated exposure; manipulated inputs; unauthorised intervention. | Critical: advisory-only mode and daily nostro proof. | Treasury control plane, limit engine and signed bank attestations / Treasurer+CRO. |
| I10 Card issuing / PARTIAL | Card lifecycle services exist; scheme processor certification, HSM ceremonies, PCI scope and chargeback E2E evidence are incomplete. | Scheme fines, fraud and settlement loss; key compromise; unapproved issuing. | High: prohibit live issuance until certification. | Certified issuer-processor stack described in §9 / Cards GM. |
| I11 Trading / MISSING/PARTIAL | UETR lookup exists, but institutional front/middle/back office, pre-trade risk and surveillance are not evidenced. | Market/credit loss; abuse undetected; unauthorised orders; regulatory breach. | Critical: no live trading; market-data read-only. | Governed trading platform described in §10 / Trading GM+CRO. |
| I12 Compliance/regulatory / PARTIAL | AML service names exist; authoritative sanctions feeds and transaction-level enforcement are not proven everywhere. | Fines, licence loss and de-banking; prohibited transactions; weak accountability. | Critical: manual compliance gate for all high-risk activity. | Unified compliance decision service with legal-rule lineage / CCO. |
| I13 Digital asset/custody / PARTIAL | Wallet, HSM and mint interfaces exist; reserve proof, segregation, freeze, supply atomicity and lifecycle tests are incomplete. | Unbacked issuance or asset loss; key compromise; fiduciary breach. | Critical: mint/burn disabled; custody withdrawals dual-gated. | Architecture in §11, licence-specific activation / Digital Assets GM+CISO. |
| I14 Cryptography/security / PARTIAL | mTLS/JWT/LICK policy exists; legacy shared PFX material, key-rotation evidence and runtime enforcement vary. | Identity compromise and forged approvals; fraud; control invalidation. | Critical: revoke/rotate, inventory keys and verify trust stores. | HSM-backed crypto service, ceremonies and continuous verification / CISO. |
| I15 Data/schema ownership / MISSING/PARTIAL | No uniformly evidenced authoritative schema registry, lineage or data-contract enforcement. | Inconsistent balances; reconciliation cost; injection/tampering; disputed ownership. | High: freeze incompatible schema changes. | Versioned schema registry, owners and compatibility gates / Chief Data Officer. |

## 3. Rapid Stabilisation: 0–30 Days

| Window | Objectives and actions | Owners / dependencies | Governance checkpoints | Success criteria / fail-closed controls |
|---|---|---|---|---|
| 0–24h | Activate gold incident command; freeze non-remediation releases; publish trusted authority registry; revoke unknown/Pandora identities; inventory production images/keys/endpoints; disable prod bypass flags; require signed channel for decisions; snapshot ledgers, queues, vault references and bank statements. | Incident Commander; CISO; SRE; Treasurer; CCO. Needs board mandate, HSM/KV access and bank statements. | CEO opens incident; Corporate Secretary records authority; CRO approves financial containment; Internal Audit seals baseline. | 100% critical services inventoried; no unknown authority enabled; no mint/live trading/new issuance; every blocked request emits evidence. |
| 24–72h | Replace PNR static endpoints; rotate residual credentials; pin critical images by digest; reconcile ledger-to-bank-to-rail; establish war-room RACI; validate alerts; quarantine stale replicas and incomplete connectors; test recovery. | SRE, Vault, Ledger, Integration. Needs maintenance windows and counterparties. | Four-eyes for every production change; change ticket, approval envelope, deployment attestation and rollback record. | PNR survives pod rotation; zero known shared secrets; reconciliation breaks classified; rollback test passes; any uncertainty blocks execution. |
| 3–7d | Validate durable approval provenance in the target environment; create evidence broker MVP; enforce production policy denying bypass flags/mutable tags/runtime installs; certify canonical service map; complete liquidity and settlement confidence report; execute tabletop Pandora scenario. | Identity, Audit Platform, DevSecOps, Treasury. | Architecture Review Board (ARB), CISO threat review, CCO control mapping, Internal Audit sampling. | 100% state changes have durable provenance; evidence completeness ≥99.9%; zero unexplained balances; contested commands isolated. |
| 8–30d | Close root causes; implement schema registry and release proof gate; establish SLOs/error budgets; certify disaster recovery; complete cards/trading/digital-assets gap assessments; approve target operating model and funded roadmap. | CTO2 and domain leads. Depends on vendor evidence and regulator engagement. | Weekly Transformation Risk Committee; board day-30 go/no-go; independent control validation. | No Sev-1 repeat; RTO/RPO proven; all critical gaps have funded owner/date; expansion remains blocked until stage gates pass. |

**Audit-safe communication:** only registered identities, signed envelopes and case-linked messages are authoritative. Voice, email, Teams, SMS and OTP are evidence inputs, never sufficient execution authority. The incident log is append-only; decisions record issuer, mandate, scope, expiry, dissent and resulting artefacts.

**Reconciliation restoration:** prove opening balance; ingest independently sourced bank/chain/scheme records; match by immutable reference; classify timing, amount, reference and missing-entry breaks; dual-approve adjustments; obtain controller sign-off; publish signed close certificate.

## 4. Target Operating Model

| Control | Final model |
|---|---|
| Decision rights | Board sets risk appetite and reserved matters; CEO owns strategy; CRO may veto risk; CCO may veto legality; CISO may veto security; CFO/Treasurer own financial limits; domain owners own service outcomes; operators cannot approve their own changes. |
| Authority chain | Board mandate → registered role → named identity → hardware-bound credential → signed approval envelope → scoped policy decision → execution token → evidence receipt. Absence or mismatch denies. |
| Approval flow | Request → schema validation → risk/compliance evaluation → segregation-of-duties check → quorum signatures → PNR/kill-switch preflight → time-bound execution → reconciliation → evidence close. |
| Escalation | Service owner → Incident Commander → accountable executive → CEO; CRO/CCO/CISO retain independent stop authority; board notified for material threshold breach. |
| Emergency override | No unilateral override. Two of CEO/CRO/CCO plus CISO for cyber effects; narrow scope; ≤30 minutes; HSM signed; automatic expiry; immutable reason; post-event review within 24h. Cannot override sanctions, reserve backing or legal prohibition. |
| Separation of duties | Requester, approver, deployer, reconciler and auditor are distinct. PAM prevents role co-residence; exceptions require board-risk approval and expire automatically. |
| Quorum | Ordinary high-risk: 2-of-3 domain, risk, compliance. Critical funds/mint/key: 3-of-5 including finance, risk and security. No bot or named signal counts as a human quorum member. |
| Audit evidence | Request, policy version, input hashes, identities, signatures, timestamps, nonce, decision, deployment digest, runtime trace, financial result, reconciliation and closure; WORM retention by jurisdiction. |
| Policy lifecycle | Legal source → control owner → policy-as-code → tests → independent approval → signed version → staged deployment → monitoring → periodic review → revocation. |
| Release governance | SBOM, SAST/DAST, tests, signed build, immutable digest, config diff, migration/rollback proof, owner and quorum approval; progressive delivery; automatic stop on SLO/control breach. |
| Incident governance | Single Incident Commander; severity matrix; protected evidence; regulator/partner notification matrix; no destructive remediation before capture unless safety requires it. |

## 5. Top 30 Missing Features, Modules and Integrations

Each item is a complete delivery obligation. “MVP” is the minimum production candidate, not permission to process live value.

| # | Capability / category / state | Problem, criticality and placement | Owner / dependencies | Security and compliance model | MVP → full scope / impact / priority |
|---|---|---|---|---|---|
| 1 | Authority Provenance Ledger / Governance / PARTIAL | Accepted runbook approvals are atomically retained with durable nonce consumption and exposed through a bounded read-only integrity-verified query, but end-to-end approval/execution chains remain distributed; L8/L9. | Identity; HSM, PDP, evidence broker. | RS256 envelope, hashed nonce/parameters/envelope, retained signature, deterministic record digest and audited query access; external WORM anchoring and key-version history remain open. | Atomic tamper-evident records and bounded query implemented → historical signature verification, cross-domain chain, external anchor and revocation. P0. |
| 2 | Unified Policy Decision Service / Policy / PARTIAL | A reusable typed PDP core now provides immutable versioned rules, deny-overrides, obligations, deterministic lineage, offline evaluation and audited fail-closed decisions; service-wide enforcement remains inconsistent; L8/L11. | CCO; legal rule catalogue, identity. | No dynamic expression execution; unknown policy, no matching permit, unavailable source and failed audit all fail closed. Signed policy bundles, durable registry, PEP SDK adoption and legal-rule mapping remain open. | PDP core and immutable in-memory catalogue implemented → durable signed registry, service endpoint/SDK, policy lifecycle and fleet adoption. P0. |
| 3 | Evidence Broker / Audit / PARTIAL | Logs do not yet prove complete transactions end to end; L12. | Audit Platform; EventBus, WORM store. | Existing hash-chain/bundle primitives plus a tested shadow-mode evaluator provide deterministic SHA-256 completeness proofs, strict correlation metadata, exact coverage and missing-evidence findings. | Completeness evaluation implemented → connect read-only evidence sources, persist/sign proofs, schedule scans, publish governed events and deliver regulator portal. P0. |
| 4 | Production Configuration Admission Controller / Deployment / PARTIAL | Bypass/env/image drift; L10. | SRE; GitOps, policy engine. | Tested rendered-manifest checks deny PNR bypasses, privileged mode, host namespace access and privilege escalation; production Helm output is post-rendered to an ACR-resolved digest. Gatekeeper live enforcement is not independently verified. | CI/render and digest checks implemented → verify cluster admission, extend secret-reference enforcement and add runtime attestation. P0. |
| 5 | Reconciliation Control Plane / Ledger / PARTIAL | Fragmented matching and thin core ledger; L4. | Ledger; banks, schemes, chains. | Immutable entries, dual adjustments, exact decimal; financial-control evidence. | Daily 3-way matching → continuous multi-rail reconciliation. P0. |
| 6 | Canonical Schema Registry / Data / PARTIAL | KoreMessages now owns an immutable linked version chain with domain owner, evidence-retention class, data classification, deterministic schema digest, exact-version resolution, backward-compatibility checks and fail-closed recursive JSON-path/type validation; other API/event/data contracts remain fragmented. | CDO; API/event owners. | Authenticated signed ingestion binds canonical payload, schema and correlation/causation/idempotency/key metadata; production replay control uses atomic Azure Table creation through Workload Identity, with hashed row keys and exact canonical-hash conflict comparison. A deployable Bicep/Helm contract defines a dedicated table and identity with table-scoped data-plane RBAC and exact AKS OIDC subject; namespace is mandatory and the validated ARM-output adapter rejects namespace, endpoint, client-ID or table mismatches. Missing endpoint/client ID fails chart rendering. KoreMessages is registered in canonical build/fleet/deploy inventories; its chiseled non-root image and read-only pod contract build/render successfully, and required image failures are blocking. Live ACR digest, Azure provisioning and multi-instance proof, durable signing-key infrastructure, complete standards profiles and PII classification remain open. | Signed authenticated message registry, durable replay adapter, hardened image and least-privilege release contract implemented → publish immutable image, provision and prove live multi-instance replay, durable key lifecycle, complete ISO/FIX/FpML adapters, lineage and quality SLAs. P0. |
| 7 | Trusted Connector Framework / Banking rails / PARTIAL | Connector claims lack uniform certification; L1/L3. | Integration; bank sandboxes, HSM. | mTLS, message signing, idempotency, rate limit, replay protection; SWIFT/ISO controls. | One certified rail adapter → SWIFT/RTGS/SEPA/ACH/PayShap catalogue. P0. |
| 8 | Treasury Limit and Position Engine / Treasury / PARTIAL | Optimisation lacks independent authoritative limits; L3/L5. | Treasurer+CRO; bank data, FX oracle. | Four-eyes limit changes, stale-data deny, exact decimal. | Intraday position/limit blocks → stress, collateral and funding optimisation. P0. |
| 9 | Durable Idempotency and Nonce Service / Orchestration / PARTIAL | Approval-envelope replay is durably blocked across restarts and produces a Key Vault RS256-signed acceptance receipt; KoreMessages now has a production Azure Table replay adapter, but idempotency is not yet universal across commands/messages; L2/L8. | Core; HA datastore, clock service. | Azure Table atomic create, irreversible nonce/idempotency-key hashes, exact payload conflict detection and non-exportable versioned receipt-signing key; production message ingestion fails startup when Table configuration/access is absent. Tenant partitioning, live HA proof and cross-domain adoption remain open. | Approval nonce persistence, signed acceptance receipts and message replay persistence implemented → live multi-instance proof and all command/message idempotency. P0. |
| 10 | Deployment Proof Gate / Resilience / PARTIAL | CI now binds an ACR-resolved image digest, digest-post-rendered Helm manifest, SPDX SBOM, passed policy result, Git commit and correlation ID into a deterministic self-verified proof artifact; live running identity remains uncertain; L10/Ω. | DevSecOps; CI, registry, GitOps. | Tag-only images, invalid digests, missing/invalid SBOM, failed policy and evidence tampering are rejected; Helm applies the same digest post-renderer and failures fail the job. Cosign verification, signed/SLSA attestation and live digest comparison remain open. | Deterministic image+config+SBOM+policy proof implemented → signature verification, signed provenance and runtime measured-state attestation. P0. |
| 11 | Card Issuer Processor Adapter / Cards / PARTIAL | Internal services lack certified scheme processor path; L1/L4. | Cards; sponsor bank/processor. | PCI, HSM PIN boundary, idempotent auth. | Authorise/clear/reverse adapter → multi-processor routing and certification. P1. |
| 12 | Card Scheme Clearing/Reconciliation / Cards / PARTIAL | Scheme files, fees and presentments not proven E2E; L4/L7. | Cards+Ledger; Visa/Mastercard processor. | Signed file custody, duplicate control, exact settlement. | Daily file matching → real-time exception workflow. P1. |
| 13 | Card Disputes/Chargebacks Engine / Cards / PARTIAL | Full case lifecycle not evidenced; L7. | Cards Ops; processor, CRM. | Role segregation, evidence deadlines, PII controls. | Intake and deadline queue → representment/arbitration automation. P1. |
| 14 | 3DS/SCA Orchestration / Cards / PARTIAL | Scheme-grade authentication proof incomplete; L2/L5. | Cards+Identity; ACS/DS vendor. | Risk-based auth, cryptogram validation, PSD2 evidence. | Certified ACS adapter → adaptive SCA and exemptions. P1. |
| 15 | Card Key Ceremony Service / Crypto / PARTIAL | HSM exists; scheme key lifecycle not proven; L9. | CISO+Cards; certified HSM/QSA. | Dual custody, split knowledge, TR-31/TR-34, rotation. | Documented ceremony → automated inventory and compromise response. P0. |
| 16 | Trading Order Management System / Trading / PARTIAL | KoreTradeX is restricted to authenticated read-only risk, surveillance, exposure, reconstruction and UETR services; no OMS order lifecycle, scenario execution or venue routing is exposed; L1/L4. | Trading; venues, market data. | Simulation APIs and approval infrastructure are excluded from the normal solution. Production trading remains denied until a complete durable OMS, maker-checker controls, immutable event journal, authoritative risk sources, FIX identity/session signing, independent drop copy, recovery and venue certification are implemented and approved. | Read-only trading controls implemented → separately governed production OMS, authoritative adapters, FIX/venue integration, drop copy and certification. P1. |
| 17 | Pre-Trade Risk Engine / Trading / PARTIAL | KoreTradeX exposes a read-only evaluator with kill switch, market-data freshness, restricted instrument, sanctions, fat-finger, price collar/spread, counterparty credit and concentration controls; no OMS/venue release integration is proven; L5. | CRO+Trading; positions, reference data. | Exact decimal arithmetic, UTC freshness, fixed finding order, deterministic SHA-256 proof and fail-closed invalid inputs; endpoint returns `READ_ONLY_RISK_CLEAR/BLOCKED`, never issues execution authority and cannot route an order. | Read-only hard limits implemented → authoritative position/reference/sanctions adapters, independent limit store, margin controls and synchronous OMS PEP. P0 before trading. |
| 18 | Market Surveillance Platform / Compliance / PARTIAL | KoreTradeX now provides deterministic shadow evaluation for wash trades, spoofing, layering, front-running indicators and marking-the-close with evidence IDs and SHA-256 batch proof; no live feed or case lifecycle is proven; L6/L8. | CCO; orders, trades, communications. | Exact decimal inputs, UTC windows, beneficial-owner identity, deterministic alert ordering and fail-closed validation; evaluator cannot cancel orders, freeze accounts or file reports. | Core typology alerts implemented → independent drop-copy/order/comms ingestion, legal retention, case management, model governance and cross-market analytics. P0 before trading. |
| 19 | Trade Reconstruction and Reporting / Trading / PARTIAL | KoreTradeX reconstructs ordered order-to-settlement lifecycle events with duplicate, sequence-origin/gap, clock-regression, predecessor, terminal and post-terminal findings plus a deterministic event hash chain; regulator submission is not implemented; L6/L12. | Trading Ops+CCO; clocks, reference data. | Public caller-supplied events are explicitly marked authenticity-unverified and cannot return `Complete=true`; UTC/hash-shape/source/predecessor/terminal controls still apply. Authoritative event-store/signature verification remains open. | Non-authoritative deterministic preview implemented → signed WORM ingestion, trusted clocks, reference-data snapshots, jurisdiction packs and submission/correction workflow. P0 before trading. |
| 20 | Market/Credit Exposure Engine / Risk / PARTIAL | KoreTradeX now computes exact-decimal gross/net exposure, unrealized P&L, counterparty/instrument concentration, hard-limit findings and deterministic stress shocks with stale/future mark denial; authoritative source integration is not proven; L5. | CRO; positions, prices, counterparties. | Shadow-only report with UTC marks, unique positions, positive prices, deterministic aggregation/proof and fail-closed limits. Independent valuation, durable limit approvals, margin/XVA/capital and live PEP remain open. | Exposure/P&L/stress evaluator implemented → authoritative positions/prices, model validation, collateral/margin, XVA/capital and continuous enforcement. P1. |
| 21 | Digital Asset Supply Controller / Digital assets / PARTIAL | Mint/burn atomicity and cap proof incomplete; L4/L8. | Digital Assets+CFO; reserve oracle, HSM. | 3-of-5 mint quorum, atomic supply lock, burn proof, legal eligibility. | Mint disabled except sandbox; signed supply journal → licensed multi-chain controller. P0. |
| 22 | Proof-of-Reserves Attestation / Transparency / PARTIAL | Sovereign Core evaluates eligible unencumbered fresh reserves against same-currency liabilities using exact decimals and policy-bound Merkle/evaluation hashes; public caller evidence is forced to authenticity-unverified preview and cannot pass; output is not an attestation; L3/L12. | CFO+Independent Auditor; custodian APIs. | Duplicate evidence, currency mismatch, stale/future evidence, encumbrance, missing sets and unverified authenticity fail closed; stale liabilities remain in the conservative denominator. Custodian source verification, liability inclusion proofs and auditor signing remain open. | Fail-closed policy-bound preview implemented → custodian/liability adapters, independent auditor key, privacy proofs, publication and continuous attestations. P0. |
| 23 | Institutional Custody Orchestrator / Custody / PARTIAL | Wallet interfaces lack complete policy/segregation workflow; L2/L9. | Custody GM+CISO; HSM/MPC, compliance. | MPC/HSM, address allow-list, delays, quorum, travel rule. | Deposit/withdraw sandbox → segregated hot/warm/cold custody. P0. |
| 24 | Digital Asset Freeze/Recovery Engine / Governance / PARTIAL | Sovereign Core evaluates freeze/release control orders using server-derived time, configured trusted legal authorities, approver keys/roles and active-freeze state; caller trust context is no longer accepted. It cannot alter a wallet or chain; L8/L11. | CCO+Custody; chain capabilities, court-order workflow. | Approval signatures bind order digest, approver KoreID and role; self-asserted roles/trust anchors, undefined actions, missing keys and forged signatures fail closed. Durable governed key/role and active-state repositories, revocation, legal-case state, wallet PEP and chain recovery remain open. | Server-context authority-bound freeze/release validation implemented → durable authority/legal-case/state store, custody withdrawal PEP, expiry scheduler, chain adapters and forensic recovery. P0. |
| 25 | Chain Indexer and Analytics Gateway / Digital assets / PARTIAL | Sovereign Core now builds a read-only ordered chain index with height/parent/clock continuity, duplicate transaction detection, confirmation-based finality, risk labels and deterministic index proof; no node ingestion or query gateway is proven; L1/L12. | Data+Compliance; nodes, analytics vendor. | Invalid hashes/values/timestamps fail closed and parent mismatch exposes reorg evidence. Persistent multi-chain index, RPC adapters, sanctions enrichment and API remain open. | Reorg/finality index core implemented → supported-node ingestion, durable index, chain-risk enrichment and query gateway. P1. |
| 26 | Unified Sanctions/AML Decision Service / Compliance / PARTIAL | Named services do not prove authoritative enforcement; L5/L6. | CCO; OFAC/UN/EU/HMT and local feeds. | Versioned lists, fuzzy-match governance, case review, deny on unavailable high-risk path. | Screening API+case queue → continuous customer/address/transaction monitoring. P0. |
| 27 | Customer Asset Segregation Ledger / Ledger / PARTIAL | Ledger Core now verifies customer asset/liability coverage per asset and per `(legal entity, beneficial-owner KoreID, asset)`, insolvency-remote flags, account ownership/purpose consistency, exact transaction debit/credit balance and known accounts; duplicate account snapshots and cross-customer netting cannot conceal shortfalls; no durable dedicated subledger is proven; L4/L11. | CFO+Legal; custody, cards, treasury. | Exact decimal arithmetic, owner-isolated unique-account coverage, duplicate findings, evidence hashes, deterministic findings/report hash and shadow-only output; legal insolvency remoteness remains counsel/custodian evidence, not a software assertion. | Segregation snapshot/journal verifier implemented → durable per-client subledgers, trust/legal-entity adapters, continuous close and independent attestations. P0. |
| 28 | Runtime Control Validator / Ω / PARTIAL | A read-only validator now evaluates runtime snapshots for PNR armed state, clear kill switch, service readiness, digest-pinned images, forbidden PNR bypass and fresh evidence, producing deterministic PASS/FAIL proof; no collector or auto-isolation exists; Ω runtime. | SRE+CISO; telemetry, admission data. | Missing contract or violations fail closed; validator performs no restart, patch or isolation. Signed snapshots, continuous collection, EventBus/Teams routing and governed isolation remain open. | Critical snapshot invariant validator implemented → trusted collectors, signed measured state, continuous alerts and governed auto-isolation. P1. |
| 29 | Resilience and Chaos Certification / Ω / PARTIAL | Recovery evidence is incident-driven; L10/Ω. | SRE; test environments, vendor participation. | Non-production by default, bounded blast radius, abort gate. | Quarterly critical-path tests → continuous resilience certification. P1. |
| 30 | Trust Transparency Portal / Trust / PARTIAL | Common.Fabric builds deterministic role-scoped evidence catalogues with disclosure classes, integrity-hash validation and sensitive-field redaction; KoreNet.API exposes an authenticated controller with server-derived least-privilege role hierarchy; no external portal or access grant exists; L12. | Corporate Affairs+Audit; evidence broker. | Public/partner/regulator/internal-audit visibility is derived from authenticated claims, not request data; unknown roles fall back to public and invalid evidence fails closed. Durable access logs, signed reports, legal disclosure approval and portal hosting remain open. | Authenticated read-only catalogue implemented → durable evidence room, signed packs, legal approval and partner/regulator portal. P2. |

## 6. Top 15 Improvements to the Current Fleet

| # | Current weakness → improved design | Technical change | Stability / trust / governance effect and implementation note |
|---|---|---|---|
| 1 | Static PNR endpoints → selector-based discovery | Kubernetes selectors, readiness gates and endpoint tests. | Removes pod-IP repair; prove rolling-update survival. |
| 2 | Durable nonce record lacks universal cross-domain semantics → complete idempotency service | Extend the bounded verified query and signed acceptance receipt with retained key-version history, tenant partitioning and common command/message adoption. | Preserves closed replay window while making provenance independently reconstructable across services. |
| 3 | Mutable/declarative images → signed digests | Cosign/Notary, SBOM, digest-only admission. | Deterministic rollback and supply-chain proof. |
| 4 | Source/render/live drift → one GitOps evidence chain | Render once, sign, compare live state, reject unmanaged changes. | Reduces outages and establishes accountable release state. |
| 5 | Environment bypass → production-deny policy | Admission rule rejects `PNR_PREFLIGHT_DISABLED` and insecure defaults. | Converts convention into enforced governance. |
| 6 | Duplicate API naming → canonical service identity | Rename, remove orphan ingress/replicas, reserve DNS/ports. | Prevents wrong-image rollouts; preserve aliases during migration. |
| 7 | Runtime pip install → hermetic images | Lockfiles, offline build, vulnerability scan. | Faster reliable start and reproducible evidence. |
| 8 | Broad fleet claims → capability certification registry | Store owner, status, tests, deployment, control and expiry evidence. | Stops catalogue/implementation confusion. |
| 9 | Thin error logs → evidence graph | Correlation/causation IDs across request, policy, execution and reconciliation. | Faster investigation and defensible non-repudiation. |
| 10 | Inconsistent health checks → semantic readiness | Readiness validates dependencies and control gates without moving value. | Stops false green; health endpoint remains non-sensitive. |
| 11 | Capacity surprises → governed capacity envelope | Requests/limits, PDB, autoscaling bounds, load model and cost approval. | Predictable recovery and spend. |
| 12 | Shared/legacy key material → per-service HSM identities | Rotate, revoke, inventory and attest key use. | Limits compromise blast radius. |
| 13 | Manual reconciliation → continuous exception workflow | Canonical matching engine, aging, owners and signed close. | Raises financial confidence and regulator trust. |
| 14 | Service-specific policy → common PEP SDK | Typed policy calls, deny fallback, cached signed bundles. | Uniform authority and compliance enforcement. |
| 15 | Ad hoc operations → SLO/error-budget governance | Service tiers, burn alerts, freeze releases on exhausted budget. | Makes reliability a release decision, not a dashboard metric. |

## 7. Top 20 New Features to Build Now

| # | Feature / description | Business, technical and legitimacy impact | MVP → full version |
|---|---|---|---|
| 1 | Control Room: one read-only operational view of health, gates, approvals and breaks. | Faster command; correlated state; common board/audit truth. | Critical services → all domains with evidence drill-down. |
| 2 | Authority Registry Console: manage mandates, roles, keys and expiry. | Prevents false command; typed identity; provable delegation. | Read/disable → quorum-governed lifecycle. |
| 3 | Approval Timeline: human-readable provenance graph. | Faster disputes; trace linkage; non-repudiation. | Per runbook → cross-domain graph. |
| 4 | Contested Command Inbox: isolate unverified/Pandora inputs. | Prevents coercion; quarantine workflow; transparent adjudication. | Manual review → automated risk scoring/OOB challenge. |
| 5 | Reconciliation Cockpit: bank/ledger/rail break management. | Protects cash; canonical matching; controller confidence. | Daily breaks → continuous close. |
| 6 | Liquidity Guard: hard intraday position and funding limits. | Prevents shortfall; exact-decimal engine; prudent treasury evidence. | Alert/block → stress-aware optimisation. |
| 7 | Release Evidence Pack Generator. | Reduces change risk; bundles SBOM/tests/digest/config; audit-ready releases. | CI artefact → signed searchable evidence room. |
| 8 | Service Capability Register. | Stops overclaiming; links code/runtime/tests; improves partner disclosure. | Core fleet → expiry-based certification. |
| 9 | Schema Contract Portal. | Reduces integration failures; compatibility analysis; assigns data accountability. | Registry/read view → approval workflow and lineage. |
| 10 | Partner Connector Sandbox. | Shortens bank onboarding safely; deterministic simulator; proves conformance. | ISO 20022 test rail → multi-rail certification suite. |
| 11 | Card Spend Policy Engine. | New controlled product; real-time MCC/merchant/amount rules; transparent customer controls. | Virtual-card limits → budgets, velocity and delegated spend. |
| 12 | Card Dispute Workspace. | Reduces loss/SLA breaches; evidence deadlines; fair customer treatment. | Case intake → scheme automation. |
| 13 | 3DS Risk Orchestrator. | Lowers fraud/friction; certified auth routing; SCA evidence. | Vendor adapter → adaptive multi-ACS. |
| 14 | Trading Venue Certification Adapter. | Proves protocol and operational readiness without exposing production order routing. | Certified conformance tests → venue-certified UAT. |
| 15 | Pre-Trade Control Console. | Makes risk limits visible; policy-backed blocks; accountable overrides. | Read-only limits → governed limit proposals. |
| 16 | Surveillance Case Manager. | Detects abuse; links orders/comms; complete compliance disposition. | Core typologies → cross-market analytics. |
| 17 | Custody Withdrawal Policy Engine. | Reduces key/transfer loss; allow-lists, delay and quorum; fiduciary proof. | Sandbox withdrawals → tiered hot/warm/cold flow. |
| 18 | Reserve Attestation Dashboard. | Builds issuer credibility; reconciles reserves/liabilities; independent assurance. | Daily signed statement → privacy-preserving real-time proof. |
| 19 | Chain Risk Explorer. | Improves AML and incident response; indexed lineage; defensible screening. | One chain → supported multi-chain graph. |
| 20 | Regulatory Evidence Room. | Speeds exams and partner diligence; controlled disclosure; signed immutable packs. | Role-based downloads → continuous control reporting. |

## 8. Ten Controls to Counter “Pandora”

Pandora remains an unverified signal, never an authority principal.

| # / control / owner | Threat | Prevention and detection | Containment, evidence and fail-closed behaviour |
|---|---|---|---|
| 1 Signed approval envelopes / Identity Lead | Fake authority/impersonation | HSM-backed RS256, scope/expiry/nonce; verify issuer, signature and mandate. | Quarantine invalid input; retain envelope/hash/verification trace; deny. |
| 2 Authority allow-list / Corporate Secretary | Invented or revoked role | Board-approved registry with hardware identity and expiry; alert unknown IDs. | Disable identity and dependent tokens; signed registry snapshot; deny unknown. |
| 3 Approval provenance ledger / Audit Lead | Hidden override/repudiation | Append-only quorum graph; detect missing predecessor or duplicate nonce. | Freeze affected execution chain; WORM graph and timestamps; deny incomplete chain. |
| 4 OTP quarantine / CISO | OTP coercion or relay | OTP never authorises value movement; bind to session/device/purpose; detect velocity/device change. | Lock session, contact user OOB; retain challenge telemetry; deny on doubt. |
| 5 Out-of-band verification / Risk Ops | Compromised primary channel | Verify through registered second channel and known contact; detect channel mismatch. | Hold request pending human case; signed call-back record; timeout denies. |
| 6 Dual-control release / Domain Controller | Single insider or compromised account | Distinct requester/approver with PAM conflict checks; detect role collision. | Revoke release token; retain both signatures and policy result; no quorum means no action. |
| 7 Emergency override governance / CEO+CRO+CISO | “Emergency” used to bypass | Narrow pre-registered procedures, 3-party quorum, auto-expiry; alert every invocation. | Kill switch and mandatory review; full reason/scope/result evidence; prohibited laws cannot be overridden. |
| 8 Forensic logging / SOC | Unauditable execution/log deletion | WORM remote logs, hash chains and trusted time; detect sequence gaps/tampering. | Isolate service and preserve memory/disk artefacts; gap itself fails assurance and blocks further action. |
| 9 Execution-path validation / SRE | Hidden route or substituted binary | Signed workflow graph, image digest and endpoint identity; compare runtime path to approved path. | Terminate token and isolate workload; deployment/runtime attestations; mismatch denies. |
| 10 Contested-command isolation / Incident Commander | Fragmented command chains | All Pandora/unknown claims enter a non-executable case queue; correlate impersonation campaigns. | No token or tool access; preserve content/metadata and adjudication; release only after new valid request from trusted authority. |

## 9. Card Issuing: Hardware and Software Architecture

### Minimum viable architecture

```mermaid
flowchart LR
  UI[Customer and Admin Apps] --> APIGW[WAF/API Gateway]
  APIGW --> IAM[CIAM and Staff IAM]
  APIGW --> CMS[Card Management System]
  CMS --> POLICY[Spend and Product Policy]
  CMS --> PROC[Certified Issuer Processor]
  PROC --> NET[Card Network/Sponsor Bank]
  PROC --> FRAUD[Fraud and 3DS Orchestrator]
  PROC --> TOK[Network Tokenisation]
  PROC --> LEDGER[Card Subledger]
  NET --> CLEAR[Clearing and Settlement]
  CLEAR --> RECON[Three-Way Reconciliation]
  CMS --> DISPUTE[Disputes and Chargebacks]
  HSM[PCI HSM Cluster] --> PROC
  HSM --> TOK
  HSM --> PIN[PIN/CVV/EMV Key Ceremonies]
  EVIDENCE[Evidence Broker] --- CMS
  EVIDENCE --- PROC
  EVIDENCE --- RECON
```

**Issuer processor:** outsource initially to a scheme-certified processor and sponsor bank; retain KoreNet adapters, policy, ledger, evidence and reconciliation. Processor handles ISO 8583 authorisation, reversals, stand-in, clearing files and network certification. Every message is idempotent and mapped to a KoreNet immutable reference.

**Card management:** product/BIN range, cardholder, PAN-token reference, status, limits, replacement, renewal and closure. Never expose PAN outside the cardholder-data environment (CDE). Admin operations require PAM, two-person approval for bulk/high-risk actions and full case linkage.

**Tokenisation and virtual cards:** use network token service plus internal surrogate tokens. Virtual cards support single-use/merchant-locked/amount/time limits. Token provisioning requires device/customer risk, lifecycle synchronisation and cryptogram verification.

**Lifecycle:** application → KYC/sanctions → product eligibility → processor issuance → personalisation/token provisioning → activation → servicing → suspension/replacement → expiry/closure. Every transition is an explicit state machine with compensating action and evidence.

**Fraud and 3DS/SCA:** real-time velocity, device, merchant, location and behavioural rules; model outputs cannot override hard controls. 3DS server/ACS adapter records authentication value, ECI, exemption and challenge evidence. Declines are explainable and customer treatment monitored.

**Disputes:** intake, provisional credit policy, evidence collection, retrieval, chargeback, representment, pre-arbitration and arbitration, with scheme deadline clocks and independent financial posting.

**Hardware/key management:** PCI PTS HSM cluster in dual sites, tamper-evident key components, dual control/split knowledge, TR-31 key blocks and TR-34 remote distribution, separate keys by environment/BIN/purpose, witnessed ceremonies, crypto-periods and compromise drills. Cloud Key Vault does not replace a payment HSM for PIN/EMV operations.

**PCI segmentation:** internet → WAF → tokenised application zone → tightly filtered CDE → HSM/processor links. Deny-by-default east-west controls, PA-DSS/PCI SSF vendor evidence, quarterly ASV scans, annual penetration test, file-integrity monitoring, privileged session recording and PAN discovery scans.

**Clearing and settlement:** ingest signed scheme files, validate control totals, post exact-decimal double entries, reconcile processor/scheme/bank/ledger, manage fees/interchange/FX and block close on unexplained breaks.

**Interfaces:** customer controls for freeze, limits, channels, merchants and travel notice; admin case-based access with least privilege. Programmable spend rules compile to a signed policy version and are evaluated synchronously within authorisation latency.

### Strategic architecture and sourcing

| Component | Decision | Rationale |
|---|---|---|
| Scheme membership/BIN sponsorship | Partner first; direct only after scale/licensing case | Avoid premature regulatory and certification burden. |
| Issuer processor | Outsource first with dual-vendor exit design | Proven uptime/network certification; KoreNet retains control and data portability. |
| CMS, spend policy, ledger, evidence, reconciliation | Build/own | Differentiation and control accountability. |
| Payment HSM and ceremonies | Managed certified hardware with KoreNet-controlled keys | Mandatory trust boundary. |
| 3DS ACS, network token service, personalisation bureau | Certified vendors | Scheme certification and specialist operations. |
| Fraud platform | Hybrid: vendor signals plus KoreNet rules/models | Independent hard controls and model portability. |

**Non-negotiable gates:** legal issuer/sponsor agreement; PCI ROC; scheme/processor certification; HSM ceremony; tested fraud/3DS/dispute/settlement flows; daily reconciliation; independent penetration test; data residency review; operational RTO/RPO test; board risk acceptance. Until all pass, no live PAN issuance.

## 10. Trading Platform Governance and Compliance

```mermaid
flowchart LR
  FO[Front Office OMS/EMS] --> PTR[Pre-Trade Risk]
  PTR --> VEN[Approved Venues/Brokers]
  VEN --> DROP[Independent Drop Copy]
  DROP --> MO[Middle Office]
  MO --> BO[Back Office/Clearing]
  POS[Authoritative Positions] --> PTR
  REF[Reference and Market Data] --> PTR
  FO --> SURV[Surveillance]
  DROP --> SURV
  COMMS[Recorded Communications] --> SURV
  BO --> REG[Regulatory Reporting]
  EVID[WORM Evidence] --- FO
  EVID --- SURV
  EVID --- REG
```

**Front office:** approved instruments, clients, venues and algorithms only; OMS/EMS state machine; FIX session identity; best-execution capture; no direct venue credentials in user applications.

**Pre-trade controls:** hard notional, quantity, price collar, credit, concentration, restricted-list, short-sale, market-access and fat-finger checks. Stale positions, prices, limits, sanctions or reference data deny order release. Overrides are narrow, expiring and independently approved.

**Middle office:** independent trade capture/drop copy, allocation, confirmation, valuation, P&L, exposure, collateral, margin and exception management. Traders cannot amend authoritative positions.

**Back office:** affirmation, settlement instruction, custody/CCP interface, cash/securities reconciliation, fails, fees and accounting. SSI changes require out-of-band counterparty verification and four-eyes approval.

**Surveillance/compliance:** spoofing, layering, wash trades, insider dealing, marking, front-running and communications correlation; model governance; human disposition; suspicious activity escalation. AML, sanctions, KYC, client classification, suitability/appropriateness and product governance are enforced before access and continuously.

**Reconstruction/reporting:** nanosecond-capable ordered timestamps where required, synchronised clocks, immutable order/event/drop-copy/comms records, reference-data versions and policy decisions. Produce jurisdiction-specific MiFID II/MiFIR, EMIR/SFTR or local reports only after legal applicability mapping; corrections preserve prior submissions.

**Kill switch:** venue-, strategy-, user-, instrument- and enterprise-level; independent risk and security activation; cancels open orders where venue confirms; blocks new orders; preserves evidence; does not fabricate cancel success. Quarterly test required.

**Activation gates:** licence/legal opinion, venue agreements, independent risk engine, drop copy, surveillance, reporting UAT, capital/liquidity approval, BCP test and controlled certification exercises. Current state does not justify live institutional trading.

## 11. Digital Asset and Crypto Control Architecture

This design applies only where licensed and legally approved. It does not authorise an offering, mint or trade.

```mermaid
flowchart LR
  REQ[Client/Issuer Request] --> COMP[AML/Sanctions/Eligibility]
  COMP --> SUPPLY[Supply Controller]
  RES[Segregated Reserves] --> ATTEST[Independent Attestation]
  ATTEST --> SUPPLY
  SUPPLY --> QUORUM[3-of-5 Approval Quorum]
  QUORUM --> MPC[HSM/MPC Signing]
  MPC --> CHAINS[Allow-listed Chain Contracts]
  CHAINS --> INDEX[Canonical Indexer]
  INDEX --> LEDGER[Asset and Liability Ledgers]
  LEDGER --> RECON[Continuous Reconciliation]
  FREEZE[Legal Hold/Freeze] --> SUPPLY
  EVID[WORM Evidence] --- SUPPLY
  EVID --- MPC
  EVID --- RECON
```

**Mint/burn:** immutable supply journal; atomic serialised supply lock; issuer, CFO, risk, compliance and security quorum; reserve and liability checks immediately before signing; amount, recipient, chain, contract and expiry bound into the approval. Burn requires confirmed finality and liability extinguishment. Failed or ambiguous chain submission remains pending, never retried blindly.

**Custody:** legal-entity and client-level segregation; unique deposit addresses or provable attribution; hot/warm/cold tiers; minimum hot balance; MPC for operational keys, HSM roots for policy/backup; geographic and personnel separation; tested backup/recovery without reconstructing a full key at one location.

**Transaction controls:** allow-listed contracts/chains/addresses, travel-rule data, sanctions and chain-risk screening, velocity/value limits, cooling-off periods, destination verification, quorum based on tier, finality/reorg policy and exact fee accounting.

**Reserve attestation:** segregated eligible assets, independent custodian evidence, asset and liability snapshots at the same timestamp, encumbrance disclosure, signed auditor report, exception publication and privacy-preserving inclusion proofs. An asset-only wallet balance is not proof of reserves.

**AML/sanctions:** customer, beneficial owner, source of funds/wealth, address and transaction monitoring; authoritative list versions; chain analytics; mixer/ransomware/stolen-funds typologies; case management and SAR/STR controls. Unavailable screening blocks high-risk transfers.

**Freeze/incident:** policy freeze blocks internal movement; contract pause only where disclosed and legally permitted; key compromise triggers signer revocation, address migration, withdrawal halt, regulator/client notification and forensic preservation. No administrator may seize assets without valid legal authority and quorum.

**Trading:** segregated venue accounts, pre-funded limits, no rehypothecation without explicit lawful agreement, independent price sources, market-abuse surveillance and daily venue/custody/ledger reconciliation.

**Activation gates:** jurisdictional legal opinion, licences, audited contracts, HSM/MPC ceremony, reserve funding, independent code audit, sanctions/travel-rule certification, disaster recovery, proof-of-reserves, customer disclosures and board approval. Until then mint/burn and external withdrawals remain disabled.

## 12. 12-Layer + Ω Architecture

| Layer | Purpose and principal services | Control points | Audit behaviour |
|---|---|---|---|
| L1 Connectivity | API gateway, service mesh, EventBus, bank/scheme/venue/chain adapters. | mTLS, endpoint identity, rate limits, replay/idempotency, allow-lists. | Message hash, sender, route, retry and delivery outcome. |
| L2 Identity/accounts | CIAM, workforce IAM, KoreID, account/customer registry. | MFA, device binding, lifecycle, PAM, beneficial ownership. | Identity proof, consent, role/mandate changes. |
| L3 Liquidity/treasury | Positions, nostro, funding, collateral and reserve management. | Hard limits, stale-data denial, dual control, independent prices. | Position source, limit decision and funding proof. |
| L4 Ledger | Double-entry core, card/trade/asset subledgers and reconciliation. | Exact decimal, balanced posting, immutable refs, adjustment quorum. | Complete journal and reconciliation certificate. |
| L5 Risk/capital | Credit, market, liquidity, fraud and operational risk engines. | Independent limits, model validation, stress and override expiry. | Inputs, model/version, decision and exception. |
| L6 Regulatory reporting | AML/sanctions, prudential and transaction reporting. | Legal applicability, validation, maker-checker and correction lineage. | Submission, acknowledgement and immutable corrections. |
| L7 Disputes | Card chargebacks, payment investigations, trade breaks and complaints. | Case authority, deadlines, evidence custody and fair treatment. | Full case timeline and financial postings. |
| L8 Governance | Authority registry, PDP, approvals, runbooks and incident command. | Quorum, segregation, scope/expiry and kill switch. | Signed provenance graph and decision rationale. |
| L9 Cryptographic integrity | HSM/MPC, PKI, LICK, signing and trusted time. | Dual custody, key purpose, rotation, revocation and algorithm policy. | Ceremony, key use, verification and compromise evidence. |
| L10 Resilience | SRE, GitOps, backup, DR, capacity and chaos certification. | SLOs, error budgets, immutable releases, RTO/RPO and rollback. | Build/deploy/runtime proof and recovery results. |
| L11 Sovereign controls | Jurisdiction, data residency, legal holds, sanctions and reserved matters. | Policy precedence, geo-fencing, independent veto and lawful-order verification. | Legal source, decision authority and disclosure. |
| L12 Trust/transparency | Evidence broker, attestations, partner/regulator portals. | WORM retention, redaction, independent assurance and completeness checks. | Signed evidence packs and access logs. |
| Ω1 Formal verification | Critical state machines and invariants. | Model checking of ledger, supply and approval safety properties. | Proof artefact tied to source/digest. |
| Ω2 Adversarial testing | Threat, fraud and failure exercises. | Bounded scope, independent red team and abort authority. | Findings, exploit evidence, remediation/retest. |
| Ω3 Runtime validation | Continuous control-state checking. | Invariant monitors, measured state and auto-isolation. | Signed state snapshots and violation chain. |
| Ω4 Deployment proof gates | Prove authorised code/config reached runtime. | SBOM, provenance, signature, digest and config attestation. | End-to-end release evidence pack. |
| Ω5 Authority provenance | Prove every consequential decision. | Mandate, identity, nonce, quorum, policy and expiry. | Non-repudiable approval/execution graph. |

## 13. Domain Ownership Model

| Domain / accountable owner | Boundary and interfaces | Required evidence |
|---|---|---|
| Core / Core Platform Director | Shared runtime, event envelope, idempotency and SDKs; no business approval. | API/event contracts, SLO, SBOM, tests and release proof. |
| Vault / CISO Custody Director | HSM/MPC/PKI/key lifecycle; exposes sign/verify, never raw keys. | Ceremonies, inventory, access, attestation and recovery test. |
| Routing / Payments Routing Director | Rail selection and connector orchestration; consumes approved limits/policies. | Route decision, connector identity, idempotency and delivery receipt. |
| Treasury / Group Treasurer | Cash, liquidity, reserves and limits; no connector implementation ownership. | Bank evidence, positions, limit approvals and daily close. |
| Cards / Cards GM | Card product/lifecycle/processor/disputes; ledger posts through contracts. | Scheme/PCI certification, authorisation and settlement evidence. |
| Trading / Trading GM | OMS/EMS and venue lifecycle; independent risk/compliance veto. | Order/drop-copy/reconstruction/surveillance evidence. |
| Digital assets / Digital Assets GM | Supply/custody/chain interfaces; legal and reserve gates external. | Supply journal, reserve attestation, signer and chain proofs. |
| Governance / Corporate Secretary | Mandates, reserved matters, quorum and policy approvals. | Signed authority registry and board decisions. |
| Compliance / CCO | AML/sanctions/reporting policy and cases; independent stop authority. | Rule lineage, screening result, case and submission proof. |
| Identity / Chief Identity Officer | Customer/workforce/service identity and access lifecycle. | Proofing, authentication, role and revocation evidence. |
| Observability / Audit Platform Director | Telemetry/evidence collection; cannot alter source transactions. | Completeness, integrity, retention and access proofs. |
| Orchestration / Chief Architect | Workflow state machines and compensation; invokes domains through contracts. | State transition, policy, approval and outcome traces. |

Every interface is versioned, authenticated, idempotent where consequential, schema-validated and emits correlation/causation IDs. Domain databases are not shared; cross-domain changes use contracts/events, not direct writes.

## 14. Implementation Roadmap

| Phase / timing | Objectives and deliverables | Dependencies and risks | Success criteria |
|---|---|---|---|
| Containment / 0–72h | Freeze, authority reset, Pandora isolation, secret rotation, evidence baseline, reconciliation start. | Executive mandate; risk of hidden dependencies. | No unverified authority or uncontrolled critical change; baseline sealed. |
| Stabilisation / day 3–30 | PNR discovery, digest pinning, durable provenance verification, SLOs, daily close, DR tests. | Maintenance windows/vendors; change collision. | No repeated Sev-1; zero unexplained material balances; RTO/RPO proven. |
| Control consolidation / month 2–3 | PDP/PEPs, evidence broker, schema registry, admission/deployment gates. | Policy mapping and data ownership. | 100% critical actions policy-gated and evidence-complete. |
| Architecture hardening / month 3–6 | Domain boundaries, ledger/reconciliation core, connector framework, HSM lifecycle, runtime validator. | Legacy migration and partner certification. | Direct cross-domain writes eliminated; certified critical paths. |
| Feature activation / month 6–12 | Card MVP certification; trading venue certification; custody sandbox; reserve attestations. | Licences, PCI/scheme/venue/vendor audits. | Each capability passes independent go-live gate; no shared launch date assumption. |
| Expansion / month 12–18 | Additional rails, card products, venues/chains and partner portal. | Capacity, capital and jurisdiction approvals. | Expansion stays inside risk appetite and positive unit economics. |
| Maturity / month 18–24 | Formal verification, continuous control monitoring, advanced resilience and assurance. | Specialist skills and stable baselines. | Continuous assurance; material control failures trend to zero. |

Stage gates are cumulative. Failure of legal, security, reconciliation, resilience or evidence criteria returns the capability to the previous stage.

## 15. Team Structure

| Squad | Mission and ownership | Outputs | Success metrics |
|---|---|---|---|
| Core Platform | Reliable shared runtime, contracts, idempotency and policy SDK. | Golden paths, event/API standards, service runtime. | Availability, adoption, change failure rate. |
| Identity & Authority | Trusted identities, mandates, approvals and PAM. | Registry, provenance ledger, nonce service. | Unknown authority=0; replay=0; revocation latency. |
| Ledger & Treasury | Authoritative books, positions, limits and reconciliation. | Core/subledgers, limit engine, close certificates. | Unexplained breaks/value; close time; limit breaches. |
| Cards | Certified issuing lifecycle and operations. | Processor/CMS adapters, controls, disputes, settlement. | Auth availability, fraud loss, dispute SLA, recon breaks. |
| Trading | Certification then governed institutional trading. | OMS, pre-trade, middle/back office, reconstruction. | Block efficacy, drop-copy completeness, reporting accuracy. |
| Digital Assets | Licensed supply, custody and chain control. | Supply controller, custody, attestation, freeze/indexing. | Supply/reserve variance=0; withdrawal policy breaches=0. |
| Governance & Audit | Policies, evidence and independent assurance. | PDP, evidence broker, control tests, board packs. | Evidence completeness; overdue controls; audit findings. |
| SRE/Resilience | Availability, deployment proof, capacity and DR. | GitOps gates, SLOs, recovery automation, exercises. | SLO, MTTR, repeat incidents, RTO/RPO pass rate. |
| Data & Schemas | Authoritative data contracts, quality and lineage. | Registry, lineage, quality rules, ownership catalogue. | Contract violations; quality SLA; owner coverage. |
| PMO | Integrated plan, finance, dependencies and decisions. | RAID log, benefits, stage gates, board decisions. | Milestone predictability, decision latency, benefits realised. |

Squads include product, engineering, security, risk/compliance and test capability. Control owners remain independent of delivery acceptance.

## 16. KPI Dashboard

| Dimension | KPI / board threshold |
|---|---|
| Stability | Tier-1 availability ≥99.95%; Sev-1 repeat within 90d = 0; change failure <5%; MTTR <30m; tested RTO/RPO pass =100%. |
| Trust | Unknown enabled authorities=0; shared credentials=0; critical key rotation on time=100%; contested commands executed=0. |
| Approvals | Consequential actions with valid provenance=100%; SoD conflicts=0; nonce replay=0; emergency overrides reported in 24h=100%. |
| Audit readiness | Evidence completeness ≥99.99%; critical controls tested on schedule=100%; overdue high findings=0; release attestations=100%. |
| Reconciliation | Material unexplained difference=0; daily close on time ≥99.5%; breaks older than SLA=0; adjustment dual approval=100%. |
| Liquidity | Hard-limit breaches=0; unforecast shortfalls=0; bank data freshness within policy=100%; reserve coverage ≥legal/product requirement at all times. |
| Compliance | Sanctions screening coverage=100%; critical feed outage bypass=0; SAR/STR/reporting deadlines met=100%; unresolved high-risk cases within SLA=100%. |
| Trading readiness | Pre-trade test coverage=100%; independent drop-copy completeness=100%; reconstruction success=100%; unresolved surveillance critical defects=0. |
| Card readiness | PCI/scheme gates complete=100%; scheme settlement variance=0; fraud basis points within board appetite; dispute deadlines ≥99.5%. |
| Digital asset readiness | Mint/reserve/liability variance=0; unauthorised mint/burn=0; custody withdrawal control breaches=0; reserve attestations on time=100%. |

Metrics must identify source, owner, frequency, threshold and evidence link. A metric without an authoritative source is reported as unavailable, never estimated.

## 17. Final Board Decisions

### Ten decisions to approve now

1. Declare a 30-day controlled stabilisation and non-remediation change freeze.
2. Approve the target operating model and independent CRO/CCO/CISO stop authorities.
3. Declare Pandora untrusted and prohibit it from any authority or execution role.
4. Fund P0 capabilities 1–10, 15, 17–19, 21–24, 26 and 27 before expansion.
5. Require immutable signed deployment evidence for every production release.
6. Require daily three-way reconciliation and signed controller close.
7. Prohibit live trading until all §10 activation gates pass independently.
8. Prohibit new live card issuance until all §9 gates pass and PCI/scheme evidence is accepted.
9. Keep mint/burn and external custody withdrawals disabled until all §11 gates pass.
10. Commission independent assurance at day 30 and before each feature activation.

### Ten things to stop

1. Stop calling interfaces, flags, scripts or manifests “implemented”.
2. Stop direct production change outside signed runbooks and GitOps.
3. Stop mutable tags and runtime package installation.
4. Stop shared credentials and plaintext key metadata.
5. Stop selector-less critical service routing.
6. Stop OTP/chat/voice from acting as execution authority.
7. Stop new duplicate services without domain approval.
8. Stop financial close with unexplained material breaks.
9. Stop automatic intervention based on stale/unverified data.
10. Stop external readiness claims without signed independent evidence.

### Ten things to accelerate

1. Durable authority provenance and nonce controls.
2. Unified policy enforcement.
3. Evidence broker and regulator evidence room.
4. Ledger, reconciliation and schema ownership.
5. Deployment provenance and runtime validation.
6. Secrets/key rotation and HSM ceremonies.
7. Certified bank/processor/venue connectors.
8. Sanctions/AML transaction enforcement.
9. Card processor, dispute and settlement certification.
10. Trading certification and digital-asset reserve/custody controls.

### Final sequencing

Contain authority and operational risk first. Restore financial truth second. Consolidate policy, evidence, schema and deployment controls third. Harden domain architecture fourth. Activate cards, trading or digital assets separately only after legal, security, financial, operational and independent assurance gates pass. Expand only after stable operation and positive controlled economics.

### Plain-English conclusion

**What is broken:** KoreNet’s declarations and its proven operating reality are not consistently aligned. Authority, deployment, reconciliation and specialised financial-platform controls contain material gaps.

**What is fixed:** The repository already contains useful fail-closed primitives. The first 30 days convert those primitives into enforced, durable controls and restore a trustworthy financial and operational baseline.

**What is next:** Build the P0 control plane, then certify cards, trading and digital assets as separate regulated programmes. No programme inherits readiness from another.

**Why this works:** every consequential action becomes attributable, authorised, policy-valid, technically constrained, financially reconciled and independently provable. That is the minimum defensible basis for stability, partner trust and regulated growth.

## Evidence Basis and Limitations

Primary repository evidence includes the runbook approval envelope/nonce/preflight implementation, repo-wide doctrine and agent operating orders, fleet inventory/topology contracts, KoreCard and ALIE service surfaces, deployment manifests, digital-asset interfaces and operational remediation records. Evidence of a source file or deployment declaration was not treated as proof of production effectiveness. Live cluster, bank, scheme, venue, custodian, regulator and independent audit evidence was not supplied as a complete controlled evidence set; all corresponding readiness claims remain `PARTIAL`, `CATALOGUE` or `MISSING` until certified.

The canonical `KoreID` terminology decision and retroactive migration are lodged with Quantum Law under reference `LEGAL-KOREID-CANONICAL-20260711` in `docs/legal/quantum-law/2026-07-11-koreid-canonical-terminology-migration.md`. Its status remains `PENDING_QUANTUM_LAW_ACKNOWLEDGEMENT` until countersigned by an authorised legal reviewer.

Production deployment admission is now partially implemented in `deploy/korenet-prod/scripts/policy_preflight.py`, `deploy/korenet-prod/policy/gatekeeper/no-privileged-workloads.yaml`, and `.github/workflows/deploy-production-concurrent.yml`, with focused tests in `tests/test_policy_preflight.py`. This evidence proves source-level policy and CI wiring only; it does not prove that the Gatekeeper constraint is installed or enforcing in the live cluster.

Deployment proofing is now partially implemented in `deploy/korenet-prod/scripts/pin_image_digest.py` and `deployment_proof.py`, integrated into `.github/workflows/deploy-production-concurrent.yml`. Thirteen combined policy/proof tests pass. The workflow resolves the ACR digest, post-renders Helm workloads to that digest, generates SPDX JSON, binds manifest/SBOM/policy/commit/correlation hashes into an uploaded proof and uses the same post-renderer during atomic deployment. This does not prove Cosign signature verification, SLSA-signed provenance, artifact-attestation trust or live pod digest equivalence.

Pre-trade risk evaluation is now partially implemented in `KoreTradeX.Module/Services/PreTradeRiskEvaluator.cs` and exposed only as shadow evaluation by `Controllers/PreTradeRiskController.cs`. The evaluator binds `SubjectKoreId` and exact order economics into its proof, retains bounded in-process issued-verdict provenance, accepts exact JSON round trips and rejects fabricated, mutated or wrong-maker verdicts at OMS approval. The component performs no routing or execution and does not prove authoritative live positions, market/reference data, sanctions feeds, durable signed decision provenance, margin or venue integration.

Trading-specific surveillance is now partially implemented in `KoreTradeX.Module/Services/MarketSurveillanceEvaluator.cs` and exposed only as shadow evaluation by `Controllers/MarketSurveillanceController.cs`. The combined KoreTradeX suite passes nine tests, including wash trade, marking-close, spoofing, layering, front-running indicator and deterministic-order scenarios. The component emits evidence-linked alerts only; it has no live order/drop-copy/communications integration, legal-retention store, case workflow, regulatory filing or enforcement capability.

Trade lifecycle reconstruction is now partially implemented in `KoreTradeX.Module/Services/TradeReconstructionService.cs` and exposed read-only by `Controllers/TradeReconstructionController.cs`. Reconstruction detects duplicate IDs/sequences, invalid sequence origin, gaps, clock regression, missing lifecycle predecessors, missing terminal events, events after termination and multiple terminal states, and produces a deterministic SHA-256 event chain. It does not prove WORM source ingestion, trusted-clock synchronization, reference-data version capture, regulator-specific rendering, submission acknowledgements or correction lineage.

Proof-of-reserves evaluation is now partially implemented in `KoreNet.Sovereign.Core/Services/ProofOfReservesEvaluator.cs`. Six focused tests pass for eligible/unencumbered reserve treatment, stale-evidence denial with stale liabilities retained in the conservative denominator, deterministic Merkle/evaluation hashes, policy-sensitive proof binding and duplicate/currency rejection. Output remains `UNSIGNED_SHADOW_EVALUATION`; it does not prove independent custodian data, complete liabilities, auditor signature, legal publication or continuous reserve coverage.

Customer asset segregation verification is now partially implemented in `KoreNet.Ledger.Core/Services/CustomerAssetSegregationVerifier.cs`. Six focused tests include covered insolvency-remote snapshots, aggregate and owner-isolated shortfalls, non-remote findings, unbalanced/unknown journal lines, deterministic reporting and rejection of duplicate account snapshots as a source of inflated coverage. The verifier posts nothing and cannot establish legal trust status; durable customer subledgers, legal-entity/custodian mappings, continuous reconciliation and independent attestation remain unproven.

Digital-asset freeze/release governance is now partially implemented in `KoreNet.Sovereign.Core/Services/DigitalAssetFreezePolicyEngine.cs`. Seven focused tests pass for valid freeze, untrusted authority/quorum failure, release linkage, deterministic approval ordering, forged-signature rejection, self-asserted-role rejection and undefined-action rejection. Approvals are verified with trusted RS256 public keys over order digest, approver KoreID and authoritative role, and raw signatures are excluded from decision evidence. The engine performs policy evaluation only and has no wallet, custody, smart-contract, chain, seizure or recovery execution capability; durable key/role history and revocation, legal-case state and enforcement adapters remain unproven.

KoreTradeX now exposes only authenticated production read-only controls: exact-decimal pre-trade risk evaluation, market surveillance, exposure analysis, trade reconstruction and UETR search. Simulation controllers, services, approval preparation commands, tests, packages, Helm settings, Azure Table/Key Vault resources and signer/verifier identities have been removed from the normal solution. The production middleware rejects simulation/mock/dry-run headers, query parameters and JSON body flags with HTTP 403 and a structured audit entry; every rejection is also published fail-closed to `korenet-infrastructure-errors` with UUID correlation/causation identifiers, severity, component and error code. EventBus payload context is allowlisted and excludes raw bodies, arbitrary headers and user-agent content. Production startup rejects blocked configuration/environment settings and missing Service Bus configuration. The simulation-free trading suite passes 29 tests, including eight exclusion, audit-routing, sanitization and publisher-failure tests. No endpoint creates orders, fills, venue acknowledgements, payment instructions or settlement state. A full production OMS, authoritative market/sanctions/position adapters, venue/FIX credentials, independent drop copy and live execution remain unimplemented and are not claimed.

Market and credit exposure evaluation is now partially implemented in `KoreTradeX.Module/Services/MarketCreditExposureEvaluator.cs` with a shadow API endpoint. The expanded trading suite passes 20 tests. It calculates exact gross/net exposure, unrealized P&L, counterparty/instrument limits and deterministic stress shocks, and rejects stale/future marks. It does not prove authoritative position/price ingestion, independent model validation, collateral/margin, XVA/capital or live risk enforcement.

Chain indexing is now partially implemented in `KoreNet.Sovereign.Core/Services/ChainAnalyticsIndex.cs`; two focused tests pass for finality/proof and parent/duplicate detection. Runtime controls are partially implemented in `deploy/korenet-prod/scripts/runtime_control_validator.py`; two tests pass for deterministic clean snapshots and complete violation reporting. Trust transparency is partially implemented in `Common.Fabric/Services/TrustTransparencyService.cs`; three tests pass for role scoping, redaction, determinism and invalid-hash rejection. None of these cores proves live node ingestion, continuous runtime collection/enforcement, or an externally authenticated evidence portal.

Read-only integration surfaces are now wired: Sovereign Core exposes chain analytics, proof-of-reserves and digital-asset freeze-policy validation routes; Ledger Core exposes customer segregation verification; the runtime validator accepts JSON file/stdin input with exit codes `0` (pass), `2` (control fail) and `1` (invalid input); and KoreNet.API exposes an authenticated role-scoped transparency catalogue controller. The duplicate `WaitForReceiptAsync` compile blocker was removed without behavior change; Sovereign Core, Ledger Core and KoreNet.API builds pass. Six focused transparency-controller tests prove server-derived least-privilege roles (`public`, `partner`, `regulator`, `internal-audit`) and prevent caller-selected disclosure elevation. Live deployment and external portal access remain unverified.

Evidence completeness evaluation is now partially implemented in `KoreNet.Ledger.Core/Services/EvidenceCompletenessEvaluator.cs`, with focused tests in `KoreNet.Ledger.Core.Tests/EvidenceCompletenessEvaluatorTests.cs`. The evaluator requires an authoritative transaction population, includes zero-observation transactions in the denominator, rejects observations outside that population or correlation/causation context, and binds evidence type/hash/timestamp/context into the deterministic bundle hash. It remains shadow-mode only; it does not persist, sign, publish or externally attest the proof, and it performs no financial action.

Unified policy decisioning is now partially implemented in `Common.Fabric/Services/IPolicyDecisionService.cs`, `PolicyDecisionService.cs` and `InMemoryPolicyRuleSource.cs`, with focused tests in `Common.Fabric.Tests/Services/PolicyDecisionServiceTests.cs`. Nine focused policy tests cover deny-overrides, obligations, unknown policy, source outage, offline-evaluation audit, audit failure, version isolation, duplicate rejection and recursively canonical lineage. The resilience suite verifies zero-retry behavior and manual breaker reset now atomically swaps the Polly pipeline with its matching state projection. No durable signed policy registry, network endpoint, fleet PEP adoption or legal-rule catalogue has yet been proven.

Canonical financial-message schema governance is now partially implemented in `KoreEcoSystem/repos/KoreMessages/src/KoreMessages.Core/SchemaRegistry/SchemaDefinition.cs` and enforced by `Pipeline/IngestPipeline.cs`. Seventeen KoreMessages tests cover fail-closed unknown schemas, nested/type validation, deterministic hashes, exact linked versioning, optional evolution, rejection of unlinked/removed/changed/newly mandatory constraints, first replay acceptance, exact replay and conflicting replay. The API requires JWT authentication and an RSA-signed canonical envelope with correlation, causation and idempotency metadata. `KoreMessages.Api/Services/MessageReplayStore.cs` adds a production Azure Table adapter using `DefaultAzureCredential`, atomic entity creation and hashed idempotency row keys; a create conflict retrieves the retained canonical hash and envelope ID to distinguish exact replay from conflicting reuse. In-memory storage is limited to Development/Test, while other environments require a valid Azure Table HTTPS endpoint and table name and assert data-plane access at startup. The shared Bicep module and KoreMessages chart define its dedicated table, table-scoped identity, exact OIDC subject and required endpoint/client-ID wiring. Bicep requires an explicit namespace and compiles; the non-secret ARM-output adapter supports KoreMessages mapping and rejects namespace/output mismatches. KoreMessages now has canonical `modules.json` and Option 3 fleet entries, a production chart-path resolver, a clean root-context .NET 10 chiseled image build, UID 1654/no-shell runtime, read-only root filesystem, RuntimeDefault seccomp, dropped capabilities and writable `/tmp`; image mapping/build failures are blocking for KoreMessages and KoreTradeX. The 26-test GitOps/release gate covers Helm rendering, identity handoff, signer/verifier RBAC separation, versioned-key registry validation, inventory uniqueness and required matrix inclusion. Live ACR publication/digest, Azure deployment, multi-instance runtime evidence, complete standards adapters and PII classification remain open.

Accepted runbook approval provenance is now atomically persisted with nonce consumption in `Tools/runbook-executor/src/approvalNonceStore.ts`, using the canonical record model and integrity functions in `Tools/runbook-executor/src/approvalProvenance.ts`. The record retains authority, role, source channel, runbook, correlation ID, parameter/envelope/nonce hashes, RS256 signature, timestamps and a deterministic record digest. `runbooks_getAuthorityProvenance` provides bounded, filtered, read-only access with per-record integrity status and audited success/failure; accepted-approval logs expose only `nonceSha256`, never the raw nonce. `Tools/runbook-executor/src/approvalAcceptanceReceipt.ts` adds a Key Vault RS256-signed `APPROVAL_ACCEPTANCE_RECEIPT`; receipt signing failure rejects approval before nonce consumption, and the receipt is embedded in the atomic provenance record. `infra/phase0-runbook-executor.bicep` provisions a dedicated non-exportable RSA key and key-scoped Workload Identity access, while the Kubernetes deployment requires its versioned URI. This proves application-level append-only create semantics, bounded reconstruction, signed acceptance and mutation/binding detection; it does not prove storage-level WORM protection, long-term historical public-key retention, or live Azure Table/Key Vault operation.

Current KoreTradeX EventBus evidence supersedes the earlier release-gate count above: the 29-test GitOps/release gate now validates a dedicated `korenet-koretradex-mi` Workload Identity, exact AKS service-account federation, publish-only Azure Service Bus Data Sender scope on `korenet-infrastructure-errors`, validated non-secret ARM-output handoff, required Helm client-ID/FQDN inputs and absence of Service Bus connection-string injection. Canonical artifacts are `infra/bicep/message-trading-workload-identities.bicep` and `deploy/korenet-prod/scripts/workload_identity_helm_values.py`; deployment and bump workflows derive inventory from tracked `modules.json`, validate its object schema and shell-safe module names, fail closed on malformed input and never persist or log a secret-sourced seed. The Bicep module compiles without diagnostics; no live Azure deployment is claimed.

This dossier is an implementation and governance mandate, not legal advice, a licence, a payment instruction, a trading instruction, a mint instruction or authority to change production state.