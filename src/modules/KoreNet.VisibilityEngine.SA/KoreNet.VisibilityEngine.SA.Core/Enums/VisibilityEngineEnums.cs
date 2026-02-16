namespace KoreNet.VisibilityEngine.SA.Core.Enums;

public enum TransitionErrorCode
{
    InvalidStateTransition = 0,
    MissingPrerequisite = 1,
    StuckInState = 2,
    ConcurrentModification = 3,
    TimeoutExceeded = 4,
    PolicyViolation = 5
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
    DataIntegrityError = 7
}
