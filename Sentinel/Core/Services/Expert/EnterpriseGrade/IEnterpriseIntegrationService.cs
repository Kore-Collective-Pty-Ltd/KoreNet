using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Expert.EnterpriseGrade;

public interface IEnterpriseIntegrationService
{
    Task<ERPIntegrationResult> IntegrateWithERPAsync(ERPIntegrationRequest request, CancellationToken cancellationToken = default);
    Task<CRMIntegrationResult> IntegrateWithCRMAsync(CRMIntegrationRequest request, CancellationToken cancellationToken = default);
    Task<BankingCoreIntegrationResult> IntegrateWithBankingCoreAsync(BankingCoreRequest request, CancellationToken cancellationToken = default);
    Task<RegulatoryReportingResult> GenerateRegulatoryReportAsync(ReportingRequest request, CancellationToken cancellationToken = default);
}

public interface IEnterpriseGovernanceService
{
    Task<PolicyEnforcementResult> EnforcePolicyAsync(PolicyEnforcementRequest request, CancellationToken cancellationToken = default);
    Task<AuditTrailResult> GenerateAuditTrailAsync(string entityId, DateTime startDate, DateTime endDate, CancellationToken cancellationToken = default);
    Task<ComplianceReportResult> GenerateComplianceReportAsync(ComplianceReportRequest request, CancellationToken cancellationToken = default);
    Task<DataRetentionResult> ManageDataRetentionAsync(DataRetentionRequest request, CancellationToken cancellationToken = default);
}

public class ERPIntegrationRequest
{
    public string ERPSystem { get; set; } = string.Empty; // SAP, Oracle, NetSuite
    public string IntegrationType { get; set; } = string.Empty;
    public Dictionary<string, object> Data { get; set; } = new();
}

public class ERPIntegrationResult
{
    public bool Success { get; set; }
    public string ERPTransactionId { get; set; } = string.Empty;
    public Dictionary<string, object> ResponseData { get; set; } = new();
}

public class CRMIntegrationRequest
{
    public string CRMSystem { get; set; } = string.Empty; // Salesforce, Dynamics, HubSpot
    public string Operation { get; set; } = string.Empty;
    public Dictionary<string, object> CustomerData { get; set; } = new();
}

public class CRMIntegrationResult
{
    public bool Success { get; set; }
    public string CRMRecordId { get; set; } = string.Empty;
    public DateTime LastSyncTime { get; set; }
}

public class BankingCoreRequest
{
    public string CoreSystem { get; set; } = string.Empty; // Temenos, FIS, Oracle FLEXCUBE
    public string TransactionType { get; set; } = string.Empty;
    public Dictionary<string, object> TransactionData { get; set; } = new();
}

public class BankingCoreIntegrationResult
{
    public bool Success { get; set; }
    public string CoreTransactionId { get; set; } = string.Empty;
    public string AccountingEntries { get; set; } = string.Empty;
}

public class ReportingRequest
{
    public string ReportType { get; set; } = string.Empty; // FinCEN, FATF, Basel III
    public DateTime ReportingPeriodStart { get; set; }
    public DateTime ReportingPeriodEnd { get; set; }
    public List<string> DataSources { get; set; } = new();
}

public class RegulatoryReportingResult
{
    public string ReportId { get; set; } = string.Empty;
    public byte[] ReportDocument { get; set; } = Array.Empty<byte>();
    public string ReportFormat { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
    public bool RegulatoryCompliant { get; set; }
}

public class PolicyEnforcementRequest
{
    public string PolicyId { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public Dictionary<string, object> Context { get; set; } = new();
}

public class PolicyEnforcementResult
{
    public bool PolicyCompliant { get; set; }
    public List<PolicyViolation> Violations { get; set; } = new();
    public List<string> ActionsRequired { get; set; } = new();
}

public class PolicyViolation
{
    public string ViolationType { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
}

public class AuditTrailResult
{
    public string EntityId { get; set; } = string.Empty;
    public List<AuditEntry> Entries { get; set; } = new();
    public bool IsComplete { get; set; }
    public string ImmutableHash { get; set; } = string.Empty;
}

public class AuditEntry
{
    public DateTime Timestamp { get; set; }
    public string Action { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public Dictionary<string, object> Details { get; set; } = new();
    public string EntryHash { get; set; } = string.Empty;
}

public class ComplianceReportRequest
{
    public List<string> ComplianceFrameworks { get; set; } = new(); // PCI-DSS, SOC2, GDPR
    public DateTime ReportingDate { get; set; }
}

public class ComplianceReportResult
{
    public Dictionary<string, ComplianceStatus> FrameworkStatuses { get; set; } = new();
    public double OverallComplianceScore { get; set; }
    public List<string> RecommendedActions { get; set; } = new();
}

public class ComplianceStatus
{
    public string Framework { get; set; } = string.Empty;
    public bool IsCompliant { get; set; }
    public double ComplianceScore { get; set; }
    public List<string> NonCompliantAreas { get; set; } = new();
}

public class DataRetentionRequest
{
    public string DataType { get; set; } = string.Empty;
    public DateTime DataDate { get; set; }
    public string RetentionPolicy { get; set; } = string.Empty;
}

public class DataRetentionResult
{
    public bool ActionTaken { get; set; }
    public string Action { get; set; } = string.Empty; // Archive, Delete, Retain
    public long RecordsAffected { get; set; }
}
