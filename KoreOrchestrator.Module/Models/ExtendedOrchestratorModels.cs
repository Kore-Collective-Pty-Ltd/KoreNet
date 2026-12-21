using System.Text.Json.Serialization;

namespace KoreOrchestrator.Module.Models;

public class GlobalPassportRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string IdentityType { get; set; } = string.Empty;
    public string PassportType { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public Dictionary<string, string> IdentityData { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class GlobalPassportResponse
{
    public bool Success { get; set; } = false;

    public string PassportId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public DateTime IssuedAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class SymbolicRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string SymbolicType { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
    public Dictionary<string, object> SymbolicData { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class SymbolicResponse
{
    public bool Success { get; set; } = false;

    public string SymbolicId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public Dictionary<string, object> ProcessedData { get; set; } = new();
}

public class QuestRequest
{
    public string QuestId { get; set; } = "";

    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string QuestType { get; set; } = string.Empty;
    public Dictionary<string, object> QuestData { get; set; } = new();
}

public class QuestResponse
{
    public string QuestId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Progress { get; set; }
    public Dictionary<string, object> Results { get; set; } = new();
}

public class OneKoreRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public List<string> AccountIds { get; set; } = new();
    public string OperationType { get; set; } = string.Empty;
}

public class OneKoreResponse
{
    public string UnifiedAccountId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public List<string> LinkedAccounts { get; set; } = new();
}

public class KoreHQRequest
{
    public string KoreId { get; set; } = "";

    public string CorrelationId { get; set; } = string.Empty;
    public string CommandType { get; set; } = string.Empty;
    public Dictionary<string, object> CommandData { get; set; } = new();
}

public class KoreHQResponse
{
    public string CommandId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public Dictionary<string, object> Results { get; set; } = new();
}

public class KESFRequest
{
    public string TransactionId { get; set; } = "";
    public string TransactionType { get; set; } = "";
    public Dictionary<string, object> TransactionData { get; set; } = new();

    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class KESFResponse
{
    public Dictionary<string, object> Results { get; set; } = new();

    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool ComplianceValid { get; set; }
}

public class PortalRequest
{
    public string PortalId { get; set; } = "";
    public string VisibilityType { get; set; } = "";

    public string CorrelationId { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string PortalType { get; set; } = string.Empty;
    public Dictionary<string, object> PortalData { get; set; } = new();
}

public class PortalResponse
{
    public Dictionary<string, object> Results { get; set; } = new();

    public string PortalId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsVisible { get; set; }
    public Dictionary<string, object> PortalState { get; set; } = new();
}

public class ITTRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
}

public class ITTResponse
{
    public bool Success { get; set; } = false;

    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool ComplianceValid { get; set; }
}

public class ReleaseRequest
{
    public string VaultId { get; set; } = "";

    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string EscrowId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public List<string> SignerIds { get; set; } = new();
}

public class ReleaseResponse
{
    public bool Success { get; set; } = false;

    public string ReleaseId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool Released { get; set; }
    public string DocumentationPath { get; set; } = string.Empty;
    public List<string> Signatures { get; set; } = new();
}

public class MASSRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string WorkflowType { get; set; } = string.Empty;
    public string PersonaType { get; set; } = string.Empty;
    public Dictionary<string, object> WorkflowData { get; set; } = new();
}

public class MASSResponse
{
    public string WorkflowId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool PersonaValid { get; set; }
    public Dictionary<string, object> Results { get; set; } = new();
}

public class SaharaSandsRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
}

public class SaharaSandsResponse
{
    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool ComplianceValid { get; set; }
}

public class RRRRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
}

public class RRRResponse
{
    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool ComplianceValid { get; set; }
}

public class GetBackRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string ClaimType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
}

public class GetBackResponse
{
    public string ClaimId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool Approved { get; set; }
}

public class AfriCommodityNexusRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string CommodityType { get; set; } = string.Empty;
    public decimal Quantity { get; set; }
    public decimal Price { get; set; }
    public string Currency { get; set; } = string.Empty;
}

public class AfriCommodityNexusResponse
{
    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool ComplianceValid { get; set; }
}

public class KoreNationRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string CitizenType { get; set; } = string.Empty;
    public string RegistrationType { get; set; } = string.Empty;
    public Dictionary<string, string> CitizenData { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class KoreNationResponse
{
    public bool Success { get; set; } = false;

    public string CitizenId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsValid { get; set; }
}

public class KoreSocietyRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string MembershipType { get; set; } = string.Empty;
    public Dictionary<string, object> MembershipData { get; set; } = new();
}

