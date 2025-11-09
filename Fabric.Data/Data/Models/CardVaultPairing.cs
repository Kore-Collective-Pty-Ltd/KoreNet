using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("CardVaultPairings")]
    public class CardVaultPairing
    {
        [Key]
        [Column("pairing_id")]
        public Guid Id { get; set; }

        [Required]
        [Column("card_id")]
        public Guid CardId { get; set; }

        [Required]
        [Column("vault_id")]
        public string VaultId { get; set; }

        [Column("vault_account_number")]
        public string VaultAccountNumber { get; set; }

        [Column("pairing_status")]
        public string PairingStatus { get; set; } = "Active";

        [Column("is_primary_funding_source")]
        public bool IsPrimaryFundingSource { get; set; }

        [Column("auto_topup_enabled")]
        public bool AutoTopupEnabled { get; set; }

        [Column("auto_topup_threshold")]
        public decimal? AutoTopupThreshold { get; set; }

        [Column("auto_topup_amount")]
        public decimal? AutoTopupAmount { get; set; }

        [Column("funding_priority")]
        public int? FundingPriority { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }
}
