namespace InspectorGadget.Module.Models;

public class SentinelStatusRequest
{
    public string[] Modules { get; set; } = Array.Empty<string>();
    public bool IncludeAIMetrics { get; set; } = true;
    public bool IncludeModelRouter { get; set; } = true;
}

public class SentinelStatusResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string KoreAIStatus { get; set; } = string.Empty;
    public string ModelRouterStatus { get; set; } = string.Empty;
    public string SoraStatus { get; set; } = string.Empty;
    public string DalleStatus { get; set; } = string.Empty;
    public List<SentinelModuleHealth> ModuleHealth { get; set; } = new();
    public SentinelAIMetrics? AIMetrics { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class SentinelModuleHealth
{
    public string ModuleName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double Latency { get; set; }
    public string Version { get; set; } = "7.7.7";
}

public class SentinelAIMetrics
{
    public int ActiveModels { get; set; }
    public double InferenceLatencyMs { get; set; }
    public long TotalRequests { get; set; }
    public double SuccessRate { get; set; }
    public string[] AvailableModels { get; set; } = Array.Empty<string>();
}

public class KoreMeshStatusRequest
{
    public string[] NodeIds { get; set; } = Array.Empty<string>();
    public bool IncludeTopology { get; set; } = true;
    public bool IncludeLiquidity { get; set; } = true;
}

public class KoreMeshStatusResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string MeshStatus { get; set; } = string.Empty;
    public int TotalNodes { get; set; }
    public int ActiveNodes { get; set; }
    public List<MeshNode> Nodes { get; set; } = new();
    public MeshTopology? Topology { get; set; }
    public MeshLiquidity? Liquidity { get; set; }
    public string InvestecHubStatus { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class MeshNode
{
    public string NodeId { get; set; } = string.Empty;
    public string Region { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public double Latency { get; set; }
    public string[] ConnectedPeers { get; set; } = Array.Empty<string>();
}

public class MeshTopology
{
    public int TotalConnections { get; set; }
    public string TopologyType { get; set; } = string.Empty;
    public double MeshDensity { get; set; }
    public string[] PrimaryNodes { get; set; } = Array.Empty<string>();
    public string[] SecondaryNodes { get; set; } = Array.Empty<string>();
}

public class MeshLiquidity
{
    public Dictionary<string, double> Balances { get; set; } = new();
    public string[] ActivePairings { get; set; } = Array.Empty<string>();
    public string VAELEBridgeStatus { get; set; } = string.Empty;
    public double TotalLiquidityUSD { get; set; }
}

public class QuantumSatelliteMeshRequest
{
    public string[] SatelliteIds { get; set; } = Array.Empty<string>();
    public bool IncludeOrbitalData { get; set; } = true;
    public bool IncludeQuantumChannels { get; set; } = true;
    public string EncryptionMode { get; set; } = "QKD";
}

public class QuantumSatelliteMeshResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string MeshStatus { get; set; } = string.Empty;
    public int ActiveSatellites { get; set; }
    public int TotalSatellites { get; set; }
    public List<SatelliteNode> Satellites { get; set; } = new();
    public QuantumChannelStatus? QuantumChannels { get; set; }
    public string EncryptionStatus { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class SatelliteNode
{
    public string SatelliteId { get; set; } = string.Empty;
    public string Orbit { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double Altitude { get; set; }
    public double LatencyMs { get; set; }
    public string[] CoverageRegions { get; set; } = Array.Empty<string>();
    public string QuantumKeyStatus { get; set; } = string.Empty;
}

public class QuantumChannelStatus
{
    public int ActiveChannels { get; set; }
    public string QKDProtocol { get; set; } = string.Empty;
    public double KeyRate { get; set; }
    public double QBER { get; set; }
    public string EntanglementStatus { get; set; } = string.Empty;
}

public class MASSStatusRequest
{
    public string[] Targets { get; set; } = Array.Empty<string>();
    public string OperationMode { get; set; } = "surveillance";
    public bool IncludeAnalytics { get; set; } = true;
}

public class MASSStatusResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string OperationMode { get; set; } = string.Empty;
    public int ActiveStreams { get; set; }
    public List<MASSStream> Streams { get; set; } = new();
    public MASSAnalytics? Analytics { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class MASSStream
{
    public string StreamId { get; set; } = string.Empty;
    public string Target { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string DataType { get; set; } = string.Empty;
    public double ThroughputMbps { get; set; }
    public DateTime StartedAt { get; set; }
}

public class MASSAnalytics
{
    public long TotalDataProcessed { get; set; }
    public int AlertsGenerated { get; set; }
    public int PatternsDetected { get; set; }
    public double AnomalyScore { get; set; }
    public string[] DetectedPatterns { get; set; } = Array.Empty<string>();
}

public class BenhiiStatusRequest
{
    public string Command { get; set; } = "status";
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class BenhiiStatusResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string EngineStatus { get; set; } = string.Empty;
    public int ActiveProcesses { get; set; }
    public List<BenhiiProcess> Processes { get; set; } = new();
    public Dictionary<string, string> Capabilities { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class BenhiiProcess
{
    public string ProcessId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double Progress { get; set; }
    public string Priority { get; set; } = string.Empty;
}

public class AdmiralTogoRequest
{
    public string Mission { get; set; } = string.Empty;
    public string[] FleetUnits { get; set; } = Array.Empty<string>();
    public string Strategy { get; set; } = "standard";
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class AdmiralTogoResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string MissionStatus { get; set; } = string.Empty;
    public List<FleetUnit> Fleet { get; set; } = new();
    public string StrategyAnalysis { get; set; } = string.Empty;
    public Dictionary<string, string> IntelligenceReport { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class FleetUnit
{
    public string UnitId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Assignment { get; set; } = string.Empty;
    public double ReadinessScore { get; set; }
}

public class CaptainBentonRequest
{
    public string Operation { get; set; } = string.Empty;
    public string[] Targets { get; set; } = Array.Empty<string>();
    public string TacticalMode { get; set; } = "recon";
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class CaptainBentonResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string OperationalStatus { get; set; } = string.Empty;
    public List<TacticalUnit> Units { get; set; } = new();
    public string ReconReport { get; set; } = string.Empty;
    public Dictionary<string, string> FieldIntelligence { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class TacticalUnit
{
    public string UnitId { get; set; } = string.Empty;
    public string Callsign { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Position { get; set; } = string.Empty;
    public double EffectivenessScore { get; set; }
}

public class KingKongRequest
{
    public string Command { get; set; } = string.Empty;
    public string[] Domains { get; set; } = Array.Empty<string>();
    public string PowerLevel { get; set; } = "maximum";
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class KingKongResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string PowerStatus { get; set; } = string.Empty;
    public int ActiveDomains { get; set; }
    public List<KingKongDomain> Domains { get; set; } = new();
    public Dictionary<string, string> SystemMetrics { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class KingKongDomain
{
    public string DomainId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double PowerLevel { get; set; }
    public string[] Capabilities { get; set; } = Array.Empty<string>();
}

public class GeneralBenjiiRequest
{
    public string Directive { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
    public string[] Divisions { get; set; } = Array.Empty<string>();
    public string CommandLevel { get; set; } = "strategic";
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public sealed record BenjiiComponentResponse(string Name, string State,
    System.Text.Json.JsonElement? Evidence, string Source);

public sealed record BenjiiIntegrationStatusResponse(string CorrelationId, string State,
    IReadOnlyList<BenjiiComponentResponse> Components, string TeamsRoundTripState, DateTimeOffset ObservedAt);

public class GeneralBenjiiResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string CommandStatus { get; set; } = string.Empty;
    public List<Division> Divisions { get; set; } = new();
    public string StrategicAssessment { get; set; } = string.Empty;
    public Dictionary<string, string> CommandReport { get; set; } = new();
    public double? OverallReadiness { get; set; }
    public System.Text.Json.JsonElement? PlanEvidence { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class Division
{
    public string DivisionId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Commander { get; set; } = string.Empty;
    public double ReadinessScore { get; set; }
    public int PersonnelCount { get; set; }
    public string[] ActiveOperations { get; set; } = Array.Empty<string>();
}

public class HachikoRequest
{
    public string Command { get; set; } = "status";
    public string[] WatchTargets { get; set; } = Array.Empty<string>();
    public string LoyaltyMode { get; set; } = "guardian";
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class HachikoResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string GuardianStatus { get; set; } = string.Empty;
    public int ActiveWatchers { get; set; }
    public List<HachikoWatcher> Watchers { get; set; } = new();
    public HachikoSentinel? SentinelIntegration { get; set; }
    public Dictionary<string, string> LoyaltyMetrics { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class HachikoWatcher
{
    public string WatcherId { get; set; } = string.Empty;
    public string Target { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Mode { get; set; } = string.Empty;
    public double UptimeHours { get; set; }
    public int AlertsTriggered { get; set; }
}

public class HachikoSentinel
{
    public bool Connected { get; set; }
    public string SentinelNodeId { get; set; } = string.Empty;
    public double SyncLatencyMs { get; set; }
    public string LastSyncStatus { get; set; } = string.Empty;
}
