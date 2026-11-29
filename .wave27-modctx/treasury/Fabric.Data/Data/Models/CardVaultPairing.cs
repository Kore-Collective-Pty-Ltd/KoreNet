using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("CardVaultPairings")]
    public class CardVaultPairing
    {
        [Key]
        [Column("Id", TypeName = "uniqueidentifier")]
        public Guid Id { get; set; } = Guid.NewGuid();

        [Required]
        [Column("CardId")]
        public string CardId { get; set; }

        [Required]
        [Column("VaultId")]
        public string VaultId { get; set; }

        [Column("PairingType")]
        public string PairingType { get; set; }

        [Column("IsPrimaryFunding")]
        public bool IsPrimaryFunding { get; set; }

        [Column("Status")]
        public string Status { get; set; } = "ACTIVE";

        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("UpdatedAt")]
        public DateTime? UpdatedAt { get; set; }

        [Column("DissolvedAt")]
        public DateTime? DissolvedAt { get; set; }

        [Column("DissolutionReason")]
        public string DissolutionReason { get; set; }

        [Column("AuditTrail")]
        public string AuditTrail { get; set; }

        // ── Convenience aliases ──

        [NotMapped]
        public string PairingStatus
        {
            get => Status;
            set => Status = value;
        }

        [NotMapped]
        public DateTime PairedAt
        {
            get => CreatedAt;
            set => CreatedAt = value;
        }
    }
}
