using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Append-only evidence register for the KoreOne card-program gates
    /// (spec §18 EVIDENCE_UPLOADED → VALIDATE_EVIDENCE → UPDATE_REGISTER).
    /// A new entry supersedes the previous current entry for the same
    /// program, gate and requirement; superseded rows are never deleted.
    /// Recording evidence never grants approval.
    /// </summary>
    [Table("card_program_evidence", Schema = "teams")]
    [Index(nameof(ProgramId), nameof(GateKind), nameof(RequirementCode), nameof(SupersededAt),
        Name = "IX_card_program_evidence_current")]
    public class TeamsCardProgramEvidenceEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("program_id")]
        [MaxLength(64)]
        public string ProgramId { get; set; } = string.Empty;

        /// <summary>BIN_GO_LIVE or CARD_ACTIVATION.</summary>
        [Required]
        [Column("gate_kind")]
        [MaxLength(32)]
        public string GateKind { get; set; } = string.Empty;

        /// <summary>
        /// Requirement code from the gate catalogue, or BIN_CONFIGURATION /
        /// ACTIVATION_MANIFEST for the configuration documents under approval.
        /// </summary>
        [Required]
        [Column("requirement_code")]
        [MaxLength(64)]
        public string RequirementCode { get; set; } = string.Empty;

        /// <summary>PASSED or FAILED (documents are always PASSED once validated).</summary>
        [Required]
        [Column("outcome")]
        [MaxLength(16)]
        public string Outcome { get; set; } = string.Empty;

        [Required]
        [Column("evidence_reference")]
        [MaxLength(256)]
        public string EvidenceReference { get; set; } = string.Empty;

        [Required]
        [Column("evidence_sha256")]
        [MaxLength(64)]
        public string EvidenceSha256 { get; set; } = string.Empty;

        [Column("detail")]
        [MaxLength(1024)]
        public string? Detail { get; set; }

        /// <summary>Canonical JSON for configuration documents; null for requirement evidence.</summary>
        [Column("document_json")]
        public string? DocumentJson { get; set; }

        [Required]
        [Column("recorded_by")]
        [MaxLength(128)]
        public string RecordedBy { get; set; } = string.Empty;

        [Required]
        [Column("recorded_at")]
        public DateTime RecordedAt { get; set; }

        [Column("verified_at")]
        public DateTime? VerifiedAt { get; set; }

        [Column("superseded_at")]
        public DateTime? SupersededAt { get; set; }

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }
    }
}
