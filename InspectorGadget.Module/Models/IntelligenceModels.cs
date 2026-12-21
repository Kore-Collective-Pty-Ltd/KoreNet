namespace InspectorGadget.Module.Models;

public class IntelligenceOperationResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, string> Data { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class SS7OperationRequest
{
    public string TargetNetwork { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public string GTCodeLevel { get; set; } = "Level0";
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class GeolocationResult
{
    public bool Success { get; set; }
    public double Latitude { get; set; }
    public double Longitude { get; set; }
    public double AccuracyMeters { get; set; }
    public string LocationDescription { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public List<string> BaseStations { get; set; } = new();
    public string Message { get; set; } = string.Empty;
}

public class CellularTrackingRequest
{
    public string PhoneNumber { get; set; } = string.Empty;
    public string? IdentityNumber { get; set; }
    public string TrackingMethod { get; set; } = "Triangulation";
    public bool RealTime { get; set; } = true;
}

public class OSINTProfileResult
{
    public bool Success { get; set; }
    public string ProfileId { get; set; } = string.Empty;
    public Dictionary<string, string> ProfileData { get; set; } = new();
    public List<string> RiskIndicators { get; set; } = new();
    public double RiskScore { get; set; }
    public string BehavioralAnalysis { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
}

public class OSINTRequest
{
    public string TargetIdentifier { get; set; } = string.Empty;
    public string[] Sources { get; set; } = Array.Empty<string>();
    public int AnalysisDepth { get; set; } = 7;
    public bool IncludeSocialMedia { get; set; } = true;
    public bool IncludeFinancial { get; set; } = true;
}

public class BlockchainTrackingResult
{
    public bool Success { get; set; }
    public string TransactionId { get; set; } = string.Empty;
    public List<TransactionNode> TransactionGraph { get; set; } = new();
    public List<string> RelatedWallets { get; set; } = new();
    public double TotalValueUSD { get; set; }
    public bool MixingDetected { get; set; }
    public List<string> RiskFlags { get; set; } = new();
    public string Message { get; set; } = string.Empty;
}

public class BlockchainTrackingRequest
{
    public string TransactionHash { get; set; } = string.Empty;
    public string Blockchain { get; set; } = "Ethereum";
    public string? WalletAddress { get; set; }
    public bool TrackMixing { get; set; } = true;
    public int DepthLevels { get; set; } = 5;
}

public class TransactionNode
{
    public string TxHash { get; set; } = string.Empty;
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public double Amount { get; set; }
    public DateTime Timestamp { get; set; }
    public string Blockchain { get; set; } = string.Empty;
}

public class TrainingResult
{
    public bool Success { get; set; }
    public string ModuleName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public DateTime CompletionTime { get; set; }
}

public class PersonaStatusDto
{
    public string PersonaName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double TrainingCompletion { get; set; }
    public string[] Specialties { get; set; } = Array.Empty<string>();
    public int ActiveOperations { get; set; }
}

public class InterceptionRequest
{
    public string TargetIdentifier { get; set; } = string.Empty;
    public string[] Platforms { get; set; } = Array.Empty<string>();
    public bool RealTime { get; set; } = true;
    public int DurationMinutes { get; set; } = 60;
}

public class InterceptionResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public List<CommunicationRecord> Records { get; set; } = new();
}

public class CommunicationRecord
{
    public string RecordId { get; set; } = string.Empty;
    public string Platform { get; set; } = string.Empty;
    public string ContentType { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Metadata { get; set; } = string.Empty;
}

public class FinancialIntelRequest
{
    public string TargetIdentifier { get; set; } = string.Empty;
    public string[] Blockchains { get; set; } = Array.Empty<string>();
    public bool IncludeBanking { get; set; } = true;
    public int AnalysisDepth { get; set; } = 5;
}

public class FinancialIntelligenceResult
{
    public bool Success { get; set; }
    public List<FinancialTransaction> Transactions { get; set; } = new();
    public double TotalVolumeUSD { get; set; }
    public List<string> RiskIndicators { get; set; } = new();
    public string MoneyLaunderingScore { get; set; } = string.Empty;
}

public class FinancialTransaction
{
    public string TransactionId { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    public string Destination { get; set; } = string.Empty;
    public double Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
}

public class RiskAssessment
{
    public string ProfileId { get; set; } = string.Empty;
    public double RiskScore { get; set; }
    public List<string> RiskFactors { get; set; } = new();
    public string RiskLevel { get; set; } = string.Empty;
}

public class BehavioralAnalysis
{
    public string ProfileId { get; set; } = string.Empty;
    public Dictionary<string, double> BehavioralPatterns { get; set; } = new();
    public List<string> Predictions { get; set; } = new();
    public string Summary { get; set; } = string.Empty;
}

public class MultiAgentOSINTRequest
{
    public string TargetIdentifier { get; set; } = string.Empty;
    public string[] Sources { get; set; } = Array.Empty<string>();
    public int AnalysisDepth { get; set; } = 7;
    public bool IncludeSocialMedia { get; set; } = true;
    public bool IncludeFinancial { get; set; } = true;
    public bool IncludeDarkWeb { get; set; } = false;
    public bool IncludeTelecommunications { get; set; } = false;
    public string[] AgentTypes { get; set; } = new[] { "ProfileAgent", "RiskAgent", "BehaviorAgent" };
    public int MaxConcurrentAgents { get; set; } = 5;
}

public class MultiAgentOSINTResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string TargetIdentifier { get; set; } = string.Empty;
    public List<AgentResult> AgentResults { get; set; } = new();
    public OSINTProfileResult? AggregatedProfile { get; set; }
    public RiskAssessment? AggregatedRisk { get; set; }
    public BehavioralAnalysis? AggregatedBehavior { get; set; }
    public double OverallConfidence { get; set; }
    public string Status { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public int TotalAgentsDeployed { get; set; }
    public int AgentsCompleted { get; set; }
    public TimeSpan ElapsedTime { get; set; }
}

public class AgentResult
{
    public string AgentId { get; set; } = string.Empty;
    public string AgentType { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double Confidence { get; set; }
    public Dictionary<string, string> Findings { get; set; } = new();
    public List<string> Indicators { get; set; } = new();
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public string Summary { get; set; } = string.Empty;
}

public class SS7ExploitRequest
{
    public string TargetNetwork { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public string GTCodeLevel { get; set; } = "Level0";
    public Dictionary<string, string> Parameters { get; set; } = new();
    public string[] ExploitModules { get; set; } = Array.Empty<string>();
    public bool EnableInterconnectAcquisition { get; set; }
    public bool EnableGTCodeTower { get; set; }
    public string[] TargetOperators { get; set; } = Array.Empty<string>();
}

public class SS7ExploitResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, string> Data { get; set; } = new();
    public SS7NetworkAnalysis? NetworkAnalysis { get; set; }
    public GTCodeTowerResult? GTCodeTower { get; set; }
    public InterconnectResult? InterconnectTokens { get; set; }
    public List<SS7VulnerabilityFinding> Vulnerabilities { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class SS7NetworkAnalysis
{
    public string NetworkId { get; set; } = string.Empty;
    public string Protocol { get; set; } = string.Empty;
    public string[] DiscoveredNodes { get; set; } = Array.Empty<string>();
    public string[] SignalingPoints { get; set; } = Array.Empty<string>();
    public string MAPVersion { get; set; } = string.Empty;
    public string TCAPStatus { get; set; } = string.Empty;
    public string SCCPStatus { get; set; } = string.Empty;
    public string HLRStatus { get; set; } = string.Empty;
    public string VLRStatus { get; set; } = string.Empty;
    public double SecurityScore { get; set; }
}

public class GTCodeTowerResult
{
    public bool Built { get; set; }
    public string Level { get; set; } = string.Empty;
    public string[] GTCodes { get; set; } = Array.Empty<string>();
    public string RoutingStatus { get; set; } = string.Empty;
    public string SCCPAddressValidation { get; set; } = string.Empty;
}

public class InterconnectResult
{
    public bool Acquired { get; set; }
    public string[] Operators { get; set; } = Array.Empty<string>();
    public string[] Tokens { get; set; } = Array.Empty<string>();
    public string FirewallStatus { get; set; } = string.Empty;
}

public class SS7VulnerabilityFinding
{
    public string VulnerabilityId { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Remediation { get; set; } = string.Empty;
}
