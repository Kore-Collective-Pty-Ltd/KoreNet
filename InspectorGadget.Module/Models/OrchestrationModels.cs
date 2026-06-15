namespace InspectorGadget.Module.Models;

public class OrchestrationStatusResult
{
    public bool Success { get; set; }
    public string OrchestrationId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public List<ModuleIntegrationStatus> ModuleStatuses { get; set; } = new();
    public List<BlockchainIntegrationStatus> BlockchainStatuses { get; set; } = new();
    public SettlementRailStatus SettlementRails { get; set; } = new();
    public EscrowStatus Escrow { get; set; } = new();
    public string OverallState { get; set; } = string.Empty;
}

public class ModuleIntegrationStatus
{
    public string ModuleName { get; set; } = string.Empty;
    public string Endpoint { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double LatencyMs { get; set; }
    public DateTime LastChecked { get; set; } = DateTime.UtcNow;
    public bool Healthy { get; set; }
    public string Version { get; set; } = string.Empty;
}

public class BlockchainIntegrationStatus
{
    public string Chain { get; set; } = string.Empty;
    public string Protocol { get; set; } = string.Empty;
    public bool Connected { get; set; }
    public long LatestBlock { get; set; }
    public double SettlementTimeMs { get; set; }
    public string BridgeStatus { get; set; } = string.Empty;
}

public class SettlementRailStatus
{
    public RailStatus SWIFT { get; set; } = new();
    public RailStatus SEPA { get; set; } = new();
    public RailStatus FEDWIRE { get; set; } = new();
    public RailStatus CHAPS { get; set; } = new();
    public RailStatus RTP { get; set; } = new();
}

public class RailStatus
{
    public bool Active { get; set; }
    public string Status { get; set; } = string.Empty;
    public double LatencyMs { get; set; }
    public int PendingSettlements { get; set; }
    public DateTime LastTransaction { get; set; } = DateTime.UtcNow;
}

public class EscrowStatus
{
    public int ActiveContracts { get; set; }
    public int PendingReleases { get; set; }
    public double TotalLockedValueUSD { get; set; }
    public string SmartContractState { get; set; } = string.Empty;
    public bool Healthy { get; set; }
}

public class OrchestrationExecuteRequest
{
    public string OperationType { get; set; } = string.Empty;
    public string TargetModule { get; set; } = string.Empty;
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class OrchestrationExecuteResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public Dictionary<string, string> ResultData { get; set; } = new();
}

public class CrossIntegrationValidationResult
{
    public bool Success { get; set; }
    public string ValidationId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public List<ValidationCheckResult> Checks { get; set; } = new();
    public int TotalChecks { get; set; }
    public int PassedChecks { get; set; }
    public int FailedChecks { get; set; }
    public string OverallStatus { get; set; } = string.Empty;
}

public class ValidationCheckResult
{
    public string CheckName { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public string Message { get; set; } = string.Empty;
    public double DurationMs { get; set; }
}
