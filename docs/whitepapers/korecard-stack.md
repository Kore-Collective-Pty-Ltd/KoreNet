# KoreCard Stack — Sovereign card stack — orchestration, network gateway, PCI-compliant token vault and transaction processor operating as a single constitutional surface

**Publication.** KN-WP-056 · Core Platform · Card Issuance & Acquiring
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreCard Stack is the sovereign card surface of the Kore
Nation. It is the constitutional composition of four production
modules — KoreCardOrchestrator, KoreCardGateway, CardTokenVault
and CardProcessor — operated together as a single sovereign
stack. The Orchestrator issues, activates, limits, replaces and
tops-up cards. The Gateway coordinates traffic to Visa,
MasterCard, Amex, Discover and UnionPay under a single
CardGatewayCoordinator. The TokenVault tokenises primary
account numbers (PAN), provisions network tokens, generates EMV
cryptograms and retains access logs. The Processor authorises
transactions, captures and settles them, performs refunds and
reversals, validates CVV and AVS, executes 3-D Secure
authentication and runs the fraud-check surface.

PCI-scope discipline is the stack's most strictly-held
commitment. No raw PAN ever leaves CardTokenVault. Every
downstream consumer — Orchestrator, Gateway, Processor, any
portal — reads only tokens and receives unmasked PAN only under
an access-key-bound, purpose-bound retrieval call that is
logged through LogTokenAccessAsync and retained in the
TokenAccessLog. Network-token provisioning goes to Visa's and
MasterCard's network-token services through
ProvisionNetworkTokenAsync; cryptograms go through
GenerateCryptogramAsync. Encryption-key rotation is a standing
operation driven by RotateEncryptionKeyAsync, not a remediation
event.

The authorisation path is evidenced end-to-end. The
CardProcessor admits a transaction, validates the card token
with the vault, performs a fraud-check and a risk-score lookup,
applies 3-D Secure where the scheme requires it, and — on
approval — returns an authorisation receipt. The Gateway then
hands the outbound authorisation to the network through
CardNetworkLickAuthenticationService, which attaches a LICK
envelope to every network-bound call so the scheme can verify
that the request originated from a sovereign counterparty.
Capture, partial capture, settlement, refund, partial refund,
reversal and 3-D Secure flows each produce their own evidence
artefact, retained by KoreAudit and anchored on KoreChain.

KoreCard Stack is paired with KoreID (cardholder persona),
KoreVault (HSM-backed key custody), Sentinel (fraud and chargeback
escalation), KoreOracle (scheme-side configuration feeds),
KoreLedger (posting of authorisation, capture and settlement),
PaymentFinality (crystallisation of card-settlement obligations),
KorePulse (transaction-grain observability) and
RegulatoryGateway (PCI and scheme disclosure). It operates under
the Kore Society Sovereign DAO Cooperative's card mandate, with
the Sovereign Operator accountable for PCI-scope integrity,
authorisation evidence, fraud-check coverage and settlement
completeness. The stack's constitutional commitment is simple:
every card in the Kore Nation is a signed persona extension,
and every transaction on it is a sovereign act.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreCard Stack inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreCard Stack operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreCard Stack carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Single Sovereign Surface | Orchestrator, Gateway, TokenVault and Processor operated as one constitutional stack |
| PCI-Scope Isolation | Raw PAN never leaves CardTokenVault; every downstream consumer uses tokens only |
| Network-Agnostic Gateway | Visa, MasterCard, Amex, Discover and UnionPay operated under one CardGatewayCoordinator |
| LICK-Bound Authorisation | Every network call carries a CardNetworkLickAuthentication envelope |
| Deterministic Settlement | Capture, settle, refund and reversal discipline published and enforced |
| Fraud-Integrated | Per-authorisation fraud check, risk scoring and 3-D Secure enforcement |
| Cryptogram + Network Token | EMV cryptograms and network tokens provisioned at the vault |

## 3. Scope & Positioning

