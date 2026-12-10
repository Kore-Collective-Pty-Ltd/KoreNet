using System;
using System.Collections.Generic;

namespace EmiratesIslamicBank.Module.Models
{
    public static class EIBBankIdentity
    {
        public const string SwiftBic = "MEBLAEAD";
    }

    /// <summary>
    /// Emirates Islamic Bank direct settlement request - bypasses universal settlement
    /// Uses direct SWIFT/Flexcube integration for Sharia-compliant transfers
    /// </summary>
    public class EIBDirectSettlementRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string SourceAccountNumber { get; set; } = string.Empty;
        public string DestinationAccountNumber { get; set; } = string.Empty;
        public string DestinationBankBic { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "AED";
        public string PaymentPurpose { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAddress { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
        public bool IsInternational { get; set; }
        public EIBTransferType TransferType { get; set; } = EIBTransferType.DirectTransfer;
        public Dictionary<string, string> AdditionalFields { get; set; } = new();
    }

    public enum EIBTransferType
    {
        DirectTransfer,
        InternalTransfer,
        SwiftMT103,
        SwiftMT202,
        UaeIps,
        WpsPayment
    }

    /// <summary>
    /// Emirates Islamic Bank direct settlement result
    /// </summary>
    public class EIBDirectSettlementResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string BankReference { get; set; } = string.Empty;
        public string SwiftReference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string StatusCode { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string ErrorCode { get; set; } = string.Empty;
        public EIBSettlementState State { get; set; }
        public Dictionary<string, object> BankResponse { get; set; } = new();
    }

    public enum EIBSettlementState
    {
        Pending,
        Processing,
        Submitted,
        Acknowledged,
        Settled,
        Failed,
        Rejected,
        Cancelled
    }

    /// <summary>
    /// Emirates Islamic Bank vault configuration - no universal settlement
    /// </summary>
    public class EIBVaultConfig
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = EIBBankIdentity.SwiftBic;
        public string BranchCode { get; set; } = string.Empty;
        public string CifNumber { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = "AED";
        public bool IsActive { get; set; } = true;
        public bool UniversalSettlementEnabled { get; set; } = true;
        public bool DirectSettlementEnabled { get; set; } = true;
        public bool ShariaCompliant { get; set; } = true;
        public EIBVaultFeatures Features { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public DateTime LastSyncAt { get; set; }
    }

    public class EIBVaultFeatures
    {
        public bool MoneyCreation { get; set; } = false;
        public bool LiquidityPool { get; set; } = true;
        public bool CrossBorderPayments { get; set; } = true;
        public bool UaeIpsEnabled { get; set; } = true;
        public bool WpsEnabled { get; set; } = true;
        public bool SwiftEnabled { get; set; } = true;
        public bool DirectDebit { get; set; } = true;
        public bool StandingOrders { get; set; } = true;
        public bool SalaryProcessing { get; set; } = true;
        public bool TradeFinance { get; set; } = true;
        public bool LetterOfCredit { get; set; } = true;
        public bool BankGuarantee { get; set; } = true;
        public bool IslamicFinancing { get; set; } = true;
        public bool MurabahaEnabled { get; set; } = true;
        public bool IjaraEnabled { get; set; } = true;
        public bool SukukEnabled { get; set; } = true;
    }

    /// <summary>
    /// Emirates Islamic Bank webhook payload for settlement status updates
    /// </summary>
    public class EIBWebhookPayload
    {
        public string EventType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string BankReference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string StatusCode { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Signature { get; set; } = string.Empty;
        public Dictionary<string, object> Data { get; set; } = new();
    }

    /// <summary>
    /// Emirates Islamic Bank installation configuration
    /// </summary>
    public class EIBInstallConfig
    {
        public string BankCode { get; set; } = "EIB";
        public string BankName { get; set; } = "Emirates Islamic Bank";
        public string SwiftBic { get; set; } = EIBBankIdentity.SwiftBic;
        public string Country { get; set; } = "AE";
        public string CountryName { get; set; } = "United Arab Emirates";
        public string RegulatorCode { get; set; } = "CBUAE";
        public string RegulatorName { get; set; } = "Central Bank of the UAE";
        public bool UniversalSettlementSupported { get; set; } = false;
        public bool DirectSettlementSupported { get; set; } = true;
        public bool ShariaCompliant { get; set; } = true;
        public string[] SupportedCurrencies { get; set; } = { "AED", "USD", "EUR", "GBP", "SAR" };
        public string[] SupportedTransferTypes { get; set; } = { "DirectTransfer", "SwiftMT103", "UaeIps", "WpsPayment" };
        public EIBApiConfig ApiConfig { get; set; } = new();
        public EIBWebhookConfig WebhookConfig { get; set; } = new();
    }

    public class EIBApiConfig
    {
        public string BaseUrl { get; set; } = string.Empty;
        public string FlexcubeEndpoint { get; set; } = string.Empty;
        public string CifEndpoint { get; set; } = string.Empty;
        public string PaymentEndpoint { get; set; } = string.Empty;
        public string BalanceEndpoint { get; set; } = string.Empty;
        public string StatementEndpoint { get; set; } = string.Empty;
        public int TimeoutSeconds { get; set; } = 30;
        public int RetryCount { get; set; } = 3;
    }

    public class EIBWebhookConfig
    {
        public string CallbackUrl { get; set; } = string.Empty;
        public string SecretKey { get; set; } = string.Empty;
        public string[] SubscribedEvents { get; set; } = { "payment.completed", "payment.failed", "payment.pending", "balance.updated" };
    }
}
