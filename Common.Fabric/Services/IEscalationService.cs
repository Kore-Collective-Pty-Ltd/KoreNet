using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Escalation Service - Version 77777.7.7
    /// Handles 6-tier escalation for Sentinel Live-Fire triggers.
    /// 
    /// Tiers:
    /// 0 - OBSERVATION
    /// 1 - TECHNICAL_NUDGE
    /// 2 - OPERATIONS_ESCALATION
    /// 3 - COMPLIANCE_NOTICE
    /// 4 - EXECUTIVE_NOTICE
    /// 5 - REGULATORY_READINESS
    /// </summary>
    public interface IEscalationService
    {
        Task<EscalationServiceResult> EscalateAsync(EscalationServiceRequest request, CancellationToken ct = default);
        Task<EscalationServiceResult> GetEscalationStatusAsync(string escalationId, CancellationToken ct = default);
        Task<List<EscalationServiceResult>> GetEscalationsByKoreIdAsync(Guid koreId, CancellationToken ct = default);
        Task<bool> AcknowledgeEscalationAsync(string escalationId, string acknowledgedBy, CancellationToken ct = default);
        Task<bool> ResolveEscalationAsync(string escalationId, string resolvedBy, string resolutionNotes, CancellationToken ct = default);
    }

    public class EscalationServiceRequest
    {
        public string TriggerId { get; set; } = string.Empty;
        public Guid KoreId { get; set; }
        public string TriggerType { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public int InitialTier { get; set; } = 0;
        public string? VaultId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public Dictionary<string, string>? Context { get; set; }
    }

    public class EscalationServiceResult
    {
        public string EscalationId { get; set; } = string.Empty;
        public string TriggerId { get; set; } = string.Empty;
        public Guid KoreId { get; set; }
        public string TriggerType { get; set; } = string.Empty;
        public int CurrentTier { get; set; }
        public string TierName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? AcknowledgedBy { get; set; }
        public string? ResolvedBy { get; set; }
        public string? ResolutionNotes { get; set; }
        public bool Success { get; set; }
        public List<string> NotificationsSent { get; set; } = new();
    }
}
