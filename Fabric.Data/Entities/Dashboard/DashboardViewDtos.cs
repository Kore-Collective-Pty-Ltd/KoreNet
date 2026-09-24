using System;
using System.Collections.Generic;

namespace Fabric.Data.Entities.Dashboard
{
    /// <summary>
    /// DTO for Board View - filtered by tier>=2 and materiality in (HIGH, MEDIUM).
    /// Shows high-level overview for board members.
    /// </summary>
    public class BoardViewDto
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string Bank { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public int Tier { get; set; }
        public string AckStatus { get; set; } = string.Empty;
        public DateTime? SlaDeadlineAt { get; set; }
        public string[] RiskFlags { get; set; } = Array.Empty<string>();
        public string? NextAction { get; set; }
    }

    /// <summary>
    /// DTO for Regulator View - filtered by tier>=3.
    /// Shows detailed compliance information for regulators.
    /// </summary>
    public class RegulatorViewDto
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string Bank { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public DateTime PostedAt { get; set; }
        public int Tier { get; set; }
        public string AckStatus { get; set; } = string.Empty;
        public string[] EvidencePackUris { get; set; } = Array.Empty<string>();
        public string? AuditHashManifestUri { get; set; }
    }

    /// <summary>
    /// DTO for Ops Cockpit View - no filters, shows all cases.
    /// Shows operational details for ops team.
    /// </summary>
    public class OpsCockpitViewDto
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string Bank { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public string[] AckTypesSeen { get; set; } = Array.Empty<string>();
        public int Tier { get; set; }
        public DateTime? SlaDeadlineAt { get; set; }
        public string? LastResponseClassification { get; set; }
        public string? NextAction { get; set; }
    }

    /// <summary>
    /// Full transaction case DTO with all fields.
    /// </summary>
    public class TransactionCaseDto
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid CorrelationId { get; set; }
        public Guid? Uetr { get; set; }
        public string Bank { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public DateTime PostedAt { get; set; }
        public string LedgerHash { get; set; } = string.Empty;
        public string AckStatus { get; set; } = string.Empty;
        public string[] AckTypesSeen { get; set; } = Array.Empty<string>();
        public int Tier { get; set; }
        public DateTime TierEnteredAt { get; set; }
        public DateTime? SlaDeadlineAt { get; set; }
        public string Materiality { get; set; } = string.Empty;
        public string[] RiskFlags { get; set; } = Array.Empty<string>();
        public string? NextAction { get; set; }
        public string? Owner { get; set; }
        public DateTime? LastContactAt { get; set; }
        public string? LastResponseClassification { get; set; }
        public string[] EvidencePackUris { get; set; } = Array.Empty<string>();
        public string? AuditHashManifestUri { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    /// <summary>
    /// Full escalation event DTO with all fields.
    /// </summary>
    public class EscalationEventDto
    {
        public Guid Id { get; set; }
        public string EventId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public int Tier { get; set; }
        public string Action { get; set; } = string.Empty;
        public string Outcome { get; set; } = string.Empty;
        public string? ArtifactUri { get; set; }
        public string? Hash { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    /// <summary>
    /// Dashboard summary statistics.
    /// </summary>
    public class DashboardSummaryDto
    {
        public int TotalCases { get; set; }
        public int Tier1Cases { get; set; }
        public int Tier2Cases { get; set; }
        public int Tier3Cases { get; set; }
        public int Tier4PlusCases { get; set; }
        public int HighMaterialityCases { get; set; }
        public int MediumMaterialityCases { get; set; }
        public int LowMaterialityCases { get; set; }
        public int AckReceivedCount { get; set; }
        public int AckMissingCount { get; set; }
        public int AckPartialCount { get; set; }
        public int AckRejectedCount { get; set; }
        public int SlaBreachedCount { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    /// <summary>
    /// Request model for creating a transaction case.
    /// </summary>
    public class CreateTransactionCaseRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid CorrelationId { get; set; }
        public Guid? Uetr { get; set; }
        public string Bank { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public DateTime PostedAt { get; set; }
        public string LedgerHash { get; set; } = string.Empty;
        public string? AckStatus { get; set; }
        public string[]? AckTypesSeen { get; set; }
        public int? Tier { get; set; }
        public string? Materiality { get; set; }
        public string[]? RiskFlags { get; set; }
        public string? NextAction { get; set; }
        public string? Owner { get; set; }
    }

    /// <summary>
    /// Request model for updating a transaction case.
    /// </summary>
    public class UpdateTransactionCaseRequest
    {
        public string? AckStatus { get; set; }
        public string[]? AckTypesSeen { get; set; }
        public int? Tier { get; set; }
        public DateTime? SlaDeadlineAt { get; set; }
        public string? Materiality { get; set; }
        public string[]? RiskFlags { get; set; }
        public string? NextAction { get; set; }
        public string? Owner { get; set; }
        public DateTime? LastContactAt { get; set; }
        public string? LastResponseClassification { get; set; }
        public string[]? EvidencePackUris { get; set; }
        public string? AuditHashManifestUri { get; set; }
    }

    /// <summary>
    /// Request model for creating an escalation event.
    /// </summary>
    public class CreateEscalationEventRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public int Tier { get; set; }
        public string Action { get; set; } = string.Empty;
        public string Outcome { get; set; } = string.Empty;
        public string? ArtifactUri { get; set; }
        public string? Hash { get; set; }
    }

    /// <summary>
    /// Query parameters for filtering transaction cases.
    /// </summary>
    public class TransactionCaseQueryParams
    {
        public int? MinTier { get; set; }
        public int? MaxTier { get; set; }
        public string[]? Materiality { get; set; }
        public string[]? AckStatus { get; set; }
        public string? Bank { get; set; }
        public string? Channel { get; set; }
        public string? Currency { get; set; }
        public string? Owner { get; set; }
        public Guid? Uetr { get; set; }
        public string? SearchQuery { get; set; }
        public DateTime? ValueDateFrom { get; set; }
        public DateTime? ValueDateTo { get; set; }
        public DateTime? SlaDeadlineBefore { get; set; }
        public bool? SlaBreached { get; set; }
        public int PageNumber { get; set; } = 1;
        public int PageSize { get; set; } = 50;
        public string SortBy { get; set; } = "tier_entered_at";
        public bool SortDescending { get; set; } = true;
    }

    /// <summary>
    /// Paginated response wrapper.
    /// </summary>
    public class PaginatedResponse<T>
    {
        public List<T> Items { get; set; } = new();
        public int TotalCount { get; set; }
        public int PageNumber { get; set; }
        public int PageSize { get; set; }
        public int TotalPages => (int)Math.Ceiling(TotalCount / (double)PageSize);
        public bool HasNextPage => PageNumber < TotalPages;
        public bool HasPreviousPage => PageNumber > 1;
    }
}
