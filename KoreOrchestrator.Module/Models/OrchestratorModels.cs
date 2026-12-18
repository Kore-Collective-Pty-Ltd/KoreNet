using System.Text.Json.Serialization;

namespace KoreOrchestrator.Module.Models;

public enum AccessLevel
{
    Basic = 0,
    Professional = 1,
    Enterprise = 2,
    WorldExpert = 3,
    Military = 4,
    Omniversal = 5
}

public enum PersonaType
{
    Benjii,
    AI,
    SniffSniff,
    MASS,
    Sentinel,
    Hummingbird,
    
    KoreDoctor,
    KoreOracle,
    KorePulse,
    KoreRouter,
    KoreValues,
    KoreGuard,
    KoreSettlement,
    KoreBridge,
    KoreNation,
    KoreHQ,
    OneKore,
    Supersonic,
    KoreID,
    KoreIdentity,
    KorePayX,
    KorePay,
    KoreLedger,
    KoreNow,
    KoreTunnel,
    KoreMesh,
    KoreVaultDAO,
    
    ULL,
    UniversalSettlement,
    UniversalVisibility,
    KIP,
    UPayGateway,
    UFR,
    UPR,
    
    Quest,
    Vale,
    SaharaSands,
    GetBack,
    AfriCommodityNexus,
    RRR,
    Stablecoins,
    
    Symbolic,
    Passport,
    KoreUp,
    Morrison,
    
    CBDCBridge,
    ValeLiquidityBridge,
    QuantumBridge,
    BarclaysSupernode,
    CrossChainBridge,
    AtomicSwap,
    
    OpenBanking,
    QuantumSecurity,
    Watchdog,
    ApiKoreMesh,
    GlobalMesh,
    QuantumHandshake
}

public class OrchestrationRequest
{
    public string RequestId { get; set; } = $"REQ-{DateTime.UtcNow:yyyyMMddHHmmssfff}";
    public string UserId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string? KoreId { get; set; }
    public string? PersonaType { get; set; }
    public AccessLevel Level { get; set; } = AccessLevel.Basic;
    public List<PersonaType> RequiredPersonas { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
    
    public bool EnableCrossLevelIntegration { get; set; } = true;
    public bool EnableCrossModuleIntegration { get; set; } = true;
    public bool EnableBlockchainIntegration { get; set; } = true;
    public bool EnableAIIntegration { get; set; } = true;
    public bool EnableAIEnhancements { get; set; } = true;
    public bool EnableNVIDIAAcceleration { get; set; } = false;
    
    public bool EnableKorePulseIntegration { get; set; } = false;
    public bool EnableKoreIDIntegration { get; set; } = false;
    public bool EnablePassportIntegration { get; set; } = false;
    public bool EnableSymbolicIntegration { get; set; } = false;
    public bool EnableKoreNowIntegration { get; set; } = false;
    public bool EnableKoreRouterIntegration { get; set; } = false;
    
    public string? EscrowContractAddress { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class OrchestrationResponse
{
    public string RequestId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, object> Results { get; set; } = new();
    public List<PersonaResponse> PersonaResponses { get; set; } = new();
    public BlockchainTransactionResult? BlockchainTransaction { get; set; }
    public EscrowResult? EscrowResult { get; set; }
    public List<CrossLevelIntegration> CrossLevelIntegrations { get; set; } = new();
    public AIEnhancementResult? AIEnhancement { get; set; }
    public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
    public TimeSpan ProcessingTime { get; set; }
}

public class PersonaResponse
{
    public PersonaType Persona { get; set; }
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, object> Data { get; set; } = new();
    public TimeSpan ProcessingTime { get; set; }
}

public class PersonaCoverageReport
{
    public int TotalPersonas { get; set; }
    public int ImplementedHandlers { get; set; }
    public int ConfiguredEndpoints { get; set; }
    public List<string> MissingImplementations { get; set; } = new();
    public List<string> MissingEndpointMappings { get; set; } = new();
    public bool IsFullyImplemented => MissingImplementations.Count == 0;
    public bool IsFullyMapped => MissingEndpointMappings.Count == 0;
}

public class BlockchainTransactionResult
{
    public long Timestamp { get; set; } = 0;

    public string TransactionHash { get; set; } = string.Empty;
    public string Network { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public bool Confirmed { get; set; }
    public int Confirmations { get; set; }
    public decimal GasUsed { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class EscrowResult
{
    public string EscrowId { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public List<string> Parties { get; set; } = new();
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ReleasedAt { get; set; }
    public Dictionary<string, string> Conditions { get; set; } = new();
}

public class CrossLevelIntegration
{
    public AccessLevel SourceLevel { get; set; }
    public AccessLevel TargetLevel { get; set; }
    public string IntegrationType { get; set; } = string.Empty;
    public bool Success { get; set; }
    public Dictionary<string, object> Data { get; set; } = new();
    public List<string> Capabilities { get; set; } = new();
}

public class AIEnhancementResult
{
    public bool Success { get; set; } = false;
    public string Message { get; set; } = "";
    public Dictionary<string, object> EnhancedData { get; set; } = new();

    public string Model { get; set; } = string.Empty;
    public string Provider { get; set; } = string.Empty;
    public bool NVIDIAAccelerated { get; set; }
    public Dictionary<string, object> Predictions { get; set; } = new();
    public Dictionary<string, double> Confidences { get; set; } = new();
    public List<string> Insights { get; set; } = new();
    public TimeSpan InferenceTime { get; set; }
}

public class MonitoringMetrics
{
    public double AverageLatencyMs { get; set; } = 0;
    public int ErrorCount { get; set; } = 0;
    public int RequestCount { get; set; } = 0;
    public string Status { get; set; } = "";

    public string ServiceName { get; set; } = string.Empty;
    public Dictionary<string, double> Metrics { get; set; } = new();
    public string Health { get; set; } = "Healthy";
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public List<string> Alerts { get; set; } = new();
}

public class ValidationResult
{
    public bool IsValid { get; set; }
    public List<string> Errors { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
    public Dictionary<string, object> ValidationData { get; set; } = new();
}

public class OrchestratorCapability
{
    public string Name { get; set; } = string.Empty;
    public AccessLevel RequiredLevel { get; set; }
    public List<PersonaType> RequiredPersonas { get; set; } = new();
    public bool Enabled { get; set; } = true;
    public string Description { get; set; } = string.Empty;
}

public class CrossModuleIntegration
{
    public string SourceModule { get; set; } = string.Empty;
    public string TargetModule { get; set; } = string.Empty;
    public string IntegrationType { get; set; } = string.Empty;
    public bool Bidirectional { get; set; }
    public Dictionary<string, string> Configuration { get; set; } = new();
}

public class ExtensionConfig
{
    public string Name { get; set; } = string.Empty;
    public string Version { get; set; } = string.Empty;
    public bool Enabled { get; set; }
    public Dictionary<string, object> Settings { get; set; } = new();
    public List<string> Dependencies { get; set; } = new();
}