**KoreCard Stack is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Single Sovereign Surface, PCI-Scope Isolation, Network-Agnostic Gateway, LICK-Bound Authorisation, Deterministic Settlement, Fraud-Integrated, Cryptogram + Network Token |
| Primary flow | Issue → Activate → Tokenise → Authorise → Capture → Settle → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, KoreOracle, LICK, RegulatoryGateway |
| Downstream consumers (authoritative sinks) | KoreLedger, PaymentFinality, Sentinel, KoreAudit, KoreChain, KorePulse |
| Regulatory classification | PCI DSS v4.0 Requirements 3 + 4, PCI 3DS (3-D Secure), EMV 4.x + EMVCo Payment Tokenisation Framework |

**KoreCard Stack is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreCard Stack is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 CardOrchestrationService

**Role.** Lifecycle orchestrator for issuance, activation and limits.

Lives in `KoreCardOrchestrator.Module/Services/CardOrchestrationService.cs` and owns IssueCardAsync, ActivateCardAsync, DeactivateCardAsync, GetCardDetailsAsync, GetUserCardsAsync, SetCardLimitsAsync, GetCardLimitsAsync, BlockCardAsync, UnblockCardAsync, RequestReplacementAsync, ChangePinAsync, GetTransactionHistoryAsync, GetCardBalanceAsync and TopUpCardAsync.

### 4.2 UniversalCardOrchestrator

**Role.** Multi-scheme universal orchestration surface.

Lives in `KoreCardOrchestrator.Module/Services/UniversalCardOrchestrator.cs` and fans out a single issuance request across Visa, MasterCard, Amex, Discover and UnionPay with per-scheme credential provisioning and PairedCardProductionOrchestrator for dual-network debit-credit pairs.

### 4.3 CardGatewayCoordinator

**Role.** Scheme-neutral network gateway.

Lives in `KoreCardGateway.Module/Services/CardGatewayCoordinator.cs` and unifies VisaNetworkService, MasterCardNetworkService, AmexNetworkService, DiscoverNetworkService and UnionPayNetworkService behind a single ICardNetworkService contract. Dispatches authorisation, capture, refund and reversal calls to the correct scheme adapter.

### 4.4 CardNetworkLickAuthenticationService

**Role.** LICK envelope for scheme-bound calls.

Lives in `KoreCardGateway.Module/Services/CardNetworkLickAuthenticationService.cs`. Attaches an HMAC-SHA256 LICK envelope to every outbound scheme call so the network can verify that the request originated from a sovereign counterparty before processing.

### 4.5 AiEnhancedCardGateway

**Role.** AI-assisted routing and scheme selection.

Lives in `KoreCardGateway.Module/Services/AiEnhancedCardGateway.cs` and evaluates per-scheme success-rate, latency and interchange cost to route each transaction to the optimal ICardNetworkService adapter under sovereign policy constraints.

### 4.6 CardTokenVaultService

**Role.** PCI-scope isolated PAN vault.

Lives in `CardTokenVault.Module/Services/CardTokenVaultService.cs` and owns TokenizeCardAsync, GetTokenInfoAsync, DeleteTokenAsync, GetTokensForCustomerAsync, ValidateTokenAsync, GetCardDetailsAsync, GetCardPANAsync (access-key + purpose gated), GetCardMetadataAsync, and the token lifecycle (Activate / Suspend / Reactivate / Expire).

### 4.7 NetworkTokenProvisioner

**Role.** Scheme-native network-token surface.

Implements ProvisionNetworkTokenAsync, GetNetworkTokenAsync, UpdateNetworkTokenAsync and DeleteNetworkTokenAsync inside CardTokenVaultService. Provisions scheme-native network tokens against Visa Token Service and MasterCard MDES, retaining the network-token record alongside the vault token.

### 4.8 CryptogramEngine

**Role.** EMV cryptogram generation + validation.

Implements GenerateCryptogramAsync and ValidateCryptogramAsync inside CardTokenVaultService. Computes per-transaction ARQC / ARPC cryptograms under HSM-backed issuer keys and validates inbound cryptograms from the scheme adapters.

