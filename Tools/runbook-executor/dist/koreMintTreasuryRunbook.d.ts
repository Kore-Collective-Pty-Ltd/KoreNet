/**
 * KORE Treasury MINT runbook — FAIL-CLOSED SCAFFOLD (DRAFT FOR HUMAN GOVERNANCE REVIEW).
 *
 * STATUS: NOT registered in the runbook executor. NOT wired to any mint backend.
 *         This module exists so a platform owner + compliance can REVIEW the gate
 *         logic before deciding whether to register a real KORE mint runbook.
 *
 * MACHINE LAW (enforced here, never bypassed):
 *   - Minting new KORE supply is the highest-scrutiny class of action (supply inflation,
 *     irreversible, insider-concentration risk). This scaffold VALIDATES every gate and
 *     THROWS fail-closed if any precondition is absent. It NEVER fabricates a mint and
 *     NEVER mints without an explicitly-injected, real MintAuthorityClient.
 *   - Requires the operator KoreID (SQGA actor identity). Missing KoreID => quarantine
 *     (koreid.policy.violation), never a silent mint.
 *   - Requires dual, distinct approvals (treasury authority + compliance).
 *   - Requires a cleared sanctions/AML screening reference for the beneficial owner.
 *   - Requires supply-cap headroom (exact integer base-unit arithmetic — never float).
 *   - The confirmation phrase + PNR preflight gate live in the executor (index.ts) and
 *     are a precondition to ever calling this module; this module adds the domain gates.
 *
 * All monetary quantities are EXACT integer base units (BigInt), never IEEE-754 float,
 * never rounded. Amounts are provided as decimal strings of whole base units.
 */
import type { TokenCredential } from '@azure/core-auth';
export declare const KORE_MINT_TREASURY_RUNBOOK_ID = "RB-KORE-TREASURY-MINT-001";
/** Custody model for the destination wallet. */
export type KoreWalletCustody = 'custodial' | 'self-custody' | 'mpc' | 'cold';
/** A single governance approval — a distinct KoreID plus a verifiable signature ref. */
export type KoreMintApproval = {
    approverKoreId: string;
    role: 'treasury-authority' | 'compliance';
    /** Key Vault reference to the signature material (never an inline secret). */
    signatureKeyVaultRef: string;
    signedAt: string;
};
export type KoreMintTreasuryParameters = {
    operationType?: unknown;
    asset?: unknown;
    /** Whole base units as a decimal string (e.g. "100000000000000000000000"). */
    amountBaseUnits?: unknown;
    destinationWalletType?: unknown;
    beneficialOwner?: unknown;
    /** SQGA actor identity — REQUIRED. Missing => fail-closed quarantine. */
    operatorKoreId?: unknown;
    /** >= 2 distinct approvals, must include treasury-authority AND compliance. */
    approvals?: unknown;
    /** Cleared sanctions/AML screening reference for the beneficial owner. */
    sanctionsScreenRef?: unknown;
    /** Current circulating supply in base units (decimal string). */
    circulatingSupplyBaseUnits?: unknown;
    /** Hard max supply cap in base units (decimal string). */
    maxSupplyBaseUnits?: unknown;
    /** Idempotency key — one mint only. */
    idempotencyKey?: unknown;
};
/**
 * Backend that performs the actual mint. This is NOT implemented in the scaffold.
 * A real implementation must be injected by whoever registers the runbook; if it is
 * absent the runbook throws MINT_BACKEND_NOT_WIRED (fail-closed — no fabricated mint).
 */
export interface KoreMintAuthorityClient {
    /**
     * Perform the on-ledger mint. MUST be idempotent on idempotencyKey, MUST anchor to
     * LICK + KoreChain, and MUST return the resulting on-ledger transaction reference.
     */
    mint(request: {
        asset: 'KORE';
        amountBaseUnits: bigint;
        destinationWalletType: KoreWalletCustody;
        beneficialOwner: string;
        idempotencyKey: string;
        correlationId: string;
    }): Promise<{
        txRef: string;
        lickSignatureId: string;
        koreChainAnchor: string;
        mintedAt: string;
    }>;
}
/** SQGA intent envelope written BEFORE the action is treated as authoritative. */
export type SqgaMintIntentEnvelope = {
    runbookId: typeof KORE_MINT_TREASURY_RUNBOOK_ID;
    correlationId: string;
    causationId: string;
    actorKoreId: string;
    target: {
        asset: 'KORE';
        amountBaseUnits: string;
        destinationWalletType: KoreWalletCustody;
        beneficialOwner: string;
    };
    parametersSha256: string;
    gateOutcome: {
        confirmationPhrasePresent: true;
        pnrPreflight: 'ARMED';
        killSwitchArmed: false;
        dualApprovalSatisfied: true;
        sanctionsCleared: true;
        supplyCapRespected: true;
        classification: 'arm';
    };
    createdAt: string;
};
export type KoreMintTreasuryResult = {
    status: 'MINTED';
    runbookId: typeof KORE_MINT_TREASURY_RUNBOOK_ID;
    correlationId: string;
    sqgaEnvelope: SqgaMintIntentEnvelope;
    amountBaseUnits: string;
    beneficialOwner: string;
    destinationWalletType: KoreWalletCustody;
    ledger: {
        txRef: string;
        lickSignatureId: string;
        koreChainAnchor: string;
        mintedAt: string;
    };
};
/** Typed, fail-closed error carrying the governance reason that closed the gate. */
export declare class KoreMintGovernanceError extends Error {
    readonly code: string;
    constructor(code: string, message: string);
}
/**
 * Validate every domain gate and, ONLY if a real mint backend is injected, perform the
 * mint. This scaffold is intentionally unregistered and backend-less: called as-is it
 * throws MINT_BACKEND_NOT_WIRED after all validation passes — it never fabricates a mint.
 */
export declare function executeKoreMintTreasuryRunbook(args: {
    parameters: KoreMintTreasuryParameters;
    correlationId: string;
    causationId?: string;
    /** Azure credential for SQGA/LICK/Key Vault access (Workload Identity in-cluster). */
    credential: TokenCredential;
    /** Real mint backend. If omitted, the runbook fails closed (no fabricated mint). */
    mintClient?: KoreMintAuthorityClient;
}): Promise<KoreMintTreasuryResult>;
//# sourceMappingURL=koreMintTreasuryRunbook.d.ts.map