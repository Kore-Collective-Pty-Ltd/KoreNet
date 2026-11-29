using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Text.RegularExpressions;

namespace Fabric.Data.Entities
{
    [Table("nostro_accounts")]
    public class NostroAccountEntity
    {
        [Key]
        [Column("nostro_account_id")]
        public string NostroAccountId { get; set; }

        [Column("vault_id")]
        [Required]
        public string VaultId { get; set; }

        [Column("bank_name")]
        [Required]
        public string BankName { get; set; }

        [Column("swift_code")]
        [Required]
        public string SwiftCode { get; set; }

        [Column("account_number")]
        [Required]
        public string AccountNumber { get; set; }

        [Column("currency")]
        [Required]
        public string Currency { get; set; }

        [Column("jurisdiction")]
        public string? Jurisdiction { get; set; }

        [Column("current_balance")]
        public double CurrentBalance { get; set; }

        [Column("minimum_balance")]
        public double MinimumBalance { get; set; }

        [Column("maximum_balance")]
        public double MaximumBalance { get; set; }

        [Column("intermediary_bank")]
        public string? IntermediaryBank { get; set; }

        [Column("intermediary_swift")]
        public string? IntermediarySwift { get; set; }

        [Column("status")]
        public string? Status { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; }

        [Column("is_reconciled")]
        public bool IsReconciled { get; set; }

        [Column("enable_auto_reconciliation")]
        public bool EnableAutoReconciliation { get; set; }

        [Column("enable_real_time_settlement")]
        public bool EnableRealTimeSettlement { get; set; }

        [Column("authorized_signers")]
        public string? AuthorizedSigners { get; set; }

        [Column("pending_transactions")]
        public int PendingTransactions { get; set; }

        [Column("pending_amount")]
        public double PendingAmount { get; set; }

        [Column("last_reconciliation_date")]
        public DateTime? LastReconciliationDate { get; set; }

        [Column("last_transaction_date")]
        public DateTime? LastTransactionDate { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; }

        [Column("created_by")]
        public string? CreatedBy { get; set; }

        /// <summary>KoreNet identity linked to this nostro account (nullable — legacy rows pre-date unified accounts).</summary>
        [Column("kore_id")]
        public string? KoreId { get; set; }

        /// <summary>Unified account role (e.g. "Nostro", "Treasury", "TrustedBeneficiary"). Defaults to "Nostro".</summary>
        [Column("account_role")]
        public string AccountRole { get; set; } = "Nostro";
    }

    /// <summary>Raised when a nostro account write would persist a placeholder or an unearned reconciliation flag.</summary>
    public class NostroAccountIntegrityException : InvalidOperationException
    {
        public NostroAccountIntegrityException(string message) : base(message) { }
    }

    /// <summary>
    /// Write-time integrity rules for <see cref="NostroAccountEntity"/>.
    /// A correspondent account number is a bank-issued digit string. Identifiers that encode their
    /// own balance (WF-SPV-40B-USD-001) are seeded placeholders, and <c>is_reconciled</c> asserts a
    /// bank statement agreed with the ledger — neither may originate from an insert.
    /// </summary>
    public static class NostroAccountIntegrity
    {
        /// <summary>Placeholder identifiers whose own text encodes the balance the row carries.</summary>
        public static readonly Regex BalanceEncodingAccountNumber = new Regex(
            @"^[A-Z]{2,6}-SPV-\d+[BMK]-[A-Z]{3}-\d+$",
            RegexOptions.Compiled | RegexOptions.CultureInvariant);

        /// <summary>A bank-issued account number is digits only; 34 is the IBAN ceiling.</summary>
        public static readonly Regex BankIssuedAccountNumber = new Regex(
            @"^\d{4,34}$",
            RegexOptions.Compiled | RegexOptions.CultureInvariant);

        public static void ValidateAccountNumber(string? accountNumber)
        {
            if (string.IsNullOrWhiteSpace(accountNumber))
            {
                throw new NostroAccountIntegrityException(
                    "Nostro account_number is required and must be a bank-issued numeric account number.");
            }

            var candidate = accountNumber.Trim();

            if (BalanceEncodingAccountNumber.IsMatch(candidate))
            {
                throw new NostroAccountIntegrityException(
                    $"Nostro account_number '{candidate}' is a balance-encoding placeholder, not a bank account number. " +
                    "Supply the account number issued by the correspondent bank.");
            }

            if (!BankIssuedAccountNumber.IsMatch(candidate))
            {
                throw new NostroAccountIntegrityException(
                    $"Nostro account_number '{candidate}' is not a bank-issued account number. " +
                    "A correspondent account number is 4-34 digits with no letters, spaces or separators.");
            }
        }