### 4.9 CardProcessorService

**Role.** Authorisation + capture + settlement engine.

Lives in `CardProcessor.Module/Services/CardProcessorService.cs` and owns AuthorizeTransactionAsync, PreAuthorizeAsync, IncrementalAuthAsync, ReverseAuthorizationAsync, CaptureTransactionAsync, PartialCaptureAsync, SettleTransactionAsync, SettleBatchAsync, RefundTransactionAsync, PartialRefundAsync, ReverseTransactionAsync plus CVV / AVS / 3-D Secure / fraud-check surfaces.

### 4.10 RecurringPaymentScheduler

**Role.** Sovereign recurring-payment discipline.

Implements SetupRecurringPaymentAsync, GetRecurringPaymentAsync, CancelRecurringPaymentAsync and ProcessRecurringPaymentAsync inside CardProcessorService. Every recurring run is evidenced, LICK-signed and reconciled against the cardholder's top-up ledger before capture.

### 4.99 Operational Flow

The canonical operational flow of KoreCard Stack is:

**Issue → Activate → Tokenise → Authorise → Capture → Settle → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreCard Stack exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 5.1 gRPC — Authorise a card transaction

```proto
// CardProcessor.Module/Protos/cardprocessor.proto
service CardProcessor {
  rpc AuthorizeTransaction (AuthorizationRequest) returns (AuthorizationResult);
  rpc CaptureTransaction   (CaptureRequest)       returns (CaptureResult);
  rpc RefundTransaction    (RefundRequest)        returns (RefundResult);
  rpc ReverseTransaction   (ReversalRequest)      returns (ReversalResult);
  rpc Perform3DSAuthentication (ThreeDSRequest)   returns (ThreeDSResult);
}

message AuthorizationRequest {
  string card_token    = 1;   // CardTokenVault reference, never the raw PAN
  string amount        = 2;   // decimal as string
  string currency      = 3;
  string merchant_id   = 4;
  string order_id      = 5;
  map<string, string> metadata = 6;
  string lick_signature = 7;  // HMAC-SHA256 LICK envelope from the calling PSP
}
```

### 5.2 5.2 REST — Tokenise a PAN into the CardTokenVault

```bash
curl -sS -X POST "https://korenet.api/cardtokenvault/tokens" \
  -H "Authorization: Bearer $KOREID_TOKEN" \
  -H "X-LICK-Signature: $(kore-lick sign --key prod/cardtokenvault/2026 --body @enrol.json)" \
  -H "Content-Type: application/json" \
  -d @- << 'JSONEOF'
{
  "card_number":    "4111111111111111",
  "expiry_month":   "12",
  "expiry_year":    "2029",
  "cvv":            "123",
  "cardholder_name":"A Sovereign Cardholder",
  "customer_id":    "cus_KORE_7b3c2a1d4e5f6071",
  "metadata": {
    "issuance_corridor": "ZA",
    "sovereign_class":   "sovereign-operator"
  }
}
JSONEOF
```

### 5.3 5.3 Authorisation + network token response

```json
{
  "authorization_id": "auth_KORE_4e7a1c2b3d4e5f6a",
  "authorization_code": "APR7D2",
  "status": "APPROVED",
  "authorized_amount": "149.75",
  "currency": "USD",
  "expires_at": "2026-04-28T20:19:04Z",
  "scheme": "visa",
  "network_token_id": "ntok_visa_8F2A3B4C5D6E7F8091A2B3C4D5E6F708",
  "cryptogram": {
    "algorithm": "EMV-ARQC",
    "value_hex": "9F26080A1B2C3D4E5F607182",
    "sequence_counter": 17
  },
  "fraud_check": {
    "risk_score": 14,
    "decision": "ALLOW",
    "policy_ref": "koreorchestrator://card/risk/v7"
  },
  "kore_chain_anchor": {
    "generated_id": "KORE-20260421-AUTH4E7A1C2B",
    "tx_id": "kore-chain://anchor/0xb4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3"
  },
  "uetr": "2d3e4f506172a3b4c5d6e7f8091a2b3c4d5e"
}
```

