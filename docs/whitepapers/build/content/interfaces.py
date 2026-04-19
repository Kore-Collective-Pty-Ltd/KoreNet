"""
Per-module Public Interfaces block: representative endpoint / schema / event
samples. Schemas are canonical KoreNet shapes drawn from the codebase and
from the per-module documentation notes.
"""

from __future__ import annotations


# Each entry: list of (title, language_hint, code_block)
INTERFACES: dict[str, list[tuple[str, str, str]]] = {
    "korenet-api": [
        (
            "Ingress envelope headers (all accepted requests)",
            "http",
            """\
POST /v1/transfers/initiate HTTP/1.1
Host: api.korenet.cloud
Authorization: LICK HMAC-SHA256
X-Kore-Signature: 5b1f2c9d...
X-Kore-Timestamp: 2026-04-19T18:12:44Z
X-Kore-Key-Id: lick-signer-01:kv-koreconfigsa:2026-03
X-Kore-Signer-Cert: -----BEGIN CERTIFICATE-----\\n...\\n-----END CERTIFICATE-----
X-Kore-UETR: 4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93
X-Kore-Corridor: gbcc-swift-eu
X-Kore-Request-Id: 01HW9DQR7C1B7R5SYWFKD3V7RT
Content-Type: application/json
""",
        ),
        (
            "Canonical transfer initiation payload",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "debit": {
    "vault_pool": "KORE-KCSA-EUR500B",
    "amount": { "value": "250000.00", "currency": "EUR" }
  },
  "credit": {
    "beneficiary": {
      "name": "Allied Sovereign Treasury",
      "bic":  "ALLTGB2LXXX",
      "iban": "GB29NWBK60161331926819"
    },
    "amount": { "value": "250000.00", "currency": "EUR" }
  },
  "value_date": "2026-04-19",
  "remittance_info": "SETTLEMENT REF KESF-20260419-...",
  "regulatory_annex": { "lei": "213800ABC...", "purpose_code": "TREA" },
  "corridor": "gbcc-swift-eu",
  "priority": "HIGH_VALUE"
}
""",
        ),
        (
            "Accepted response (edge-signed)",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "status": "ACCEPTED_AT_EDGE",
  "sentinel_state": "SUBMITTED",
  "entitlement_decision": {
    "persona": "bw-maiden",
    "corridor": "gbcc-swift-eu",
    "allowed": true,
    "signed_at": "2026-04-19T18:12:44.117Z",
    "signature": "MEUCIQC...=="
  },
  "evidence_ref": {
    "korechain_epoch": 1812488,
    "korechain_leaf_hash": "a1b2c3..."
  }
}
""",
        ),
        (
            "Rejection response (fail-closed)",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "status": "REJECTED_AT_EDGE",
  "reason_code": "SIGNATURE_INVALID",
  "reason_detail": "LICK HMAC does not match canonical request string.",
  "sentinel_signal": "korenet.api.ingress.rejected",
  "evidence_ref": { "korepulse_event": "kp-ev-01HW9DQR..." }
}
""",
        ),
    ],
    "korechain": [
        (
            "Inclusion proof query",
            "http",
            """\
GET /proof/1812488/a1b2c3d4e5f6...?format=compact HTTP/1.1
Host: chain.korenet.cloud
Authorization: LICK HMAC-SHA256
""",
        ),
        (
            "Inclusion proof response",
            "json",
            """\
{
  "epoch": 1812488,
  "committed_at": "2026-04-19T18:12:44.362Z",
  "leaf_hash": "a1b2c3d4e5f6...",
  "merkle_root": "0xf1e2d3...",
  "proof": [
    { "hash": "b2c3d4...", "direction": "right" },
    { "hash": "c3d4e5...", "direction": "right" },
    { "hash": "d4e5f6...", "direction": "left"  }
  ],
  "external_anchors": [
    { "chain": "bitcoin",  "txid": "2f3e...", "confirmations": 6 },
    { "chain": "ethereum", "txhash": "0xa1...", "block": 22014998 }
  ],
  "proof_service_signature": "MEUCIBC..."
}
""",
        ),
        (
            "Validator batch commit event",
            "json",
            """\
{
  "epoch": 1812488,
  "merkle_root": "0xf1e2d3...",
  "validator_signatures": {
    "bitcoin_quorum":  { "required": 14, "collected": 17 },
    "ethereum_quorum": { "required": 24, "collected": 29 },
    "tron_quorum":     { "required": 32, "collected": 39 }
  },
  "leaf_count": 18422,
  "committed_at": "2026-04-19T18:12:44.362Z"
}
""",
        ),
    ],
    "koreid": [
        (
            "Short-lived signer certificate issuance",
            "http",
            """\
POST /v1/certificates/issue HTTP/1.1
Host: id.korenet.cloud
Authorization: LICK HMAC-SHA256
Content-Type: application/json

{
  "subject_persona": "bw-maiden",
  "class": "signer",
  "validity_minutes": 15,
  "corridor_scope": ["gbcc-swift-eu", "koresettlement-mx"],
  "device_binding": { "fingerprint": "abc123...", "webauthn_assertion": "..." },
  "geo_binding": { "country": "ZA", "city_zone": "SAND" }
}
""",
        ),
        (
            "Signed entitlement decision",
            "json",
            """\
{
  "persona": "bw-maiden",
  "corridor": "gbcc-swift-eu",
  "rail": "swift-mt",
  "amount_band": { "max_value": "1000000.00", "currency": "EUR" },
  "allowed": true,
  "expires_at": "2026-04-19T18:27:44Z",
  "bindings": {
    "device":    "abc123...",
    "geo":       "ZA.SAND",
    "velocity_band": "tier-2",
    "behavioural_score": 0.14
  },
  "signature": "MEUCIQC...=="
}
""",
        ),
        (
            "OCSP response excerpt",
            "text",
            """\
thisUpdate:       2026-04-19T18:12:39.000Z
nextUpdate:       2026-04-19T18:12:44.000Z
responderID:      CN=KoreID OCSP Responder 02
certStatus:       good | revoked(reason=keyCompromise) | unknown
""",
        ),
    ],
    "korevault": [
        (
            "APO transition event",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "pool": "KORE-KCSA-EUR500B",
  "amount": { "value": "250000.00", "currency": "EUR" },
  "transition": {
    "from": "DEPENDABLE",
    "to":   "AVAILABLE",
    "evidence": {
      "korechain_epoch": 1812488,
      "korechain_leaf_hash": "a1b2c3..."
    }
  },
  "signed_at": "2026-04-19T18:12:44.962Z",
  "lick_signature": "MEUCIQC..."
}
""",
        ),
        (
            "PayLockXLock acquire",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "pool": "KORE-KCSA-EUR500B",
  "amount": { "value": "250000.00", "currency": "EUR" },
  "fee_buffer": { "value": "60.00", "currency": "EUR" },
  "lock_window_seconds": 300,
  "acquired_at": "2026-04-19T18:12:44.117Z",
  "lock_id": "plx-lock-01HW9DQR..."
}
""",
        ),
        (
            "Daily nostro reconciliation attestation",
            "json",
            """\
{
  "pool": "KORE-INVESTEC-ZAR",
  "reconciliation_date": "2026-04-19",
  "counterparty_statement": "camt.053.001.10",
  "balance_vault":       "842301551.27",
  "balance_counterparty":"842301551.27",
  "difference":          "0.00",
  "drift_score":         0.0,
  "signed_by": "korevault-reconciler",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "korepulse": [
        (
            "Golden-signal ingress (from any module)",
            "json",
            """\
{
  "emitter": "korenet-api",
  "corridor": "gbcc-swift-eu",
  "signals": {
    "request_rate_per_second": 14822.0,
    "p95_latency_ms": 132.0,
    "error_rate":      0.0012,
    "saturation":      0.41
  },
  "window": "10s",
  "observed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Drift score publication",
            "json",
            """\
{
  "corridor": "gbcc-swift-eu",
  "drift_score": 0.0,
  "tier_contributions": {
    "edge":  0.0, "core": 0.0, "vault": 0.0, "chain": 0.0, "rail": 0.0
  },
  "observed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Remediation invocation (KoreDoctor)",
            "json",
            """\
{
  "playbook": "api-latency-drain",
  "reason": "p95_latency_ms_breach",
  "target": { "module": "korenet-api", "region": "eu-west" },
  "invoked_by": "korepulse.koredoctor",
  "invoked_at": "2026-04-19T18:12:49Z",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "sentinel": [
        (
            "TransactionState enum (transaction lifecycle)",
            "csharp",
            """\
// Sentinel.Module/Enums/SentinelEnums.cs
// LOCKED - DO NOT MODIFY VALUES.
public enum TransactionState
{
    CREATED = 0,
    SUBMITTED = 1,
    BANK_ACCEPTED = 2,
    IN_CLEARING = 3,
    CREDITED = 4,
    FINAL = 5,
    REJECTED = 6,
    RETURNED = 7,
    FAILED = 8,
    CANCELLED = 9,
    PENDING_REVIEW = 10,
    ESCALATED = 11,
    FROZEN = 12
}
""",
        ),
        (
            "SentinelState enum (supervisor case escalation)",
            "csharp",
            """\
// KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs
public enum SentinelState
{
    CASE_OPEN,
    TIER_0_OBSERVATION,
    TIER_1_TECH_NUDGE,
    TIER_2_OPS_ESCALATION,
    TIER_3_COMPLIANCE_NOTICE,
    TIER_4_EXEC_NOTICE,
    TIER_5_REGULATORY_READY_DRAFT,
    READY_FOR_SUBMISSION,
    CLOSED_ACK_RECEIVED,
    CLOSED_WRITTEN_POSITION,
    CLOSED_REMEDIATED,
    ABORTED_ROLLBACK,
    ERROR_REQUIRES_HUMAN
}
""",
        ),
        (
            "State transition event",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "from": "SUBMITTED",
  "to":   "BANK_ACCEPTED",
  "krpt_outcomes": [
    { "krpt_id": "KRPT-LC-003", "outcome": "observe" },
    { "krpt_id": "KRPT-FR-011", "outcome": "observe" }
  ],
  "evidence": {
    "entitlement_decision_ref": "koreid-ed-01HW9DQR...",
    "ingress_attestation_ref": "korenet-api-ia-01HW9DQR..."
  },
  "transitioned_at": "2026-04-19T18:12:45.203Z",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "FROZEN state record",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "state": "FROZEN",
  "krpt_trigger": "KRPT-SA-021",
  "reason_detail": "Counterparty BIC matched OFAC SDN list revision 2026-04-19T00:00Z.",
  "capital_hold_ref": "korevault-hold-01HW9DQR...",
  "escalation_target": "supervisor_quorum",
  "frozen_at": "2026-04-19T18:12:46.091Z",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "gbcc": [
        (
            "SWIFT dispatch (pacs.008 inner payload, truncated)",
            "xml",
            """\
<FIToFICstmrCdtTrf>
  <GrpHdr>
    <MsgId>4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93</MsgId>
    <CreDtTm>2026-04-19T18:12:44Z</CreDtTm>
    <NbOfTxs>1</NbOfTxs>
  </GrpHdr>
  <CdtTrfTxInf>
    <PmtId>
      <InstrId>KN-INSTR-01HW9DQR...</InstrId>
      <EndToEndId>KESF-20260419-E2E-...</EndToEndId>
      <UETR>4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93</UETR>
    </PmtId>
    <IntrBkSttlmAmt Ccy="EUR">250000.00</IntrBkSttlmAmt>
    <Dbtr><Nm>Kore Nation Treasury</Nm></Dbtr>
    <Cdtr><Nm>Allied Sovereign Treasury</Nm></Cdtr>
    <CdtrAcct><Id><IBAN>GB29NWBK60161331926819</IBAN></Id></CdtrAcct>
  </CdtTrfTxInf>
</FIToFICstmrCdtTrf>
""",
        ),
        (
            "Correspondent playbook record",
            "json",
            """\
{
  "counterparty": "Investec Bank (ZAF)",
  "bic": "IVESZAJJXXX",
  "preferred_format": "pacs.008.001.10",
  "fallback_format":  "MT103",
  "cutoff_times_utc": {
    "ZAR": "15:30",
    "USD": "18:00",
    "EUR": "16:00"
  },
  "acknowledgement_expected_within_seconds": 180,
  "dispute_playbook_ref": "gbcc-playbook-disputes-investec",
  "signed_by": "gbcc-governance-2026-03",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "MT199 acknowledgement example",
            "text",
            """\
:20:MTACK-01HW9DQR
:21:KESF-20260419-E2E-...
:79:ACKNOWLEDGED BY IVESZAJJXXX
              VALUE 2026-04-19
              AMT EUR 250000.00
              UETR 4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93
""",
        ),
    ],
    "koreorchestrator": [
        (
            "Composed plan envelope",
            "json",
            """\
{
  "plan_id": "orch-plan-01HW9DQR...",
  "originator_persona": "bw-maiden",
  "rail_decision": {
    "primary":   { "module": "koresettlement", "rail": "swift-mt" },
    "fallback":  { "module": "gbcc",           "rail": "rtgs" }
  },
  "forward_actions": [
    { "step": 1, "module": "korevault",      "action": "reserve_capacity" },
    { "step": 2, "module": "gbcc",           "action": "dispatch_swift" },
    { "step": 3, "module": "koresettlement", "action": "declare_final" }
  ],
  "compensations": [
    { "for_step": 1, "action": "release_capacity" },
    { "for_step": 2, "action": "recall_swift" }
  ],
  "policy_decision": { "korenation_allowed": true, "sentinel_state": "BANK_ACCEPTED",
                        "treasury_envelope_pass": true },
  "ai_advisory": { "rail_recommendation": "swift-mt", "confidence": 0.92 },
  "composed_at": "2026-04-19T18:12:44.027Z",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Saga step event",
            "json",
            """\
{
  "plan_id": "orch-plan-01HW9DQR...",
  "step": 2,
  "module": "gbcc",
  "action": "dispatch_swift",
  "outcome": "success",
  "evidence_ref": "gbcc-dispatch-01HW9DQR...",
  "duration_ms": 812,
  "signed_at": "2026-04-19T18:12:45.112Z",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "lick": [
        (
            "Signing request (HMAC floor)",
            "http",
            """\
POST /v1/sign HTTP/1.1
Host: lick.korenet.cloud
Content-Type: application/json

{
  "floor": "hmac",
  "policy_binding": {
    "envelope_hash": "a1b2c3...",
    "authorised_signer": "bw-maiden",
    "authorised_counterparty": "IVESZAJJXXX",
    "authorised_window": { "not_before": "...", "not_after": "..." },
    "authorised_rail": "swift-mt"
  },
  "message": "base64(canonical-envelope)"
}
""",
        ),
        (
            "Signing request (HSM ceiling)",
            "http",
            """\
POST /v1/hsm/sign HTTP/1.1
Host: lick.korenet.cloud
Content-Type: application/json

{
  "ceiling": "hsm-rsa4096",
  "policy_binding": { "...": "..." },
  "quad_signatories_required": ["bw-maiden", "governor", "kss-dao", "gen-benjii"],
  "message": "base64(canonical-envelope)"
}
""",
        ),
        (
            "ReceiptChain leaf",
            "json",
            """\
{
  "receipt_id": "lick-rcpt-01HW9DQR...",
  "floor_or_ceiling": "hsm-rsa4096",
  "policy_binding_hash": "a1b2c3...",
  "signer_identity": "bw-maiden",
  "signed_at": "2026-04-19T18:12:44.362Z",
  "outcome": "signed",
  "korechain_epoch": 1812488,
  "forward_chain_prev": "prev-leaf-hash",
  "forward_chain_hash": "this-leaf-hash"
}
""",
        ),
    ],
    "koremesh": [
        (
            "Envelope with hop chain",
            "json",
            """\
{
  "envelope_id": "km-env-01HW9DQR...",
  "destination_jurisdiction": "S2S-SGP",
  "payload_hash": "a1b2c3...",
  "uplink_chain": [
    { "station": "KM-ST-LEO-017", "signed_at": "2026-04-19T18:12:45.014Z",
      "pqc_signature": "Dilithium-5:AQID..." },
    { "station": "KM-ST-GEO-004", "signed_at": "2026-04-19T18:12:45.812Z",
      "pqc_signature": "Dilithium-5:BAUG..." },
    { "station": "KM-ST-LEO-042", "signed_at": "2026-04-19T18:12:46.117Z",
      "pqc_signature": "Dilithium-5:CDEF..." }
  ],
  "delivery_proof": {
    "received_at": "2026-04-19T18:12:46.203Z",
    "verifier_signature": "Dilithium-5:DEFA..."
  }
}
""",
        ),
        (
            "PQC handshake session descriptor",
            "json",
            """\
{
  "session_id": "km-pqc-01HW9DQR...",
  "peer_stations": ["KM-ST-LEO-017", "KM-ST-GEO-004"],
  "kem": "CRYSTALS-Kyber-1024",
  "signature_suite": "CRYSTALS-Dilithium-5",
  "session_established_at": "2026-04-19T18:00:00Z",
  "rotation_at": "2026-04-19T18:15:00Z",
  "signature": "Dilithium-5:..."
}
""",
        ),
    ],
    "korebridge": [
        (
            "Corridor-register entry",
            "json",
            """\
{
  "pair": "BTC->USD",
  "eligible_venues": ["okx", "kraken", "bank-of-china-cbdc"],
  "rate_band": { "floor_bps": 8, "cap_bps": 42 },
  "exposure_cap_usd": "20000000.00",
  "counterparty_class_whitelist": ["allied-sovereign", "tier-1-bank"],
  "signed_by": "koretreasury-quorum-2026-03",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "HTLC pair envelope",
            "json",
            """\
{
  "pair_id": "kb-pair-01HW9DQR...",
  "fiat_leg": {
    "module": "korevault",
    "pool": "KORE-INVESTEC-USD",
    "amount": { "value": "1000000.00", "currency": "USD" },
    "timelock": "2026-04-19T20:00:00Z"
  },
  "crypto_leg": {
    "chain": "bitcoin",
    "contract": "P2SH-HTLC",
    "amount_satoshi": 3214567890,
    "timelock_block": 914002
  },
  "preimage_custodian": "lick-hsm",
  "composed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "korecard": [
        (
            "Authorisation message (ISO 8583 canonical fields)",
            "json",
            """\
{
  "mti": "0100",
  "pan_token": "CMS-TOK-01HW9DQR...",
  "processing_code": "000000",
  "amount_transaction": "25000",
  "currency": "840",
  "stan": "442301",
  "acquirer_bin": "421234",
  "merchant_category_code": "5812",
  "merchant_name": "ALLIED RESTAURANT LDN",
  "pos_entry_mode": "071",
  "3ds_record": { "version": "2.2.0", "transaction_status": "Y", "eci": "05" },
  "behavioural_score": 0.08,
  "entitlement_decision_ref": "koreid-ed-01HW9DQR..."
}
""",
        ),
        (
            "Scheme clearing file excerpt (IPM)",
            "text",
            """\
HDR Clearing File Date 2026-04-19
...TCR-0 1403 PAN-TOK=CMS-TOK-01HW9DQR... AMT=25000 CUR=840
...TCR-1 ARD=approved MERCHANT=ALLIED RESTAURANT LDN MCC=5812
...TCR-2 AUTH-CODE=442301 STAN=442301 KoreID-Persona=bw-maiden
""",
        ),
    ],
    "kors-golive": [
        (
            "Section arming envelope (section 11 — KoreSettlement corridor arm)",
            "json",
            """\
{
  "section": 11,
  "section_name": "koresettlement-corridor-arm",
  "readiness_criteria_passed": {
    "health_probe_green_minutes": 15,
    "golden_signals_in_band": true,
    "drift_score_zero": true,
    "operator_signature_present": true,
    "compliance_signature_present": true,
    "external_notary_signature_present": true
  },
  "arming_authority": "sovereign-operator-quorum",
  "armed_at": "2026-04-19T18:12:44Z",
  "signed_by": ["bw-maiden", "governor", "kss-dao", "gen-benjii"],
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Global autonomy state flag",
            "json",
            """\
{
  "autonomy_state": "ACTIVE",
  "input_states": {
    "sentinel":     "ACTIVE",
    "gbcc":         "ACTIVE",
    "kors-golive":  "ACTIVE"
  },
  "transitioned_at": "2026-04-19T18:12:44Z",
  "evacuation_window_seconds": 300,
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "hummingbird": [
        (
            "Sniff-trace entry",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "persona": "bw-maiden",
  "scoring": [
    { "at_state": "SUBMITTED", "score": 0.08,
      "top_features": ["velocity_30s", "geo_home", "counterparty_history"] },
    { "at_state": "BANK_ACCEPTED", "score": 0.09,
      "top_features": ["amount_band", "velocity_300s", "geo_home"] }
  ],
  "pep_match": false,
  "adverse_media_match": false,
  "model_version": "hb777-2026-04-w03",
  "signed_at": "2026-04-19T18:12:44.982Z",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Drift detector output",
            "json",
            """\
{
  "model_version": "hb777-2026-04-w03",
  "input_drift_statistic": 0.021,
  "output_drift_statistic": 0.017,
  "drift_band": "within-bounds",
  "window": "24h",
  "observed_at": "2026-04-19T18:00:00Z",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "omniview": [
        (
            "Canonical union record",
            "json",
            """\
{
  "corridor": "gbcc-swift-eu",
  "tiers": {
    "edge":  { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "core":  { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "vault": { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "chain": { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" },
    "rail":  { "balance_eur": "500000000000.00", "snapshot_at": "2026-04-19T18:12:44Z" }
  },
  "drift_score": 0.0,
  "signed_at": "2026-04-19T18:12:44.992Z",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Exception record",
            "json",
            """\
{
  "exception_id": "ov-exc-01HW9DQR...",
  "corridor": "koresettlement-gb",
  "drift_score": 0.023,
  "tiers_involved": ["core", "rail"],
  "opened_at": "2026-04-19T18:12:44Z",
  "acknowledged_by": "compliance-supervisor-02",
  "acknowledged_at": "2026-04-19T18:18:14Z",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "quest": [
        (
            "Decision-log entry",
            "json",
            """\
{
  "decision_id": "quest-dec-01HW9DQR...",
  "intent": "Arm sovereign liquidity campaign GBCC-SWIFT-EU-2026-Q2.",
  "persona": "gen-benjii",
  "context_pack_ref": "quest-ctx-01HW9DQR...",
  "outcome": "approved",
  "decided_at": "2026-04-19T18:12:44Z",
  "korechain_epoch": 1812488,
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Campaign envelope",
            "json",
            """\
{
  "campaign_id": "quest-camp-01HW9DQR...",
  "title": "Sovereign Liquidity Campaign GBCC-SWIFT-EU-2026-Q2",
  "drill_attestation_ref": "quest-drill-01HW9DQR...",
  "live_fire_arming_at": "2026-04-20T08:00:00Z",
  "plan_refs": ["orch-plan-01HW9DQR...", "orch-plan-01HW9DQR02..."],
  "signatories": ["bw-maiden", "governor", "kss-dao", "gen-benjii"],
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "koretreasury": [
        (
            "Position-book entry",
            "json",
            """\
{
  "snapshot_at": "2026-04-19T18:12:44Z",
  "pool": "KORE-KCSA-EUR500B",
  "available": "498120000000.00",
  "committed":   "1450000000.00",
  "encumbered":   "430000000.00",
  "in_flight":    "250000.00",
  "forecast_24h": "497800000000.00",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Exposure envelope",
            "json",
            """\
{
  "counterparty": "Investec Bank (ZAF)",
  "corridor": "gbcc-swift-zar",
  "asset_class": "fiat",
  "exposure_cap_zar": "5000000000.00",
  "current_exposure_zar": "842301551.27",
  "breach": false,
  "signed_by": "koretreasury-quorum-2026-03",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "paylockx": [
        (
            "Initiation payload (FastAPI KOREVAULT ENGINE)",
            "json",
            """\
{
  "transaction_id": "plx-tx-01HW9DQR...",
  "vault_id": "KORE-KCSA-EUR500B",
  "required_signers": 2,
  "debit": { "amount": "1000000.00", "currency": "USD" },
  "credit": { "beneficiary_iban": "...", "beneficiary_name": "..." },
  "rail_preference": "swift-mt",
  "forced_credit": true,
  "processing_priority": "EMERGENCY",
  "initiated_by": "bw-maiden",
  "initiated_at": "2026-04-19T18:12:44.027Z",
  "invisible_force": {
    "x509_signer_cert_pem": "...",
    "rate_limit_bucket": "vault:KORE-KCSA-EUR500B",
    "pow_difficulty": "0000",
    "hybrid_signature": { "ecdsa": "...", "dilithium3": "..." }
  }
}
""",
        ),
        (
            "Approval payload",
            "json",
            """\
{
  "transaction_id": "plx-tx-01HW9DQR...",
  "signer_persona": "gen-benjii",
  "approval": true,
  "approved_at": "2026-04-19T18:13:02.117Z",
  "lick_signature": "MEUCIQC...",
  "x509_signer_cert_pem": "..."
}
""",
        ),
        (
            "Release-code pack",
            "json",
            """\
{
  "transaction_id": "plx-tx-01HW9DQR...",
  "certificate_hash":             "a1b2c3...",
  "settlement_transaction_id":    "KESF-20260419-01HW9DQR...",
  "release_id":                   "REL-20260419T181244Z-01HW9DQR",
  "compliance_certificate_number":"CC-20260419-01HW9DQR-UUID",
  "pid_primary":                  "PID-P-01HW9DQR",
  "pid_secondary":                "PID-S-01HW9DQR",
  "verification_hash":            "d4e5f6..."
}
""",
        ),
    ],
    "korenation": [
        (
            "Jurisdictional policy entry",
            "json",
            """\
{
  "jurisdiction": "ZA",
  "permitted_rails": ["rtgs-safsys", "swift-mx", "swift-mt", "ach-zappp"],
  "permitted_counterparty_classes": ["allied-sovereign", "tier-1-bank", "tier-2-bank"],
  "permitted_asset_classes": ["fiat", "stablecoin", "cbdc"],
  "reporting_schema_refs": ["sarb-cem", "fic-fatf"],
  "sanctions_feed_refs": ["ofac", "eu", "un", "uk", "za-fic"],
  "signed_by": "sovereign-operator-quorum-2026-03",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Per-regulator reporting pack (excerpt)",
            "json",
            """\
{
  "pack_id": "korenation-pack-ZA-2026-04-19",
  "regulator": "SARB",
  "period": { "start": "2026-04-19", "end": "2026-04-19" },
  "sections": [
    "sanctions_activity", "regulatory_relevant_transactions",
    "aml_escalations", "legal_hold_status"
  ],
  "total_transactions_reported": 18422,
  "signed_by": "sovereign-operator-quorum-2026-03",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "koresettlement": [
        (
            "Canonical settlement instruction",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "canonical_form": {
    "debit":  { "bic": "KCSAXXXX", "iban": "CH1234...", "amount": "250000.00", "currency": "EUR" },
    "credit": { "bic": "ALLTGB2L", "iban": "GB29NWBK6016...", "amount": "250000.00", "currency": "EUR" },
    "value_date": "2026-04-19",
    "intermediary_chain": [],
    "remittance_info": "SETTLEMENT REF KESF-20260419-...",
    "regulatory_annex": { "lei": "213800ABC...", "purpose_code": "TREA" }
  },
  "rail": "swift-mx",
  "format": "pacs.008.001.10",
  "lick_signature": "MEUCIQC..."
}
""",
        ),
        (
            "Seven-artefact finality declaration",
            "json",
            """\
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "artefacts": {
    "canonical_instruction_ref": "ks-canon-01HW9DQR...",
    "gbcc_dispatch_attestation_ref": "gbcc-disp-01HW9DQR...",
    "counterparty_ack_ref": "gbcc-ack-01HW9DQR...",
    "korechain_inclusion_ref": "kc-incl-1812488-a1b2c3...",
    "korevault_apo_ref": "kv-apo-01HW9DQR...",
    "sentinel_dossier_ref": "sent-dossier-01HW9DQR...",
    "omniview_drift_attestation_ref": "ov-drift-01HW9DQR..."
  },
  "declared_final_at": "2026-04-19T18:12:48.117Z",
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
    "escrow": [
        (
            "Arming envelope",
            "json",
            """\
{
  "escrow_id": "esc-01HW9DQR...",
  "originator": "bw-maiden",
  "counterparty": "allied-sovereign-treasury",
  "amount": { "value": "5000000.00", "currency": "USD" },
  "rail_target_on_release": "koresettlement-swift-mx",
  "release_authority": "quorum-2-of-3",
  "conditions": [
    { "type": "time", "not_before": "2026-04-20T00:00:00Z" },
    { "type": "event", "korepulse_event": "bond-maturity-2026-04-20" },
    { "type": "evidence", "korechain_inclusion_required": true }
  ],
  "armed_at": "2026-04-19T18:12:44Z",
  "signature": "MEUCIQC..."
}
""",
        ),
        (
            "Release decision",
            "json",
            """\
{
  "escrow_id": "esc-01HW9DQR...",
  "conditions_satisfied": true,
  "release_authority_signed_by": ["bw-maiden", "governor"],
  "released_at": "2026-04-20T00:00:05Z",
  "rail_dispatch_ref": "ks-canon-01HW9DQR...",
  "release_code_pack": {
    "certificate_hash": "a1b2c3...",
    "settlement_transaction_id": "KESF-20260420-01HW9DQR...",
    "compliance_certificate_number": "CC-20260420-01HW9DQR-UUID"
  },
  "signature": "MEUCIQC..."
}
""",
        ),
    ],
}
