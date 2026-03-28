using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Compliance Service - Version 77777.7.7
    /// Handles compliance checks and legal hold management.
    /// </summary>
    public interface IComplianceService
    {
        Task<ComplianceCheckResult> PerformComplianceCheckAsync(ComplianceCheckRequest request, CancellationToken ct = default);
        Task<LegalHoldResult> PlaceLegalHoldAsync(LegalHoldRequest request, CancellationToken ct = default);
        Task<LegalHoldResult> RemoveLegalHoldAsync(string holdId, string removedBy, string reason, CancellationToken ct = default);
        Task<LegalHoldResult> GetLegalHoldStatusAsync(Guid koreId, CancellationToken ct = default);
        Task<List<LegalHoldResult>> GetActiveLegalHoldsAsync(CancellationToken ct = default);
        Task<ComplianceReportResult> GenerateComplianceReportAsync(ComplianceServiceReportRequest request, CancellationToken ct = default);
    }

    public class ComplianceCheckRequest
    {
        public Guid KoreId { get; set; }
        public string? VaultId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string CheckType { get; set; } = "STANDARD";
        public string? ActorId { get; set; }
        public string? CounterpartyName { get; set; }
        public string? CounterpartyCountry { get; set; }
    }

    public class ComplianceCheckResult
    {
        public string CheckId { get; set; } = string.Empty;
        public Guid KoreId { get; set; }
        public string CheckType { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public string Status { get; set; } = string.Empty;
        public List<string> Findings { get; set; } = new();
        public List<string> RequiredActions { get; set; } = new();
        public DateTime CheckedAt { get; set; }
        public bool Success { get; set; }
    }

    public class LegalHoldRequest
    {
        public Guid KoreId { get; set; }
        public string? VaultId { get; set; }
        public string HoldType { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string PlacedBy { get; set; } = string.Empty;
        public DateTime? ExpiresAt { get; set; }
        public string? CaseReference { get; set; }
    }

    public class LegalHoldResult
    {
        public string HoldId { get; set; } = string.Empty;
        public Guid KoreId { get; set; }
        public string? VaultId { get; set; }
        public string HoldType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string PlacedBy { get; set; } = string.Empty;
        public DateTime PlacedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public DateTime? RemovedAt { get; set; }
        public string? RemovedBy { get; set; }
        public string? RemovalReason { get; set; }
        public bool IsActive { get; set; }
        public bool Success { get; set; }
    }

    public class ComplianceServiceReportRequest
    {
        public DateTime StartDate { get; set; }
        public DateTime EndDate { get; set; }
        public string ReportType { get; set; } = "STANDARD";
        public List<Guid>? KoreIds { get; set; }
        public List<string>? VaultIds { get; set; }
    }

    public class ComplianceReportResult
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public DateTime StartDate { get; set; }
        public DateTime EndDate { get; set; }
        public DateTime GeneratedAt { get; set; }
        public int TotalTransactions { get; set; }
        public int CompliantTransactions { get; set; }
        public int NonCompliantTransactions { get; set; }
        public int ActiveLegalHolds { get; set; }
        public string ReportHash { get; set; } = string.Empty;
        public bool Success { get; set; }
    }
}