## 6. Security & Compliance

Security in KoreCard Stack is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Information Disclosure | Raw PAN egress from CardTokenVault into a downstream consumer. | GetCardPANAsync is access-key + purpose gated and logged to TokenAccessLog; other consumers read tokens only. PCI-scope boundary is enforced at the vault. |
| Spoofing | Caller forges a LICK envelope on a scheme-bound authorisation call. | CardNetworkLickAuthenticationService validates every LICK envelope against KoreVault-held issuer keys before the call is egressed to the scheme adapter. |
| Tampering | Adversary modifies a cryptogram between the vault and the network. | ARQC / ARPC cryptograms are HSM-generated, carry a sequence counter and are validated by ValidateCryptogramAsync at the vault boundary before network submission. |
| Denial of Service | Adversary floods the authorisation surface to exhaust network-adapter bandwidth. | Per-merchant and per-scheme admission quotas at the CardGatewayCoordinator; AiEnhancedCardGateway routes to the optimal adapter under load. |
| Repudiation | Merchant denies a capture after the fact. | CaptureTransactionAsync produces a CaptureResult retained in KoreAudit and anchored on KoreChain; PartialCaptureAsync is similarly evidenced. |
| Elevation of Privilege | Cardholder attempts to escalate card limits. | SetCardLimitsAsync is LICK-gated against the sovereign operator persona; limit changes produce a KoreAudit event. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every scheme-bound call.
- HSM-backed ARQC / ARPC cryptograms (EMV 4.x, ISO/IEC 9564).
- 3-D Secure 2.x authentication on cardholder flows that require it.
- TLS 1.3 with mutual authentication on every scheme-adapter hop.
- AES-256-GCM on vaulted PAN and cryptogram material at rest.
- Key rotation through RotateEncryptionKeyAsync under the sovereign key custodian's schedule.

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| PCI DSS v4.0 Requirements 3 + 4 | Cardholder data at rest and in transit. |
| PCI 3DS (3-D Secure) | Cardholder authentication on liability-shifted flows. |
| EMV 4.x + EMVCo Payment Tokenisation Framework | Cryptogram and network-token discipline. |
| Visa Core Rules + MasterCard Rules + Amex OperRegs | Scheme-specific operational discipline on the Gateway. |
| FATF Recommendation 16 (Travel Rule) | Applicability to card-linked cross-border transfers. |

### 6.4 Fail-Closed Posture

KoreCard Stack is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreCard Stack is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Authorisation latency p95 | ≤ 450 ms | request into Processor to network-decision surface |
| Tokenisation latency p95 | ≤ 180 ms | card-enrol to vault-token receipt |
| Settlement completeness | 100% | captured transactions settled within cycle |
| PCI-scope leakage | 0 | no raw PAN egress from CardTokenVault |
| Fraud-check coverage | 100% | every authorisation evaluated against the risk engine |
| 3-D Secure coverage | 100% | liability-shifted flows authenticated through 3DS 2.x |

### 7.2 Runbook Triggers

- **Scheme adapter returning 5xx beyond the declared error budget.** AiEnhancedCardGateway re-routes candidate volume to a peer scheme where the issuer supports it; the failing adapter is drained and its health is escalated via Sentinel.
- **Cryptogram validation miss.** ValidateCryptogramAsync returns false; the authorisation is declined with a DeclineReason of cryptogram-mismatch and the event is retained in TokenAccessLog for forensic review.
- **Token-vault access-log spike on GetCardPANAsync.** SentinelPersonaService opens an investigation; the access-key is suspended pending operator ack; per-purpose quotas are reviewed.
- **Recurring payment batch stall.** ProcessRecurringPaymentAsync is run manually under an operator LICK; the stall cause is traced through the Processor queue and the scheduler is re-armed only after the batch is reconciled.
- **Settlement-file mismatch against the scheme.** SettleBatchAsync is held; the GetSettlementReportAsync is reconciled against the scheme-side file; the mismatch is evidenced for chargeback purposes.

