namespace KoreNet.AccountsOrchestrator.Module.Models;

public class OrchestratorConfig
{
    public string BaselineVersion { get; set; } = "1.4.1";
    public int MaxParallelBankConnections { get; set; } = 20;
    public int WorkerHeartbeatSeconds { get; set; } = 15;
    public int OAuthTimeoutSeconds { get; set; } = 30;
    public int RetryMaxAttempts { get; set; } = 6;
    public int RetryBaseDelayMs { get; set; } = 500;
    public int RetryMaxDelayMs { get; set; } = 30000;
    public bool BackoffJitter { get; set; } = true;
    
    public bool FailClosedNoEvidence { get; set; } = true;
    public bool ProhibitFabrication { get; set; } = true;
    public bool ProhibitPlaceholderAccountNumbers { get; set; } = true;
    public bool AllowOnlyStateFlagsForPending { get; set; } = true;
    
    public bool RequireHumanAckForSubmission { get; set; } = true;
    public bool RequireHumanAckForBeneficiaryChanges { get; set; } = true;
    public bool RequireHumanAckForMandateChanges { get; set; } = true;
    public bool RequireHumanAckForFacilityRequests { get; set; } = true;
    
    public string UVEventTopic { get; set; } = "korenet.uv.events";
    public string AuditTopic { get; set; } = "korenet.audit.events";
    
    public bool LedgerSyncEnabled { get; set; } = true;
    public bool BroadcastULLEnabled { get; set; } = true;
    public bool BroadcastUBLEnabled { get; set; } = true;
    public bool BroadcastUALEnabled { get; set; } = true;
    public bool KoreChainAnchorEnabled { get; set; } = true;
}

public class EvidenceIngestionPolicy
{
    public List<EvidenceSourceType> AcceptedSources { get; set; } = new()
    {
        EvidenceSourceType.OpenAPI_Response,
        EvidenceSourceType.MT940,
        EvidenceSourceType.MT950,
        EvidenceSourceType.ISO20022_CAMT_053,
        EvidenceSourceType.ISO20022_CAMT_054,
        EvidenceSourceType.BankPortalExport,
        EvidenceSourceType.OfficialConfirmation
    };
    
    public VerificationPolicy Verification { get; set; } = new();
    public ExtractionPolicy Extraction { get; set; } = new();
}

public class VerificationPolicy
{
    public bool RequireHash { get; set; } = true;
    public bool RequireProvenance { get; set; } = true;
    public bool RejectIfUnparseable { get; set; } = true;
    public bool RejectIfMissingIdentifiers { get; set; } = true;
}

public class ExtractionPolicy
{
    public bool AccountIdentifiersRequired { get; set; } = true;
    public bool FacilityIdentifiersRequiredForCreditActivation { get; set; } = true;
    public bool BeneficiaryIdentifiersRequiredForBeneficiaryRegistry { get; set; } = true;
}

public class LiquidityPoolsPolicy
{
    public List<LiquidityPoolDefinition> Pools { get; set; } = new()
    {
        new() { Name = "Infinity Pool", Type = LiquidityPoolType.Infinity },
        new() { Name = "Omega Pool", Type = LiquidityPoolType.Omega },
        new() { Name = "Treasury Pool", Type = LiquidityPoolType.Treasury },
        new() { Name = "Vault Pool", Type = LiquidityPoolType.Vault }
    };
    
    public LiquidityPoolRules Rules { get; set; } = new();
}

public class LiquidityPoolDefinition
{
    public string Name { get; set; } = string.Empty;
    public LiquidityPoolType Type { get; set; }
}

public class LiquidityPoolRules
{
    public bool VerifiedAccountsOnly { get; set; } = true;
    public bool VerifiedBalancesOnly { get; set; } = true;
    public bool VerifiedFacilitiesOnly { get; set; } = true;
    public bool ProhibitPendingRecords { get; set; } = true;
    public bool ProhibitCommitmentsAsCash { get; set; } = true;
}

public class BroadcastConfig
{
    public string FabricEndpoint { get; set; } = string.Empty;
    public BroadcastTargets BroadcastTargets { get; set; } = new();
    public BroadcastGating Gating { get; set; } = new();
}

public class BroadcastTargets
{
    public bool ULL { get; set; } = true;
    public bool UBL { get; set; } = true;
    public bool UAL { get; set; } = true;
    public bool KoreLedger { get; set; } = true;
    public bool CoreLedger { get; set; } = true;
}

public class BroadcastGating
{
    public bool RequireActiveCustomerFacing { get; set; } = true;
    public bool RequireReconciledStatementEvidence { get; set; } = true;
    public bool RequireLickSignedPackForMandates { get; set; } = true;
}

public class KoreChainAnchorConfig
{
    public bool Enabled { get; set; } = true;
    public bool AnchorOnlyVerified { get; set; } = true;
    public List<BankCaseState> ProhibitedStates { get; set; } = new()
    {
        BankCaseState.PENDING,
        BankCaseState.AWAITING_BANK_ISSUANCE,
        BankCaseState.KYC_PENDING_HOLD,
        BankCaseState.AWAITING_HUMAN_ACK,
        BankCaseState.ERROR,
        BankCaseState.HOLD
    };
}

public class WorkerPoolConfig
{
    public int MaxWorkers { get; set; } = 20;
    public int HeartbeatIntervalSeconds { get; set; } = 15;
    public int IdleTimeoutSeconds { get; set; } = 300;
    public int MaxRetries { get; set; } = 3;
    public bool UseExponentialBackoff { get; set; } = true;
    public bool UseJitter { get; set; } = true;
}

public enum OrchestratorMode
{
    Discover,
    Plan,
    Generate,
    Submit,
    Resume,
    Full
}

public class OrchestratorStatus
{
    public int TotalBankCases { get; set; }
    public int CompletedCases { get; set; }
    public int PendingCases { get; set; }
    public int InProgressCases { get; set; }
    public int OnHoldCases { get; set; }
    public int ErrorCases { get; set; }
    public Orchestrator.WorkerPoolStatus? WorkerPoolStatus { get; set; }
    public Dictionary<string, int> CasesByPhase { get; set; } = new();
    public Dictionary<string, int> CasesByState { get; set; } = new();
    public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
}

public class BankCaseStatusSummary
{
    public string BankCaseId { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public BankCaseState State { get; set; }
    public BankCasePhase CurrentPhase { get; set; }
    public string? HoldReason { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime LastUpdated { get; set; }
}
