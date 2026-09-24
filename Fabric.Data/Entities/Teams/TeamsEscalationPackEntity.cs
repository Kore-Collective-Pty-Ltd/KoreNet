using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Entity for Teams escalation packs.
    /// Stores metadata for generated bank technician packs.
    /// Per KoreNet Teams Integration specification.
    /// </summary>
    [Table("teams_escalation_pack", Schema = "teams")]
    [Index(nameof(CaseId), nameof(CreatedAt), Name = "IX_teams_escalation_pack_case_created")]
    [Index(nameof(HashSha256), Name = "IX_teams_escalation_pack_hash")]
    [Index(nameof(Bank), nameof(CreatedAt), Name = "IX_teams_escalation_pack_bank_created")]
    public class TeamsEscalationPackEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("case_id")]
        public Guid CaseId { get; set; }

        [Column("kore_id")]
        public Guid? KoreId { get; set; }

        [Column("uetr")]
        public Guid? Uetr { get; set; }

        [Column("trn")]
        [MaxLength(64)]
        public string? Trn { get; set; }

        [Required]
        [Column("bank")]
        [MaxLength(64)]
        public string Bank { get; set; } = string.Empty;

        [Required]
        [Column("storage_uri")]
        [MaxLength(2048)]
        public string StorageUri { get; set; } = string.Empty;

        [Required]
        [Column("hash_sha256")]
        [MaxLength(128)]
        public string HashSha256 { get; set; } = string.Empty;

        [Column("file_size_bytes")]
        public long FileSizeBytes { get; set; }

        [Column("content_type")]
        [MaxLength(64)]
        public string ContentType { get; set; } = "application/zip";

        [Column("file_name")]
        [MaxLength(256)]
        public string? FileName { get; set; }

        [Column("components_json")]
        public string? ComponentsJson { get; set; }

        [Column("generated_by_aad_id")]
        [MaxLength(128)]
        public string? GeneratedByAadId { get; set; }

        [Column("generated_by_display_name")]
        [MaxLength(256)]
        public string? GeneratedByDisplayName { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("download_count")]
        public int DownloadCount { get; set; } = 0;

        [Column("last_downloaded_at")]
        public DateTime? LastDownloadedAt { get; set; }

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        // Navigation property
        [ForeignKey(nameof(CaseId))]
        public virtual TeamsCaseEntity? Case { get; set; }
    }

    /// <summary>
    /// Escalation pack component types.
    /// </summary>
    public static class EscalationPackComponents
    {
        public const string SUMMARY = "Summary.txt";
        public const string TRANSACTION_EVIDENCE = "TransactionEvidence.json";
        public const string LEDGER_MAP = "LedgerMap.json";
        public const string ACTION_REQUEST = "ActionRequest.txt";
        public const string COMPLIANCE_SUMMARY = "ComplianceSummary.txt";
        public const string AUDIT_TRAIL = "AuditTrail.json";
    }
}
