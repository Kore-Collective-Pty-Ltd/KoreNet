using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.API.Models.OpenBanking
{
    public class BankConsent
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        [MaxLength(256)]
        public string UserId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string ConsentId { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string Provider { get; set; } = string.Empty;

        [MaxLength(256)]
        public string? BankName { get; set; }

        [MaxLength(1000)]
        public string? Scope { get; set; }

        [Required]
        [MaxLength(50)]
        public string Status { get; set; } = "Pending";

        [MaxLength(2000)]
        public string? AuthorizationUrl { get; set; }

        [MaxLength(256)]
        public string? RedirectState { get; set; }

        [MaxLength(256)]
        public string? RedirectNonce { get; set; }

        [MaxLength(2000)]
        public string? AccessToken { get; set; }

        [MaxLength(2000)]
        public string? RefreshToken { get; set; }

        public DateTime? TokenExpiry { get; set; }

        public DateTime? ExpiresAt { get; set; }

        [Column(TypeName = "jsonb")]
        public string? AdditionalData { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        public virtual ICollection<LinkedBankAccount> Accounts { get; set; } = new List<LinkedBankAccount>();
    }

    public class LinkedBankAccount
    {
        [Key]
        public Guid Id { get; set; }

        [Required]
        public Guid ConsentId { get; set; }

        [ForeignKey(nameof(ConsentId))]
        public virtual BankConsent Consent { get; set; } = null!;

        [Required]
        [MaxLength(256)]
        public string ProviderAccountId { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string Provider { get; set; } = string.Empty;

        [MaxLength(256)]
        public string? Name { get; set; }

        [MaxLength(100)]
        public string? AccountNumber { get; set; }

        [MaxLength(100)]
        public string? SortCode { get; set; }

        [MaxLength(100)]
        public string? Iban { get; set; }

        [MaxLength(10)]
        public string? Currency { get; set; }

        [MaxLength(50)]
        public string? AccountType { get; set; }

        public decimal? AvailableBalance { get; set; }

        public decimal? BookedBalance { get; set; }

        public DateTime? LastRefreshedAt { get; set; }

        [Column(TypeName = "jsonb")]
        public string? SnapshotData { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }
}