### 7.3 Observability Surface

- Prometheus: korecard_authorisation_latency_seconds histogram per scheme.
- Prometheus: korecard_tokenisation_latency_seconds histogram per scheme.
- Prometheus: korecard_fraud_check_coverage_ratio gauge.
- Prometheus: korecard_pan_access_total counter per purpose.
- Grafana: KoreCard Sovereign Overview dashboard (scheme, corridor, merchant class).
- KorePulse: korecard.issued / activated / authorised / captured / refunded / reversed events.
- KoreAudit: per-card and per-transaction retention under the sovereign card retention class.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Card issuance envelope | KoreChain anchor with CardIssuanceResult + scheme + token reference |
| Authorisation envelope | KoreAudit record with AuthorizationRequest + AuthorizationResult + network response |
| Capture + settlement envelope | KoreChain anchor with CaptureResult + SettlementResult |
| Refund envelope | KoreAudit record with RefundRequest + RefundResult + reason |
| Cryptogram validation log | TokenAccessLog entry per cryptogram with ARQC / ARPC outcome |

## 8. Deployment Footprint

The production footprint of KoreCard Stack is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — korecard-stack namespace (sub-namespaces per module) |
| Namespace | korecard-orchestrator-prod / korecard-gateway-prod / cardtokenvault-prod / cardprocessor-prod |
| Runtime | .NET 10 (`KoreCardOrchestrator.Module.csproj` + `KoreCardGateway.Module.csproj` + `CardTokenVault.Module.csproj` + `CardProcessor.Module.csproj`) |
| Container image | kmsacr.azurecr.io/korecard-stack:v1.0.0-g9f324579f74f (per-module tags cut from the stack manifest) |
| Replica topology | orchestrator 6 issue / 4 activate / 4 limits · gateway 8 per scheme (visa / mc / amex / discover / unionpay) · vault 6 tokenize / 4 cryptogram / 4 network-token · processor 12 authorise / 8 capture / 6 settle / 4 refund / 4 recurring |
| Resource footprint (per replica) | 4 vCPU / 8Gi per processor replica; HSM-backed pod for vault cryptogram generation; dedicated mutual-TLS egress per scheme adapter |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreCard Stack holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Cardholder persona binding; issuance and activation gated by KoreID entitlement. |
| KoreVault | HSM-backed issuer key custody for cryptograms and network-token provisioning. |
| KoreOracle | Scheme-side configuration and interchange feeds consumed by AiEnhancedCardGateway. |
| LICK | HMAC-SHA256 LICK envelopes on every scheme-bound call via CardNetworkLickAuthenticationService. |
| RegulatoryGateway | PCI DSS v4.0 scope boundaries and scheme-rule attestation. |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreLedger | Posting of authorisation, capture, settlement, refund and reversal events. |
| PaymentFinality | Crystallisation of card-settlement obligations against the merchant's acquiring leg. |
| Sentinel | Fraud, chargeback and PCI-scope-leak escalations. |
| KoreAudit | Per-card and per-transaction retention under the card retention class. |
| KoreChain | Anchoring of issuance, authorisation, capture, settlement and reversal envelopes. |
| KorePulse | Transaction-grain observability and fraud-decision signals. |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreCard Stack. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Single Sovereign Surface | A standing sovereign commitment of KoreCard Stack — orchestrator, gateway, tokenvault and processor operated as one constitutional stack. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| PCI-Scope Isolation | A standing sovereign commitment of KoreCard Stack — raw pan never leaves cardtokenvault; every downstream consumer uses tokens only. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Network-Agnostic Gateway | A standing sovereign commitment of KoreCard Stack — visa, mastercard, amex, discover and unionpay operated under one cardgatewaycoordinator. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Bound Authorisation | A standing sovereign commitment of KoreCard Stack — every network call carries a cardnetworklickauthentication envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Deterministic Settlement | A standing sovereign commitment of KoreCard Stack — capture, settle, refund and reversal discipline published and enforced. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fraud-Integrated | A standing sovereign commitment of KoreCard Stack — per-authorisation fraud check, risk scoring and 3-d secure enforcement. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Cryptogram + Network Token | A standing sovereign commitment of KoreCard Stack — emv cryptograms and network tokens provisioned at the vault. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Issue | A declared step in the canonical operational flow of KoreCard Stack. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Activate | A declared step in the canonical operational flow of KoreCard Stack. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Tokenise | A declared step in the canonical operational flow of KoreCard Stack. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of KoreCard Stack. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Capture | A declared step in the canonical operational flow of KoreCard Stack. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Settle | A declared step in the canonical operational flow of KoreCard Stack. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreCard Stack. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreCard Stack. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreoracle | A versioned, signed, policy-bound interface with koreoracle. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreCard Stack falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreCard Stack is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreCard Stack is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

