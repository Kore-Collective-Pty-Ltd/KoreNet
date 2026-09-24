namespace KoreNet.PostGenesisVerification.Core.Enums;

/// <summary>
/// Overall verification run status.
/// </summary>
public enum VerificationRunStatus
{
    NotStarted = 0,
    InProgress = 1,
    CompletedSuccess = 2,
    CompletedWithWarnings = 3,
    CompletedWithFailures = 4,
    Failed = 5
}

/// <summary>
/// Individual verification section status.
/// </summary>
public enum VerificationSectionStatus
{
    Pending = 0,
    InProgress = 1,
    Passed = 2,
    PassedWithWarnings = 3,
    Failed = 4,
    Skipped = 5
}

/// <summary>
/// Verification sections (1-18).
/// </summary>
public enum VerificationSection
{
    GenesisExecutionValidation = 1,
    GlobalLedgerMergeVerification = 2,
    GlobalLedgerSyncVerification = 3,
    TreasurySystemVerification = 4,
    VaultHydrationVerification = 5,
    CorridorActivationVerification = 6,
    AccountStructureVerification = 7,
    SignatoryAuthorityVerification = 8,
    PaymentReconciliationVerification = 9,
    LedgerIntegrityScan = 10,
    PostgreSqlHealthVerification = 11,
    AzureManagedServicesVerification = 12,
    ApiHealthVerification = 13,
    WorkerSystemVerification = 14,
    ObservabilityVerification = 15,
    GlobalTopologyVerification = 16,
    FinalStatusCalculation = 17,
    FinalOutputReport = 18
}

/// <summary>
/// Individual check result within a verification section.
/// </summary>
public enum CheckResult
{
    Pass = 0,
    Warning = 1,
    Fail = 2,
    NotApplicable = 3
}

/// <summary>
/// Final system state after verification.
/// </summary>
public enum FinalVerificationState
{
    GenesisSuccessful = 0,
    GenesisSuccessfulWithWarnings = 1,
    GenesisPartialSuccess = 2,
    GenesisFailed = 3
}

/// <summary>
/// Severity for verification findings.
/// </summary>
public enum FindingSeverity
{
    Info = 0,
    Low = 1,
    Medium = 2,
    High = 3,
    Critical = 4
}
