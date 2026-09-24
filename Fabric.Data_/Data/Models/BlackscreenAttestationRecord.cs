using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("BlackscreenAttestations")]
    public class BlackscreenAttestationRecord
    {
        [Key]
        [MaxLength(100)]
        public string AttestationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(200)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(50)]
        public string Uetr { get; set; } = string.Empty;

        [MaxLength(100)]
        public string Trn { get; set; } = string.Empty;

        [MaxLength(100)]
        public string SourceModule { get; set; } = string.Empty;

        [MaxLength(20)]
        public string Environment { get; set; } = string.Empty;

        [Required]
        [MaxLength(200)]
        public string CanonicalHash { get; set; } = string.Empty;

        [MaxLength(200)]
        public string ArtifactHash { get; set; } = string.Empty;

        [MaxLength(1000)]
        public string Signature { get; set; } = string.Empty;

        [MaxLength(100)]
        public string SignatureKeyId { get; set; } = string.Empty;

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
        public DateTime RegisteredAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? KipAnchorId { get; set; }

        [MaxLength(100)]
        public string? UllAnchorId { get; set; }

        [MaxLength(100)]
        public string? KesfContractId { get; set; }

        [MaxLength(100)]
        public string? EscrowContractId { get; set; }

        [MaxLength(100)]
        public string? OrchestratorWorkflowId { get; set; }

        /// <summary>JSON-serialized BlackscreenAccountContext.</summary>
        public string? AccountContextJson { get; set; }

        [MaxLength(20)]
        public string LayoutVersion { get; set; } = "v1";

        [MaxLength(50)]
        public string TrustProfile { get; set; } = "kore";
    }
}