| Change class | Authority required | Posture |
|---|---|---|
| Control-plane configuration change | Operator quorum (m-of-n, m ≥ 3) | LICK-signed; anchored on KoreChain; dry-run replay mandatory |
| Cryptographic material rotation | Operator quorum + HSM attestation | FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d |
| Policy bundle promotion | Operator quorum + corridor owner | Shadow-mode 72h before enforcement; reversible by quorum |
| Emergency freeze | Any two sovereign operators | Immediate effect; automatic KoreChain anchor; 24h quorum review |
| Capacity / scale change | Operator quorum (advisory) | Auto-scaling bounded by pre-declared envelope |
| Schema evolution | Operator quorum + codebase PR review | Backward-compatible by contract; legacy readers retained |

No change escapes this matrix. There is no operator shortcut, no deployment fast-path, no break-glass that bypasses the LICK signature, KoreID attestation, and KoreChain anchoring of the change itself. Emergency actions exist but are *louder* than normal actions — they automatically raise the alert level, notify the full operator quorum, and require post-hoc ratification within 24 hours or the action is rolled back.

## 9d. Jurisdictional Reach

KoreCard Stack operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreCard Stack produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korecard-stack' — originating module identifier |
| `transition` | Named flow stage (see §4.99) |
| `actor.korekoid` | KoreID signer certificate thumbprint |
| `actor.persona` | Persona class (institutional, sovereign, etc.) |
| `actor.entitlement` | Entitlement token reference |
| `payload.hash` | SHA-256 over canonical payload |
| `policy.binding` | Policy binding reference (LICK-signed) |
| `corridor` | Corridor slug (e.g. `swift.mt103`) |
| `timestamp.utc` | RFC 3339 UTC timestamp (±50ms of network) |
| `signature.lick` | HMAC-SHA256 over canonical envelope |
| `anchor.korechain.tx` | KoreChain transaction ID |
| `anchor.external` | Bitcoin / Ethereum / TRON anchor refs |

Auditors, regulators, and authorised counterparties receive envelopes through the OmniView export plane under entitlement. Exports are themselves LICK-signed, KoreID-bound, anchored on KoreChain, and *replayable* — an auditor cannot receive an envelope and then have its contents silently changed. If any field on an envelope is subsequently disputed, the on-chain anchor is the authoritative reference.

## 9f. Adversarial Scenarios

The following scenarios walk through concrete adversarial conditions faced by KoreCard Stack in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Information Disclosure: Raw PAN egress from CardTokenVault into a downstream consumer.

**Adversary intent.** An actor attempts the following against KoreCard Stack: raw pan egress from cardtokenvault into a downstream consumer.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** GetCardPANAsync is access-key + purpose gated and logged to TokenAccessLog; other consumers read tokens only. PCI-scope boundary is enforced at the vault.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korecard-stack.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Caller forges a LICK envelope on a scheme-bound authorisation call.

