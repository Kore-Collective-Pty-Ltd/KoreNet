using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("CardRecords")]
    public class CardRecord
    {
        [Key]
        [Column("card_id")]
        public Guid Id { get; set; }

        [Column("card_number")]
        public string CardNumber { get; set; }

        [Column("card_holder_name")]
        public string CardHolderName { get; set; }

        [Column("card_status")]
        public string CardStatus { get; set; } = "Active";

        [Column("issuer")]
        public string Issuer { get; set; }

        [Column("card_type")]
        public string CardType { get; set; }

        [Column("expiry_date")]
        public DateTime? ExpiryDate { get; set; }

        [Column("daily_limit")]
        public decimal? DailyLimit { get; set; }

        [Column("monthly_limit")]
        public decimal? MonthlyLimit { get; set; }

        [Column("available_balance")]
        public decimal AvailableBalance { get; set; }

        [Column("currency")]
        public string Currency { get; set; } = "ZAR";

        [Column("features", TypeName = "jsonb")]
        public string Features { get; set; }

        [Column("metadata", TypeName = "jsonb")]
        public string Metadata { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [NotMapped]
        public string CardLast4 => CardNumber?.Length >= 4 ? CardNumber.Substring(CardNumber.Length - 4) : CardNumber;
    }
}
