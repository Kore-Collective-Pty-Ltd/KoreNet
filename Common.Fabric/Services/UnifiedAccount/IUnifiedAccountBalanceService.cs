using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.UnifiedAccount
{
    /// <summary>
    /// Unified Account Balance Service
    /// Aggregates KoreNet internal balances, bank (Nostro) balances, and treasury positions
    /// for treasury-linked accounts and trusted beneficiaries into a single view.
    /// Supports query and action initiation from one surface.
    /// </summary>
    public interface IUnifiedAccountBalanceService
    {
        /// <summary>
        /// Returns both KoreNet internal balance and linked bank balance for a vault.
        /// Covers treasury accounts and trusted beneficiary accounts.
        /// </summary>
        Task<UnifiedAccountBalance> GetUnifiedBalanceAsync(string vaultId, string currency, CancellationToken ct = default);

        /// <summary>
        /// Returns unified balances for all accounts linked to a KoreId (treasury + beneficiaries).
        /// </summary>
        Task<List<UnifiedAccountBalance>> GetAllLinkedAccountBalancesAsync(string koreId, CancellationToken ct = default);

        /// <summary>
        /// Links a bank account (Nostro) to a KoreNet vault for unified visibility.
        /// </summary>
        Task<LinkBankAccountResult> LinkBankAccountAsync(LinkBankAccountRequest request, CancellationToken ct = default);

        /// <summary>
        /// Initiates a payment that is routed to the correct ledger (internal SLT or bank Nostro)
        /// based on the source and destination account roles.
        /// </summary>
        Task<UnifiedPaymentResult> InitiateUnifiedPaymentAsync(UnifiedPaymentRequest request, CancellationToken ct = default);

        /// <summary>
        /// Returns a list of all accounts (KoreNet + bank) grouped by role for dashboard display.
        /// </summary>
        Task<UnifiedAccountSummary> GetAccountSummaryAsync(string koreId, CancellationToken ct = default);
    }

    public enum AccountRole
    {
        Internal,           // KoreNet-internal vault account
        Treasury,           // Treasury/institutional account (linked to bank)
        Nostro,             // Bank-side Nostro account
        TrustedBeneficiary, // Pre-approved beneficiary with bank link
        Escrow,             // Escrowed funds (settlement in progress)
        Settlement          // Settlement ledger account
    }

    public class UnifiedAccountBalance
    {
        public string VaultId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public AccountRole Role { get; set; }
        public string Currency { get; set; } = string.Empty;

        // KoreNet internal (SLT ledger)
        public decimal KoreNetAvailableBalance { get; set; }
        public decimal KoreNetPendingBalance { get; set; }
        public decimal KoreNetFrozenBalance { get; set; }

        // Bank-side (Nostro / open banking)
        public decimal BankAvailableBalance { get; set; }
        public decimal BankPendingBalance { get; set; }
        public string? BankName { get; set; }
        public string? BankAccountNumber { get; set; }
        public string? BankSwiftCode { get; set; }
        public bool BankAccountLinked { get; set; }

        // Treasury position (from ULL)
        public decimal TreasuryReserveBalance { get; set; }

        // Combined view
        public decimal TotalAvailableBalance => KoreNetAvailableBalance + BankAvailableBalance;
        public decimal TotalBalance => TotalAvailableBalance + KoreNetPendingBalance + BankPendingBalance;

        public DateTime AsOf { get; set; } = DateTime.UtcNow;
        public bool IsReconciled { get; set; }
        public string? LastReconciliationId { get; set; }
    }

    public class UnifiedAccountSummary
    {
        public string KoreId { get; set; } = string.Empty;
        public List<UnifiedAccountBalance> Accounts { get; set; } = new();
        public decimal TotalKoreNetBalance { get; set; }
        public decimal TotalBankBalance { get; set; }
        public decimal TotalTreasuryReserve { get; set; }
        public decimal GrandTotal => TotalKoreNetBalance + TotalBankBalance + TotalTreasuryReserve;
        public string Currency { get; set; } = string.Empty;
        public DateTime AsOf { get; set; } = DateTime.UtcNow;
    }

    public class LinkBankAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public AccountRole Role { get; set; } = AccountRole.Nostro;
        public string AccountName { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
    }

    public class LinkBankAccountResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string NostroAccountId { get; set; } = string.Empty;
        public AccountRole Role { get; set; }
        public string? Error { get; set; }
    }

    public class UnifiedPaymentRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationVaultId { get; set; } = string.Empty;
        public string? DestinationBankAccountNumber { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string? KoreId { get; set; }
    }

    public class UnifiedPaymentResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string RoutedTo { get; set; } = string.Empty; // "SLT", "Nostro", "SWIFT"
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Error { get; set; }
        public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    }
}
