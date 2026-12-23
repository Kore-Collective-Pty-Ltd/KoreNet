"use strict";
// Amount-banded approval for the RB-K777-* money runbooks.
//
// Owner policy 2026-11-29, shipped as release/korenet-777/approval-policy.json and
// applied to the instruction total in the instruction's own currency:
//
//   amount <= 5,000,000.00      STANDARD  one approval envelope (the ordinary gate)
//   amount >  5,000,000.00      APPROVER  plus a distinct checker envelope from a human
//   amount >  500,000,000.00    OWNER     plus a human checker; the owner is the maker or
//                                         the checker and counts only as a human authority
//   amount >  5,000,000,000.00  QUORUM    maker and checker both human and distinct,
//                                         one of them the owner
//
// An amount that is missing or not an exact two-decimal string is evaluated at the
// highest band. An authority counts as human only when the trusted registry says
// automated:false explicitly. The go-live publication runbook is signed by the owner.
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.K777_OWNER_SIGNED_RUNBOOK_IDS = exports.K777_MONEY_RUNBOOK_IDS = exports.K777_APPROVAL_POLICY_PATH = void 0;
exports.parseK777Policy = parseK777Policy;
exports.loadK777Policy = loadK777Policy;
exports.k777Requirement = k777Requirement;
exports.k777ApproverProblems = k777ApproverProblems;
exports.verifyK777Approval = verifyK777Approval;
const node_fs_1 = __importDefault(require("node:fs"));
const node_path_1 = __importDefault(require("node:path"));
const approvalEnvelope_1 = require("./approvalEnvelope");
const dualApproval_1 = require("./dualApproval");
exports.K777_APPROVAL_POLICY_PATH = node_path_1.default.join('release', 'korenet-777', 'approval-policy.json');
exports.K777_MONEY_RUNBOOK_IDS = new Set([
    'RB-K777-TREASURY-RESERVE',
    'RB-K777-TREASURY-INSTRUCT',
    'RB-K777-PAYROLL-RESERVE',
    'RB-K777-PAYROLL-RELEASE',
]);
exports.K777_OWNER_SIGNED_RUNBOOK_IDS = new Set([
    'RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT',
]);
const AMOUNT_PATTERN = /^(0|[1-9]\d{0,17})\.(\d{2})$/;
function toMinor(raw) {
    if (typeof raw !== 'string')
        return null;
    const match = AMOUNT_PATTERN.exec(raw);
    return match ? BigInt(match[1]) * 100n + BigInt(match[2]) : null;
}
function parseK777Policy(document) {
    if (typeof document !== 'object' || document === null)
        throw new Error('approval policy must be an object');
    const doc = document;
    const owner = doc['owner']?.['approverId'];
    if (doc['schemaVersion'] !== '1.0.0')
        throw new Error('approval policy schemaVersion must be 1.0.0');
    if (typeof owner !== 'string' || !owner.trim())
        throw new Error('approval policy owner.approverId is required');
    if (doc['comparison'] !== 'STRICTLY_GREATER_THAN')
        throw new Error('approval policy comparison must be STRICTLY_GREATER_THAN');
    if (doc['automatedApproversCount'] !== false)
        throw new Error('approval policy automatedApproversCount must be false');
    if (!Array.isArray(doc['bands']) || doc['bands'].length === 0)
        throw new Error('approval policy bands are required');
    const bands = doc['bands'].map((raw, index) => {
        const band = raw;
        const aboveMinor = toMinor(band['above']);
        if (aboveMinor === null)
            throw new Error(`bands[${index}].above must be a two-decimal amount`);
        if (!Number.isInteger(band['approvers']) || band['approvers'] < 0 || band['approvers'] > 2) {
            throw new Error(`bands[${index}].approvers must be 0, 1 or 2`);
        }
        if (typeof band['ownerRequired'] !== 'boolean')
            throw new Error(`bands[${index}].ownerRequired must be a boolean`);
        if (typeof band['tier'] !== 'string' || !band['tier'])
            throw new Error(`bands[${index}].tier is required`);
        return {
            tier: band['tier'],
            aboveMinor,
            approvers: band['approvers'],
            ownerRequired: band['ownerRequired'],
        };
    });
    if (bands[0].aboveMinor !== 0n)
        throw new Error('the first band must start above 0.00');
    for (let i = 1; i < bands.length; i++) {
        const lower = bands[i - 1];
        const upper = bands[i];
        if (upper.aboveMinor <= lower.aboveMinor)
            throw new Error(`band ${upper.tier} must start above ${lower.tier}`);
        if (upper.approvers < lower.approvers || (lower.ownerRequired && !upper.ownerRequired)) {
            throw new Error(`band ${upper.tier} may not relax ${lower.tier}`);
        }
    }
    const undeterminedTier = doc['undeterminedAmountTier'];
    if (undeterminedTier !== bands[bands.length - 1].tier) {
        throw new Error('undeterminedAmountTier must be the highest band');
    }
    return { policyId: String(doc['policyId']), ownerId: owner.trim(), bands, undeterminedTier };
}
function loadK777Policy(repoRoot) {
    return parseK777Policy(JSON.parse(node_fs_1.default.readFileSync(node_path_1.default.join(repoRoot, exports.K777_APPROVAL_POLICY_PATH), 'utf8')));
}
function k777Requirement(runbookId, parameters, policy) {
    if (exports.K777_OWNER_SIGNED_RUNBOOK_IDS.has(runbookId)) {
        return {
            policyId: policy.policyId, tier: 'OWNER_SIGNED', approvers: 1, ownerRequired: true,
            ownerId: policy.ownerId, checkerEnvelopeRequired: false, amount: null,
            reason: 'the multi-site go-live receipt is signed by the owner',
        };
    }
    if (!exports.K777_MONEY_RUNBOOK_IDS.has(runbookId))
        return null;
    const amount = typeof parameters['amount'] === 'string' ? parameters['amount'] : null;
    const minor = toMinor(parameters['amount']);
    let band;
    let reason;
    if (minor === null || minor <= 0n) {
        band = policy.bands[policy.bands.length - 1];
        reason = 'amount undetermined; highest band applies';
    }
    else {
        band = policy.bands[0];
        for (const candidate of policy.bands.slice(1)) {
            if (minor > candidate.aboveMinor)
                band = candidate;
        }
        reason = `amount ${amount} evaluated in tier ${band.tier}`;
    }
    return {
        policyId: policy.policyId,
        tier: band.tier,
        approvers: band.approvers,
        ownerRequired: band.ownerRequired,
        ownerId: policy.ownerId,
        checkerEnvelopeRequired: band.approvers > 0,
        amount,
        reason,
    };
}
function isHuman(authorityId, authorities) {
    return authorities.some((a) => a.authorityId === authorityId && a.automated === false);
}
/** Problems preventing ``approverIds`` ([maker, checker?]) from meeting ``requirement``. */
function k777ApproverProblems(requirement, approverIds, authorities) {
    const humans = [...new Set(approverIds.filter((id) => isHuman(id, authorities)))];
    const owner = requirement.ownerId;
    const problems = [];
    if (requirement.tier === 'OWNER_SIGNED') {
        if (approverIds[0] !== owner || !humans.includes(owner)) {
            problems.push(`envelope must be signed by the owner (${owner}) as a human authority`);
        }
        return problems;
    }
    if (requirement.approvers === 1) {
        if (!humans.includes(approverIds[1] ?? ''))
            problems.push('the checker must be a human authority');
        if (requirement.ownerRequired && !humans.includes(owner)) {
            problems.push(`the owner (${owner}) must approve as a human authority`);
        }
    }
    if (requirement.approvers === 2) {
        if (humans.length < 2)
            problems.push('two distinct human approvers are required');
        if (!humans.includes(owner))
            problems.push(`the owner (${owner}) must be one of the approvers`);
    }
    return problems;
}
/**
 * Verify envelopes for a K777 runbook and enforce its band. The band is checked
 * against the envelopes' declared authorities before any nonce is consumed, so an
 * insufficient approval set is refused without burning a valid envelope; the
 * signatures are then verified, which binds those declared identities.
 */
async function verifyK777Approval(input) {
    const { requirement } = input;
    const declared = [input.maker.authorityId, ...(input.checker ? [input.checker.authorityId] : [])];
    if (!requirement.checkerEnvelopeRequired || input.checker) {
        const problems = k777ApproverProblems(requirement, declared, input.authorities);
        if (problems.length) {
            return { allowed: false, reason: 'K777_APPROVAL_BAND_UNMET', detail: `${requirement.tier}: ${problems.join('; ')}` };
        }
    }
    if (requirement.checkerEnvelopeRequired) {
        return (0, dualApproval_1.verifyDualApproval)(input.maker, input.checker, input.authorities, input.nonceStore, input.context, input.receiptSigner);
    }
    return (0, approvalEnvelope_1.verifyApprovalEnvelope)(input.maker, input.authorities, input.nonceStore, input.context, input.receiptSigner);
}
//# sourceMappingURL=k777ApprovalBands.js.map