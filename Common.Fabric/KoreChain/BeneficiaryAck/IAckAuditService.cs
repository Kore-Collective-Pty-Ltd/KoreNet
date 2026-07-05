using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// Audit service interface for immutable ACK evidence storage.
    /// Stores full evidence JSON in append-only storage and computes evidence hashes.
    /// </summary>
    public interface IAckAuditService
    {
        /// <summary>
        /// Stores ACK evidence in immutable storage and returns the storage result with hash.
        /// </summary>
        Task<AckEvidenceStorageResult> StoreEvidenceAsync(
            AckAuditDocument document,
            CancellationToken ct = default);

        /// <summary>
        /// Retrieves ACK audit document by audit ID.
        /// </summary>
        Task<AckAuditDocument> GetAuditDocumentAsync(
            string auditId,
            CancellationToken ct = default);

        /// <summary>
        /// Retrieves ACK audit document by transaction ID.
        /// </summary>
        Task<AckAuditDocument> GetAuditDocumentByTxIdAsync(
            string txId,
            CancellationToken ct = default);

        /// <summary>
        /// Retrieves ACK audit document by evidence hash.
        /// </summary>
        Task<AckAuditDocument> GetAuditDocumentByEvidenceHashAsync(
            string evidenceHash,
            CancellationToken ct = default);

        /// <summary>
        /// Verifies that stored evidence matches the on-chain evidence hash.
        /// </summary>
        Task<AckEvidenceVerificationResult> VerifyEvidenceAsync(
            string auditId,
            string onChainEvidenceHash,
            CancellationToken ct = default);

        /// <summary>
        /// Searches audit documents by criteria.
        /// </summary>
        Task<List<AckAuditDocument>> SearchAuditDocumentsAsync(
            AckAuditSearchCriteria criteria,
            CancellationToken ct = default);

        /// <summary>
        /// Exports an audit bundle (zip) including chain tx, evidence, and approvals.
        /// </summary>
        Task<AckAuditExportResult> ExportAuditBundleAsync(
            string txId,
            CancellationToken ct = default);

        /// <summary>
        /// Indexes a BeneficiaryAckSet event from the chain.
        /// </summary>
        Task IndexBeneficiaryAckSetEventAsync(
            BeneficiaryAckSetEvent evt,
            CancellationToken ct = default);

        /// <summary>
        /// Indexes a BeneficiaryAckForced event from the chain.
        /// </summary>
        Task IndexBeneficiaryAckForcedEventAsync(
            BeneficiaryAckForcedEvent evt,
            CancellationToken ct = default);
    }

    public class AckEvidenceStorageResult
    {
        public bool Success { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string StorageUri { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public DateTime StoredAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AckEvidenceVerificationResult
    {
        public bool IsValid { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string StoredHash { get; set; } = string.Empty;
        public string OnChainHash { get; set; } = string.Empty;
        public bool HashesMatch { get; set; }
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class AckAuditSearchCriteria
    {
        public string TxId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Operator { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
        public AckMethod? Method { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public bool? ForcedOnly { get; set; }
        public int MaxResults { get; set; } = 100;
    }

    public class AckAuditExportResult
    {
        public bool Success { get; set; }
        public string TxId { get; set; } = string.Empty;
        public string BundleUri { get; set; } = string.Empty;
        public string BundleHash { get; set; } = string.Empty;
        public List<string> IncludedFiles { get; set; } = new();
        public DateTime ExportedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
