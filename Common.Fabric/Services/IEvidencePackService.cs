using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Evidence Pack Service - Version 77777.7.7
    /// Generates regulator-grade evidence packs for audit and compliance.
    /// </summary>
    public interface IEvidencePackService
    {
        Task<EvidencePackResult> GenerateEvidencePackAsync(EvidencePackRequest request, CancellationToken ct = default);
        Task<EvidencePackResult> GetEvidencePackAsync(Guid evidencePackId, CancellationToken ct = default);
        Task<List<EvidencePackResult>> GetEvidencePacksByKoreIdAsync(Guid koreId, CancellationToken ct = default);
        Task<bool> ValidateEvidencePackIntegrityAsync(Guid evidencePackId, CancellationToken ct = default);
    }

    public class EvidencePackRequest
    {
        public string TriggerId { get; set; } = string.Empty;
        public Guid KoreId { get; set; }
        public string EvidenceType { get; set; } = string.Empty;
        public object EvidenceData { get; set; } = new();
        public string? CorrelationId { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class EvidencePackResult
    {
        public Guid EvidencePackId { get; set; }
        public string TriggerId { get; set; } = string.Empty;
        public Guid KoreId { get; set; }
        public string EvidenceType { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool IsValid { get; set; }
        public string? CorrelationId { get; set; }
    }
}
