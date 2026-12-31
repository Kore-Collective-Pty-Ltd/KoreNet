using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models;

/// <summary>
/// Escrow settlement persistence entity — migrated from KoreNet.API's private
/// PostgreSQL schema (<c>KoreNet.API.Data.EscrowSettlementEntity</c>) into the
/// shared Fabric store (schema <c>korenet</c>).
/// </summary>
public class EscrowSettlementEntity
{
    [Key]
    public string EscrowId { get; set; } = string.Empty;

    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;

    public string BeneficiaryAccountName { get; set; } = string.Empty;
    public string BeneficiaryAccountNumber { get; set; } = string.Empty;
    public string BeneficiaryBankName { get; set; } = string.Empty;
    public string BeneficiaryRoutingNumber { get; set; } = string.Empty;

    public string EscrowContractHash { get; set; } = string.Empty;
    public string TreasuryHoldId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string BankInstructionReference { get; set; } = string.Empty;
    public string ClientPortalRef { get; set; } = string.Empty;

    [ConcurrencyCheck]
    public string? SignoffApproval { get; set; }

    [ConcurrencyCheck]
    public string FinalStatus { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;

    public DateTime InitiatedAt { get; set; }
    public DateTime? CompletedAt { get; set; }

    public bool VaultDebitSucceeded { get; set; }
    public bool SwiftDispatchSucceeded { get; set; }
    public bool BankCreditConfirmed { get; set; }

    public string TreasurySignerName { get; set; } = string.Empty;
    public string TreasurySignature { get; set; } = string.Empty;
    public DateTime? TreasurySignedAt { get; set; }

    public string LegalSignerName { get; set; } = string.Empty;
    public string LegalSignature { get; set; } = string.Empty;
    public DateTime? LegalSignedAt { get; set; }

    public string ComprehensivePdfPath { get; set; } = string.Empty;

    public DateTime CreatedAt { get; set; }
    [ConcurrencyCheck]
    public DateTime UpdatedAt { get; set; }
}

/// <summary>
/// Sovereign error event log — migrated from <c>KoreNet.API.Models.TransactionErrorLog</c>.
/// </summary>
public class TransactionErrorLog
{
    [Key]
    public int Id { get; set; }

    [Required]
    [MaxLength(50)]
    public string Context { get; set; } = string.Empty; // card, banking, crypto, payment, bond, vault, subdomain

    [Required]
    [MaxLength(200)]
    public string EntityId { get; set; } = string.Empty; // cardId, accountId, walletId, etc.

    [Required]
    [MaxLength(100)]
    public string Operation { get; set; } = string.Empty; // freezeCard, bankTransfer, etc.

    public int? StatusCode { get; set; }

    [MaxLength(100)]
    public string? ErrorCode { get; set; }

    [MaxLength(2000)]
    public string? ErrorMessage { get; set; }

    [MaxLength(64)]
    public string? PayloadHash { get; set; } // SHA256 hash, no PII

    [MaxLength(100)]
    public string? CorrelationId { get; set; }

    [MaxLength(200)]
    public string? UserEmail { get; set; }

    public DateTime Timestamp { get; set; } = DateTime.UtcNow;

    [MaxLength(500)]
    public string? AdditionalData { get; set; } // JSON for extra context
}

/// <summary>
/// Open Banking consent record — migrated from
/// <c>KoreNet.API.Models.OpenBanking.BankConsent</c>. The <c>AdditionalData</c>
/// column was PostgreSQL jsonb; it is now nvarchar(max) JSON text.
/// </summary>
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

    // Formerly jsonb — nvarchar(max) JSON text.
    public string? AdditionalData { get; set; }

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public virtual ICollection<OpenBankingLinkedAccount> Accounts { get; set; } = new List<OpenBankingLinkedAccount>();
}

/// <summary>
/// Open Banking linked bank account — migrated from
/// <c>KoreNet.API.Models.OpenBanking.LinkedBankAccount</c>. Renamed with the
/// <c>OpenBanking</c> prefix because the shared Fabric model already exposes
/// <c>Fabric.Data.Entities...LinkedBankAccountEntity</c> on the
/// <c>LinkedBankAccounts</c> DbSet.
/// </summary>
public class OpenBankingLinkedAccount
{
    [Key]
    public Guid Id { get; set; }

    [Required]
    public Guid ConsentId { get; set; }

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

    // Formerly jsonb — nvarchar(max) JSON text.
    public string? SnapshotData { get; set; }

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Open Banking payment record — migrated from
/// <c>KoreNet.API.Models.OpenBanking.OpenBankingPayment</c>.
/// </summary>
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
