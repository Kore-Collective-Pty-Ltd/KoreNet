"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID = void 0;
exports.executeMlgIoltaSovereignPayoutRunbook = executeMlgIoltaSovereignPayoutRunbook;
const evidenceArtifact_1 = require("./evidenceArtifact");
/**
 * RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001 — preflight-evidence verifier.
 *
 * The spec (config/runbooks/rb-mlg-iolta-sovereign-payout-001.yaml) is a
 * PROPOSAL: it intentionally omits scriptPath until approval, defaults
 * dryRun:true, and lists preflight requirements (approval ticket, beneficiary
 * onboarding, vault mapping, confirmation phrase, PNR state). This dispatcher
 * evaluates sealed evidence for each requirement and reports the verdict.
 * It has no payout path — no payment is constructed, signed, or transmitted
 * under any parameter set. Money movement requires an approved, separately
 * registered execution handler; this runbook's registry movesMoney flag
 * describes the proposal, not this verifier.
 */
exports.MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID = 'RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001';
const EVIDENCED_REQUIREMENTS = [
    'approval_ticket_present',
    'beneficiary_onboarded',
    'vault_mapping_present',
];
const EXECUTOR_ENFORCED_REQUIREMENTS = [
    'exact_confirmation_phrase',
    'pnr_go_live_armed',
    'pnr_kill_switch_clear',
];
function requiredObject(value, name) {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
        throw new Error(`Missing required parameter object: ${name}`);
    }
    return value;
}
function evaluateRequirement(requirement, preflightEvidence) {
    const digest = preflightEvidence[requirement];
    if (!digest) {
        return { requirement, status: 'NOT_EVIDENCED', detail: 'no sealed evidence digest supplied' };
    }
    try {
        const verified = (0, evidenceArtifact_1.verifyEvidenceArtifact)(digest);
        if ((0, evidenceArtifact_1.artifactAttests)(verified.artifact, 'requirement', requirement, ['VERIFIED', 'PASS', 'PRESENT'])) {
            return {
                requirement,
                status: 'VERIFIED',
                evidenceDigest: digest,
                detail: `sealed evidence ${digest.slice(0, 16)}… verified byte-exact and attests ${requirement}`,
            };
        }
        return {
            requirement,
            status: 'NOT_EVIDENCED',
            evidenceDigest: digest,
            detail: `evidence ${digest.slice(0, 16)}… verified byte-exact but does not attest ${requirement}`,
        };
    }
    catch (error) {
        if (error instanceof evidenceArtifact_1.EvidenceNotFoundError) {
            return {
                requirement,
                status: 'NOT_EVIDENCED',
                evidenceDigest: digest,
                detail: `declared evidence digest ${digest.slice(0, 16)}… absent from the evidence store`,
            };
        }
        throw error;
    }
}
function executeMlgIoltaSovereignPayoutRunbook(options) {
    const { parameters, correlationId } = options;
    const allowed = new Set(['executionIntentObject', 'preflightEvidence', 'dryRun']);
    const unexpected = Object.keys(parameters).filter((key) => !allowed.has(key));
    if (unexpected.length > 0) {
        throw new Error(`Unsupported parameters: ${unexpected.join(', ')}`);
    }
    const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
    if (intent['runbookId'] !== exports.MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID) {
        throw new Error(`executionIntentObject.runbookId must be ${exports.MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID}`);
    }
    if (intent['requestedAction'] !== 'EVALUATE_IOLTA_PAYOUT_PREFLIGHT') {
        throw new Error('executionIntentObject.requestedAction must be EVALUATE_IOLTA_PAYOUT_PREFLIGHT');
    }
    const rawEvidence = parameters['preflightEvidence'];
    const preflightEvidence = {};
    if (rawEvidence !== undefined) {
        for (const [key, digest] of Object.entries(requiredObject(rawEvidence, 'preflightEvidence'))) {
            preflightEvidence[key] = (0, evidenceArtifact_1.normalizeEvidenceDigest)(digest, `preflightEvidence.${key}`);
        }
    }
    const unknownRequirements = Object.keys(preflightEvidence).filter((key) => !EVIDENCED_REQUIREMENTS.includes(key));
    if (unknownRequirements.length > 0) {
        throw new Error(`preflightEvidence contains unknown requirements: ${unknownRequirements.join(', ')}`);
    }
    const requirements = [
        ...EVIDENCED_REQUIREMENTS.map((requirement) => evaluateRequirement(requirement, preflightEvidence)),
        ...EXECUTOR_ENFORCED_REQUIREMENTS.map((requirement) => ({
            requirement,
            status: 'ENFORCED_BY_EXECUTOR',
            detail: 'enforced by the governed executor gate chain — confirmation phrase, RS256 approval envelope and PNR preflight were satisfied before this handler ran',
        })),
    ];
    const verifiedRequirementCount = requirements.filter((requirement) => requirement.status === 'VERIFIED' || requirement.status === 'ENFORCED_BY_EXECUTOR').length;
    const preflightSatisfied = verifiedRequirementCount === requirements.length;
    return {
        status: 'COMPLETED',
        message: `IOLTA payout preflight evaluation complete: ${verifiedRequirementCount}/` +
            `${requirements.length} requirements satisfied; preflight ` +
            `${preflightSatisfied ? 'SATISFIED' : 'NOT satisfied'}. No payout was executed — ` +
            'this dispatcher is verification-only; delivery requires an approved execution handler ' +
            'and remains owner-gated.',
        runbookId: exports.MLG_IOLTA_SOVEREIGN_PAYOUT_RUNBOOK_ID,
        correlationId,
        executedAt: new Date().toISOString(),
        verificationOnly: true,
        specStatus: 'PROPOSAL',
        executionStatus: 'PREFLIGHT_EVIDENCE_EVALUATED',
        requirements,
        verifiedRequirementCount,
        preflightSatisfied,
        payoutExecuted: false,
        fundsMoved: false,
        deliveryExecuted: false,
        note: 'Spec status is PROPOSAL and intentionally omits scriptPath until approval. This handler ' +
            'evaluates preflight evidence only — it constructs, signs, and transmits no payment ' +
            'instruction under any parameter set.',
    };
}
//# sourceMappingURL=mlgIoltaSovereignPayoutRunbook.js.map