**Adversary intent.** An actor attempts the following against KoreCard Stack: caller forges a lick envelope on a scheme-bound authorisation call.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** CardNetworkLickAuthenticationService validates every LICK envelope against KoreVault-held issuer keys before the call is egressed to the scheme adapter.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korecard-stack.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Tampering: Adversary modifies a cryptogram between the vault and the network.

**Adversary intent.** An actor attempts the following against KoreCard Stack: adversary modifies a cryptogram between the vault and the network.. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** ARQC / ARPC cryptograms are HSM-generated, carry a sequence counter and are validated by ValidateCryptogramAsync at the vault boundary before network submission.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korecard-stack.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreCard Stack from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreCard Stack. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreCard Stack over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Issue.**

KoreCard Stack performs the `issue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Activate.**

KoreCard Stack performs the `activate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Tokenise.**

KoreCard Stack performs the `tokenise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Authorise.**

KoreCard Stack performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Capture.**

KoreCard Stack performs the `capture` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**6. Settle.**

KoreCard Stack performs the `settle` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**7. Attest.**

KoreCard Stack performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreCard Stack are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| KCS-R-01 | Raw PAN egress from CardTokenVault into a downstream consumer. | High | GetCardPANAsync is access-key + purpose gated, logged to TokenAccessLog, and rate-limited per persona; all other consumers read tokens only; PCI DSS scope is enforced at the vault boundary. |
| KCS-R-02 | Cryptogram replay or sequence-counter drift. | Medium | CryptogramEngine enforces per-transaction sequence counters under HSM-backed issuer keys; ValidateCryptogramAsync refuses replayed or drifted cryptograms; the decline is retained in TokenAccessLog. |
| KCS-R-03 | Scheme adapter outage beyond the declared error budget. | Medium | AiEnhancedCardGateway re-routes candidate volume to a peer scheme where the issuer supports it; the failing adapter is drained; Sentinel opens an ops case on prolonged outage. |
| KCS-R-04 | Recurring-payment batch processes duplicate charges on stall recovery. | Medium | ProcessRecurringPaymentAsync is idempotency-keyed on the RecurringId + period; a stall recovery re-runs only uncharged periods; the batch is reconciled against the authorisation ledger before commit. |
| KCS-R-05 | 3-D Secure liability-shift evaded through adapter misconfiguration. | High | Perform3DSAuthenticationAsync is mandatory on liability-shifted flows; adapter configuration is KoreVault-retained and KoreChain-anchored; a bypass attempt is rejected and retained as an evidence event. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Authorisation latency p95 | ≤ 450 ms | request into Processor to network-decision surface |
| Tokenisation latency p95 | ≤ 180 ms | card-enrol to vault-token receipt |
| Settlement completeness | 100% | captured transactions settled within cycle |
| PCI-scope leakage | 0 | no raw PAN egress from CardTokenVault |
| Fraud-check coverage | 100% | every authorisation evaluated against the risk engine |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- PCI Security Standards Council, *PCI DSS v4.0*, Requirements 3 and 4.
- PCI 3DS (3-D Secure) Core Security Requirements.
- EMVCo, *EMV Integrated Circuit Card Specifications for Payment Systems v4.x*.
- EMVCo, *Payment Tokenisation Framework*.
- Visa Core Rules and Visa Product and Service Rules.
- MasterCard Rules.
- American Express Merchant Operating Guide (OperRegs).
- Discover Operating Regulations.
- UnionPay International Operating Regulations.
- ISO/IEC 7812 (PAN structure) and ISO/IEC 9564 (PIN management).
- `KoreCardOrchestrator.Module/Services/ICardOrchestrationService.cs` — internal contract.
- `KoreCardGateway.Module/Services/CardGatewayCoordinator.cs` — internal implementation.
- `CardTokenVault.Module/Services/ICardTokenVaultService.cs` — internal contract.
- `CardProcessor.Module/Services/ICardProcessorService.cs` — internal contract.
- KoreNet Whitepaper KN-WP-019, *KoreCard — Sovereign Card Persona Extension*.

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-056.*
