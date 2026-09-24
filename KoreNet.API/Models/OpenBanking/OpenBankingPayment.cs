using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models.OpenBanking
{
    public class OpenBankingPayment
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(128)]
        public string PaymentId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Status { get; set; } = string.Empty;

        [MaxLength(64)]
        public string SettlementStatus { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? UpdatedAt { get; set; }
    }
}
