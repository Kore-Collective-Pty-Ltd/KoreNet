namespace KoreNet.VisibilityEngine.SA.Core.Enums;

/// <summary>
/// APO (Account Payable/Ordered) pipeline state machine.
/// A settlement instruction advances strictly forward through these states;
/// once in a terminal state (SPENDABLE/BLOCKED/FAILED) it cannot regress.
/// Funds must NEVER be marked as AVAILABLE or SPENDABLE until PASA rails
/// have physically crossed the node desk.
/// </summary>
public enum ApoState
{
    VISIBLE = 0,     // rail instruction recorded, not yet cleared
    DEPENDABLE = 1,  // rail acknowledged receipt (ACSP or PASA ACK)
    AVAILABLE = 2,   // rail reported clearance, awaiting PASA node-desk crossing
    SPENDABLE = 3,   // PASA node desk crossed — funds usable
    BLOCKED = 4,     // compliance/ops/treasury intervention required (non-terminal)
    FAILED = 5       // rail rejected or timed out (terminal)
}

public enum TransitionErrorCode
{
    InvalidStateTransition = 0,
    MissingPrerequisite = 1,
    StuckInState = 2,
    ConcurrentModification = 3,
    TimeoutExceeded = 4,
    PolicyViolation = 5,
    NodeDeskNotCrossed = 6,
    PasaRailUnavailable = 7,
    LickSignatureMismatch = 8
}

public enum BlockerClassification
{
    ValidComplianceHold = 0,
    GlSuspense = 1,
    BankReturn = 2,
    ValueDateWindow = 3,
    ChannelSyncFailure = 4,
    TreasuryLimit = 5,
    PostingDelayBank = 6,
    DataIntegrityError = 7,
    NodeDeskPending = 8,
    NodeDeskRejected = 9
}

public enum SettlementRail
{
    SARB_RTGS_SAMOS = 0,
    PASA_UNIVERSAL = 1
}