        /// <summary>
        /// <c>is_reconciled</c> may only be raised by a reconciliation routine that names the bank
        /// statement it agreed against. There is no insert path that can earn the flag.
        /// </summary>
        public static void ValidateReconciliationFlag(bool isReconciled, string? bankStatementReference)
        {
            if (!isReconciled)
            {
                return;
            }

            if (string.IsNullOrWhiteSpace(bankStatementReference))
            {
                throw new NostroAccountIntegrityException(
                    "Nostro is_reconciled cannot be set true without a bank-statement reference. " +
                    "Reconcile against a bank-originated statement line and record its reference.");
            }
        }

        public static void ValidateForInsert(NostroAccountEntity account)
        {
            if (account == null)
            {
                throw new NostroAccountIntegrityException("Nostro account is required.");
            }

            ValidateAccountNumber(account.AccountNumber);

            if (account.IsReconciled)
            {
                throw new NostroAccountIntegrityException(
                    $"Nostro account '{account.NostroAccountId}' cannot be inserted with is_reconciled=true. " +
                    "The flag is set only by reconciliation against a bank statement, never at insert.");
            }

            if (account.LastReconciliationDate.HasValue)
            {
                throw new NostroAccountIntegrityException(
                    $"Nostro account '{account.NostroAccountId}' cannot be inserted with a last_reconciliation_date. " +
                    "No reconciliation has taken place at insert time.");
            }
        }

        /// <summary>
        /// The general update path may not carry the reconciliation flag at all; only
        /// <c>MarkReconciledAsync</c>, which requires a bank-statement reference, may set it.
        /// </summary>
        public static void ValidateForUpdate(NostroAccountEntity account)
        {
            if (account == null)
            {
                throw new NostroAccountIntegrityException("Nostro account is required.");
            }

            ValidateAccountNumber(account.AccountNumber);
        }
    }

    [Table("nostro_payment_authorizations")]
    public class NostroPaymentAuthorizationEntity
    {
        [Key]
        [Column("authorization_id")]
        public string AuthorizationId { get; set; }

        [Column("vault_id")]
        [Required]
        public string VaultId { get; set; }

        [Column("nostro_account_id")]
        [Required]
        public string NostroAccountId { get; set; }

        [Column("payment_type")]
        [Required]
        public string PaymentType { get; set; }

        [Column("daily_limit")]
        public double DailyLimit { get; set; }

        [Column("transaction_limit")]
        public double TransactionLimit { get; set; }

        [Column("allowed_currencies")]
        public string? AllowedCurrencies { get; set; }

        [Column("allowed_rails")]
        public string? AllowedRails { get; set; }

        [Column("require_multi_signature")]
        public bool RequireMultiSignature { get; set; }

        [Column("multi_signature_threshold")]
        public int MultiSignatureThreshold { get; set; }

        [Column("authorized_signers")]
        public string? AuthorizedSigners { get; set; }

        [Column("enable_auto_approval")]
        public bool EnableAutoApproval { get; set; }

        [Column("enable_compliance_checks")]
        public bool EnableComplianceChecks { get; set; }

        [Column("status")]
        public string? Status { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; }

        [Column("activated_at")]
        public DateTime ActivatedAt { get; set; }

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; }
    }

    [Table("nostro_transactions")]
    public class NostroTransactionEntity
    {
        [Key]
        [Column("transaction_id")]
        public string TransactionId { get; set; }

        [Column("payment_id")]
        public string PaymentId { get; set; }

        [Column("uetr")]
        public string UETR { get; set; }

        [Column("source_vault_id")]
        public string SourceVaultId { get; set; }

        [Column("target_nostro_account_id")]
        public string TargetNostroAccountId { get; set; }

        [Column("amount")]
        public double Amount { get; set; }

        [Column("currency")]
        public string Currency { get; set; }

        [Column("payment_reference")]
        public string PaymentReference { get; set; }

        [Column("payment_purpose")]
        public string PaymentPurpose { get; set; }

        [Column("status")]
        public string Status { get; set; }

        [Column("swift_mt103")]
        public string SwiftMT103 { get; set; }

        [Column("pacs008_message")]
        public string PACS008Message { get; set; }

        [Column("comprehensive_pdf_path")]
        public string ComprehensivePdfPath { get; set; }

        [Column("executed_at")]
        public DateTime ExecutedAt { get; set; }

        [Column("settlement_date")]
        public DateTime SettlementDate { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("signers")]
        public string Signers { get; set; }

        [Column("enable_t0_settlement")]
        public bool EnableT0Settlement { get; set; }
    }
}