public class KoreSocietyResponse
{
    public string MemberId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsValid { get; set; }
}

public class TreasuryRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
}

public class TreasuryResponse
{
    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? Message { get; set; }
    public decimal Balance { get; set; }
    public decimal AvailableBalance { get; set; }
    public decimal ReservedBalance { get; set; }
}

public class GovernanceRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string ProposalId { get; set; } = string.Empty;
    public string ProposalType { get; set; } = string.Empty;
    public Dictionary<string, object> ProposalData { get; set; } = new();
}

public class GovernanceResponse
{
    public string ProposalId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public int VotesFor { get; set; }
    public int VotesAgainst { get; set; }
}

public class ComplianceRequest
{
    public string EntityName { get; set; } = "";
    public string EntityType { get; set; } = "";
    public string Country { get; set; } = "";

    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string ComplianceType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public Dictionary<string, object> ComplianceData { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class ComplianceResponse
{
    public ComplianceCheckResult AMLResult { get; set; } = new();
    public ComplianceCheckResult KYCResult { get; set; } = new();
    public ComplianceCheckResult PEPResult { get; set; } = new();
    public ComplianceCheckResult SanctionsResult { get; set; } = new();
    public decimal OverallRiskScore { get; set; } = 0m;
    public string ComplianceCheckId { get; set; } = "";
    public string TransactionId { get; set; } = "";
    public string ErrorMessage { get; set; } = "";
    public long CompletedTimestamp { get; set; } = 0;
    public string KoreId { get; set; } = "";
    public long RequestTimestamp { get; set; } = 0;

    public string ComplianceId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? Message { get; set; }
    public bool IsCompliant { get; set; }
    public List<string> Violations { get; set; } = new();
}

public class ComplianceCheckResult
{
    public string CheckType { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public int RiskScore { get; set; }
    public string Details { get; set; } = string.Empty;
}

public class KoreNowRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
    public Dictionary<string, object> TransactionData { get; set; } = new();
}

public class KoreNowResponse
{
    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime ProcessedAt { get; set; }
}

public class KorePulseRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public string MetricType { get; set; } = string.Empty;
}

public class KorePulseResponse
{
    public string ServiceName { get; set; } = string.Empty;
    public string HealthStatus { get; set; } = string.Empty;
    public bool Success { get; set; }
    public Dictionary<string, double> Metrics { get; set; } = new();
}

public class KoreGuardRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string SecurityCheckType { get; set; } = string.Empty;
    public string SecurityLevel { get; set; } = string.Empty;
    public Dictionary<string, object> SecurityData { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class KoreGuardResponse
{
    public string SecurityId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool Success { get; set; }
    public bool IsSecure { get; set; }
    public List<string> Threats { get; set; } = new();
}

public class WatchdogRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string MonitorType { get; set; } = string.Empty;
    public Dictionary<string, object> MonitorData { get; set; } = new();
}

public class WatchdogResponse
{
    public string MonitorId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public List<string> Alerts { get; set; } = new();
}

public class KoreDoctorRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string DiagnosticType { get; set; } = string.Empty;
    public Dictionary<string, object> DiagnosticData { get; set; } = new();
}

public class KoreDoctorResponse
{
    public string DiagnosticId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public List<string> Issues { get; set; } = new();
    public List<string> Recommendations { get; set; } = new();
}

public class ApiKoreMeshRequest
{
    public string ApiEndpoint { get; set; } = "";
    public string HttpMethod { get; set; } = "GET";

    public string CorrelationId { get; set; } = string.Empty;
    public string RouteType { get; set; } = string.Empty;
    public Dictionary<string, object> RouteData { get; set; } = new();
}

public class ApiKoreMeshResponse
{
    public long ResponseTimeMs { get; set; } = 0;
    public string TargetService { get; set; } = "";

    public string RouteId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string TargetEndpoint { get; set; } = string.Empty;
}

public class GlobalMeshRequest
{
    public string CorrelationId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string SyncType { get; set; } = string.Empty;
    public Dictionary<string, object> SyncData { get; set; } = new();
    public Dictionary<string, object> Parameters { get; set; } = new();
}

public class GlobalMeshResponse
{
    public long DataSizeBytes { get; set; } = 0;
    public int NodesSync { get; set; } = 0;

    public string SyncId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool Success { get; set; }
    public Dictionary<string, object> SyncResults { get; set; } = new();
}
