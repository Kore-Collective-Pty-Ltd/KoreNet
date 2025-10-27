using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("card_vault_pairings")]
    public class CardVaultPairing
    {
        [Key]
        [Column("id")]
        public string Id { get; set; } // Pairing ID (generated)

        [Required]
        [Column("card_id")]
        public string CardId { get; set; }

        [Required]
        [Column("vault_id")]
        public string VaultId { get; set; }

        [Column("is_primary_funding")]
        public bool IsPrimaryFunding { get; set; }

        [Column("pairing_status")]
        public string PairingStatus { get; set; } // ACTIVE, DISSOLVED, SUSPENDED

        [Column("paired_at")]
        public DateTime PairedAt { get; set; } = DateTime.UtcNow;

        [Column("dissolved_at")]
        public DateTime? DissolvedAt { get; set; }

        [Column("dissolution_reason")]
        public string DissolutionReason { get; set; }

        [Column("audit_trail")]
        public string AuditTrail { get; set; }
    }
}
