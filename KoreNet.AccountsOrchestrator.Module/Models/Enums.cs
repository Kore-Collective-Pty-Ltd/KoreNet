namespace KoreNet.AccountsOrchestrator.Module.Models;

public enum AccountState
{
    DRAFT,
    AWAITING_BANK_ISSUANCE,
    VERIFIED,
    ACTIVE_CUSTOMER_FACING
}

public enum FacilityState
{
    FACILITY_REQUESTED,
    COURTESY_COMMITMENT_PENDING,
    FACILITY_VERIFIED
}

public enum CourtesyDepositState
{
    COMMITMENT_DECLARED,
    COMMITMENT_ACCEPTED_BY_BANK,
    FUNDED
}

public enum KycStatus
{
    KYC_PENDING,
    KYC_COMPLETE,
    KYC_REFERENCE_LOADED
}

public enum BankCaseState
{
    DRAFT,
    PENDING,
    AWAITING_BANK_ISSUANCE,
    CAPABILITY_PROOF_IN_PROGRESS,
    CAPABILITY_PROOF_COMPLETE,
    PROFILE_LINK_IN_PROGRESS,
    PROFILE_LINK_COMPLETE,
    ACCOUNT_PLAN_IN_PROGRESS,
    ACCOUNT_PLAN_COMPLETE,
    PACK_GENERATION_IN_PROGRESS,
    PACK_READY_FOR_SIGNATURE,
    AWAITING_HUMAN_ACK,
    SUBMISSION_IN_PROGRESS,
    SUBMITTED,
    AWAITING_BANK_CONFIRMATION,
    BANK_CONFIRMATION_RECEIVED,
    CUSTOMER_FACING_VERIFICATION_IN_PROGRESS,
    VERIFIED,
    COURTESY_COMMITMENT_IN_PROGRESS,
    COURTESY_COMMITMENT_COMPLETE,
    FACILITY_REQUEST_IN_PROGRESS,
    FACILITY_REQUEST_COMPLETE,
    LIQUIDITY_POOL_SETUP_IN_PROGRESS,
    LIQUIDITY_POOL_SETUP_COMPLETE,
    LEDGER_SYNC_IN_PROGRESS,
    LEDGER_SYNC_COMPLETE,
    RECONCILED,
    BROADCAST_IN_PROGRESS,
    BROADCAST_COMPLETE,
    ANCHORING_IN_PROGRESS,
    ANCHORED,
    COMPLETED,
    MANUAL_ONLY,
    PERMISSION_INSUFFICIENT,
    KYC_PENDING_HOLD,
    ERROR,
    HOLD
}

public enum BankCasePhase
{
    Phase0_CapabilityProof,
    Phase1_ProfileLink,
    Phase2_AccountPlan,
    Phase3_PackGeneration,
    Phase4_LickHumanAck,
    Phase5_Submission,
    Phase6_BankConfirmationIngest,
    Phase7_CustomerFacingVerification,
    Phase8_CourtesyDepositCommitments,
    Phase9_CreditFacilities,
    Phase10_LiquidityPools,
    Phase11_LedgerSyncMergeReconcileBroadcast,
    Phase12_KoreChainAnchoring
}

public enum SubmissionChannel
{
    API,
    Portal,
    RMEmail,
    SwiftRMA
}

public enum EvidenceSourceType
{
    OpenAPI_Response,
    MT940,
    MT950,
    ISO20022_CAMT_053,
    ISO20022_CAMT_054,
    BankPortalExport,
    OfficialConfirmation
}

public enum UVEventType
{
    BANKCASE_STARTED,
    CAPABILITY_PROOF_COMPLETE,
    PROFILE_LINK_COMPLETE,
    PACK_READY_FOR_SIGNATURE,
    AWAITING_HUMAN_ACK,
    SUBMITTED,
    AWAITING_BANK_CONFIRMATION,
    VERIFIED,
    RECONCILED,
    BROADCAST_COMPLETE,
    ANCHORED,
    DELTA_APPLIED,
    ERROR_OCCURRED,
    MANUAL_INTERVENTION_REQUIRED
}

public enum DeltaType
{
    KYC_STATUS_UPDATE,
    ADD_BANK,
    REMOVE_BANK,
    SIGNATORY_ADD,
    SIGNATORY_REMOVE,
    BENEFICIARY_ADD,
    BENEFICIARY_REMOVE,
    MANDATE_SCOPE_UPDATE,
    CONNECTOR_CREDENTIAL_ROTATION,
    EVIDENCE_INGESTED,
    RESUBMIT_CASE,
    CAPABILITY_RESTRICT,
    SET_MANUAL_ONLY
}

public enum AccountType
{
    Treasury,
    Custodial,
    Omnibus,
    Settlement,
    Clearing,
    Correspondent,
    Nostro,
    Vostro
}

public enum LiquidityPoolType
{
    Infinity,
    Omega,
    Treasury,
    Vault
}

public enum QuorumMode
{
    Dual,
    AnyTwoWithAnchor
}
