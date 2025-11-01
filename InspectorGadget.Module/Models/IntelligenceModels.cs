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
