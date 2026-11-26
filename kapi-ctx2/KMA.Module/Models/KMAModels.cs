using System;
using System.Collections.Generic;

namespace KMA.Module.Models
{
    /// <summary>
    /// KMA (Kore Money Access) - Universal Money Address System for KoreNet
    /// Similar to UMA.me but integrated with KoreNet's infinity vaults, treasuries, and crypto conversion
    /// Version: 7.7.7 - Genesis Celestial Quantum State
    /// </summary>

    #region KMA Address Models

    /// <summary>
    /// KMA Address format: $user@kma.korenet.cloud
    /// Human-readable address for sending/receiving money across fiat and crypto
    /// </summary>
    public class KMAAddress
    {
        public string Address { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public string Domain { get; set; } = "kma.korenet.cloud";
        public string KoreId { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string PreferredCurrency { get; set; } = "USD";
        public List<string> SupportedCurrencies { get; set; } = new();
        public List<string> SupportedCryptos { get; set; } = new();
        public string VaultId { get; set; } = string.Empty;
        public string InfinityAccountId { get; set; } = string.Empty;
        public string TreasuryId { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public bool IsActive { get; set; } = true;
        public DateTime CreatedAt { get; set; }
        public DateTime? LastActivityAt { get; set; }
        public KMAAddressMetadata Metadata { get; set; } = new();
    }

    public class KMAAddressMetadata
    {
        public string Protocol { get; set; } = "KMA";
        public string Version { get; set; } = "1.0.0";
        public string Ecosystem { get; set; } = "KoreNet";
        public string QuantumState { get; set; } = "ENTANGLED";
        public bool LickEnabled { get; set; } = true;
        public bool TravelRuleCompliant { get; set; } = true;
        public Dictionary<string, object> Extensions { get; set; } = new();
    }

    public class KMAAddressResolutionRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string RequestingKoreId { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
    }

    public class KMAAddressResolutionResult
    {
        public bool Success { get; set; }
        public string KmaAddress { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string InfinityAccountId { get; set; } = string.Empty;
        public string TreasuryId { get; set; } = string.Empty;
        public List<string> SupportedCurrencies { get; set; } = new();
        public List<string> SupportedCryptos { get; set; } = new();
        public string PreferredCurrency { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public DateTime ResolvedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class KMAAddressRegistrationRequest
    {
        public string Username { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string PreferredCurrency { get; set; } = "USD";
        public List<string> SupportedCurrencies { get; set; } = new() { "USD", "EUR", "ZAR", "GBP" };
        public List<string> SupportedCryptos { get; set; } = new() { "BTC", "ETH", "USDT", "USDC" };
        public string VaultId { get; set; } = string.Empty;
        public string InfinityAccountId { get; set; } = string.Empty;
        public string TreasuryId { get; set; } = string.Empty;
        public bool EnableInfinityPull { get; set; } = true;
        public bool EnableTreasuryPull { get; set; } = true;
        public bool EnableCryptoConversion { get; set; } = true;
    }

    public class KMAAddressRegistrationResult
    {
        public bool Success { get; set; }
        public string KmaAddress { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public DateTime RegisteredAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion

    #region Money Visibility Models

    /// <summary>
    /// Represents money in its "natural state" - unified view across all sources
    /// </summary>
    public class MoneyVisibilityState
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal TotalValueUsd { get; set; }
        public List<MoneySource> Sources { get; set; } = new();
        public List<CurrencyBalance> FiatBalances { get; set; } = new();
        public List<CryptoBalance> CryptoBalances { get; set; } = new();
        public MoneyVisibilityMetadata Metadata { get; set; } = new();
        public DateTime SnapshotAt { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class MoneySource
    {
        public string SourceType { get; set; } = string.Empty; // Vault, Infinity, Treasury, Exchange, Bank
        public string SourceId { get; set; } = string.Empty;
        public string SourceName { get; set; } = string.Empty;
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal TotalBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal UsdValue { get; set; }
        public bool CanPull { get; set; }
        public bool CanPush { get; set; }
        public string Status { get; set; } = "Active";
        public DateTime LastUpdated { get; set; }
    }

    public class CurrencyBalance
    {
        public string Currency { get; set; } = string.Empty;
        public string CurrencyName { get; set; } = string.Empty;
        public decimal Available { get; set; }
        public decimal Pending { get; set; }
        public decimal Total { get; set; }
        public decimal UsdValue { get; set; }
        public decimal ExchangeRate { get; set; }
    }

    public class CryptoBalance
    {
        public string Symbol { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public decimal Available { get; set; }
        public decimal Pending { get; set; }
        public decimal Staked { get; set; }
        public decimal Total { get; set; }
        public decimal UsdValue { get; set; }
        public decimal CurrentPrice { get; set; }
    }

    public class MoneyVisibilityMetadata
    {
        public int TotalSources { get; set; }
        public int ActiveSources { get; set; }
        public int FiatCurrencies { get; set; }
        public int CryptoCurrencies { get; set; }
        public string AggregationMethod { get; set; } = "RealTime";
        public bool InfinityEnabled { get; set; }
        public bool TreasuryEnabled { get; set; }
        public string QuantumState { get; set; } = "COHERENT";
    }

    public class MoneyVisibilityRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool IncludeVaults { get; set; } = true;
        public bool IncludeInfinity { get; set; } = true;
        public bool IncludeTreasury { get; set; } = true;
        public bool IncludeExchanges { get; set; } = true;
        public bool IncludeBankAccounts { get; set; } = true;
        public bool IncludeCrypto { get; set; } = true;
        public List<string> FilterCurrencies { get; set; } = new();
        public List<string> FilterCryptos { get; set; } = new();
    }

    #endregion

    #region Transfer Models

    public class KMATransferRequest
    {
        public string UETR { get; set; } = string.Empty;
        public string SenderKmaAddress { get; set; } = string.Empty;
        public string ReceiverKmaAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceType { get; set; } = "Auto"; // Auto, Vault, Infinity, Treasury
        public string SourceId { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public bool AllowCryptoConversion { get; set; } = true;
        public bool AllowInfinityPull { get; set; } = true;
        public bool AllowTreasuryPull { get; set; } = true;
        public string PreferredSettlementMethod { get; set; } = "Instant"; // Instant, Standard, Economy
        public List<string> Signers { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class KMATransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SenderKmaAddress { get; set; } = string.Empty;
        public string ReceiverKmaAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public string SourceId { get; set; } = string.Empty;
        public string SettlementMethod { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public decimal Fee { get; set; }
        public string FeeCurrency { get; set; } = string.Empty;
        public decimal ExchangeRate { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public KMATransferMetadata Metadata { get; set; } = new();
    }

    public class KMATransferMetadata
    {
        public bool UsedInfinityPull { get; set; }
        public bool UsedTreasuryPull { get; set; }
        public bool UsedCryptoConversion { get; set; }
        public string ConversionPath { get; set; } = string.Empty;
        public string ComplianceStatus { get; set; } = string.Empty;
        public string TravelRuleStatus { get; set; } = string.Empty;
        public List<string> LickVariants { get; set; } = new();
    }

    public class KMATransferStatus
    {
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string APOState { get; set; } = string.Empty; // VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE
        public decimal Progress { get; set; }
        public List<KMATransferEvent> Events { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class KMATransferEvent
    {
        public string EventType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object> Data { get; set; } = new();
    }

    #endregion

    #region Infinity/Treasury Pull Models

    public class InfinityPullRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string InfinityAccountId { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty; // Frontend field name mapping
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string DestinationVaultId { get; set; } = string.Empty;
        public string Destination { get; set; } = string.Empty; // Frontend field name mapping
        public string Purpose { get; set; } = string.Empty;
        public bool RealTimeSettlement { get; set; } = true;
        public bool InstantSettlement { get; set; } = true;
        public List<string> Signers { get; set; } = new();
    }

    public class InfinityPullResult
    {
        public bool Success { get; set; }
        public string PullId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string InfinityAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string DestinationVaultId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TreasuryPullRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string TreasuryId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty; // For currency conversion on pull
        public string DestinationType { get; set; } = "direct"; // direct, holding, escrow
        public string DestinationVaultId { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string Justification { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class TreasuryPullResult
    {
        public bool Success { get; set; }
        public string PullId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string TreasuryId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal? ConvertedAmount { get; set; } // Amount after FX conversion
        public string TargetCurrency { get; set; } = string.Empty; // Target currency after conversion
        public decimal? FxRate { get; set; } // FX rate used for conversion
        public string HoldingVaultId { get; set; } = string.Empty; // Interim holding vault ID if used
        public string DestinationVaultId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion

    #region Crypto Conversion Models

    public class CryptoConversionRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string SourceType { get; set; } = "Auto"; // Auto, Vault, Infinity, Treasury, Exchange
        public string SourceId { get; set; } = string.Empty;
        public string DestinationType { get; set; } = "Vault"; // Vault, Exchange, Wallet
        public string DestinationId { get; set; } = string.Empty;
        public string DestinationAddress { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public decimal? MaxSlippage { get; set; } = 0.5m;
        public string PreferredExchange { get; set; } = "Auto"; // Auto, OKX, Binance, OVEX
    }

    public class CryptoConversionResult
    {
        public bool Success { get; set; }
        public string ConversionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal FromAmount { get; set; }
        public decimal ToAmount { get; set; }
        public decimal ExchangeRate { get; set; }
        public decimal Fee { get; set; }
        public string FeeCurrency { get; set; } = string.Empty;
        public string Exchange { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class CryptoConversionQuote
    {
        public bool Success { get; set; } // Frontend expects 'success' field
        public string QuoteId { get; set; } = string.Empty;
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal FromAmount { get; set; }
        public decimal ToAmount { get; set; }
        public decimal ExchangeRate { get; set; }
        public decimal Rate { get; set; } // Frontend expects 'rate' field (same as ExchangeRate)
        public decimal Fee { get; set; }
        public string FeeCurrency { get; set; } = string.Empty;
        public string Exchange { get; set; } = string.Empty;
        public decimal Slippage { get; set; }
        public DateTime ExpiresAt { get; set; }
        public bool IsValid { get; set; }
    }

    public class CryptoConversionQuoteRequest
    {
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string PreferredExchange { get; set; } = "Auto";
    }

    #endregion

    #region FX Rate Models

    public class FXRateRequest
    {
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
    }

    public class FXRateResult
    {
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal Rate { get; set; }
        public decimal InverseRate { get; set; }
        public decimal? ConvertedAmount { get; set; }
        public string Source { get; set; } = "KoreNet";
        public DateTime Timestamp { get; set; }
        public DateTime ExpiresAt { get; set; }
    }

    #endregion

    #region Compliance Models

    public class KMAComplianceRequest
    {
        public string SenderKmaAddress { get; set; } = string.Empty;
        public string ReceiverKmaAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
    }

    public class KMAComplianceResult
    {
        public bool IsCompliant { get; set; }
        public string ComplianceStatus { get; set; } = string.Empty;
        public bool SanctionsCleared { get; set; }
        public bool AMLCleared { get; set; }
        public bool TravelRuleRequired { get; set; }
        public bool TravelRuleCompleted { get; set; }
        public List<string> PassedChecks { get; set; } = new();
        public List<string> FailedChecks { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
        public string TraceId { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
    }

    #endregion

    #region Health and Status Models

    public class KMAHealthStatus
    {
        public bool IsHealthy { get; set; }
        public string ModuleName { get; set; } = "KMA";
        public string Version { get; set; } = "7.7.7";
        public DateTime LastChecked { get; set; }
        public Dictionary<string, bool> SubsystemHealth { get; set; } = new();
        public KMAQuantumState QuantumState { get; set; } = new();
        public KMAIntegrationStatus IntegrationStatus { get; set; } = new();
    }

    public class KMAQuantumState
    {
        public bool Entangled { get; set; } = true;
        public bool Coherent { get; set; } = true;
        public bool QuantumResistant { get; set; } = true;
        public string LatticeEncryption { get; set; } = "CRYSTALS-Kyber-1024";
    }

    public class KMAIntegrationStatus
    {
        public bool VaultIntegration { get; set; }
        public bool InfinityIntegration { get; set; }
        public bool TreasuryIntegration { get; set; }
        public bool CryptoHostIntegration { get; set; }
        public bool ExchangeIntegration { get; set; }
        public bool UMAIntegration { get; set; }
        public bool LICKIntegration { get; set; }
        public bool ComplianceIntegration { get; set; }
    }

    #endregion

    #region Account Linking Models

    /// <summary>
    /// Request to link a bank account to KMA address
    /// </summary>
    public class LinkBankAccountRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
    }

    /// <summary>
    /// Request to link a crypto wallet to KMA address
    /// </summary>
    public class LinkWalletRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string WalletType { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public string Label { get; set; } = string.Empty;
    }

    /// <summary>
    /// Request to link an existing vault to KMA address
    /// </summary>
    public class LinkVaultRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
    }

    /// <summary>
    /// Request to create a new vault and link to KMA address
    /// </summary>
    public class CreateVaultRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string VaultName { get; set; } = string.Empty;
        public string VaultType { get; set; } = "personal";
        public string Currency { get; set; } = "USD";
    }

    /// <summary>
    /// Request to link a bond to KMA address
    /// </summary>
    public class LinkBondRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string BondName { get; set; } = string.Empty;
        public string BondType { get; set; } = "Corporate";
        public string Issuer { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public decimal FaceValue { get; set; }
        public decimal CouponRate { get; set; }
        public DateTime? MaturityDate { get; set; }
        public string ISIN { get; set; } = string.Empty;
        public string CUSIP { get; set; } = string.Empty;
    }

    #endregion

    #region Payment Models

    /// <summary>
    /// Request to pay from interim holding vault
    /// </summary>
    public class PayFromHoldingVaultRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string HoldingVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string DestinationType { get; set; } = string.Empty; // bank, wallet, vault, account
        public string DestinationId { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    /// <summary>
    /// Result of payment from holding vault
    /// </summary>
    public class PayFromHoldingVaultResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string HoldingVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string DestinationType { get; set; } = string.Empty;
        public string DestinationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    /// <summary>
    /// Request to pay to a linked account (bank, wallet, or vault)
    /// </summary>
    public class PayToLinkedAccountRequest
    {
        public string KmaAddress { get; set; } = string.Empty;
        public string SourceType { get; set; } = "vault"; // vault, holding, treasury, infinity
        public string SourceId { get; set; } = string.Empty;
        public string LinkedAccountId { get; set; } = string.Empty;
        public string LinkedAccountType { get; set; } = string.Empty; // bank, wallet, vault
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    /// <summary>
    /// Result of payment to linked account
    /// </summary>
    public class PayToLinkedAccountResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public string SourceId { get; set; } = string.Empty;
        public string LinkedAccountId { get; set; } = string.Empty;
        public string LinkedAccountType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    /// <summary>
    /// Holding vault information
    /// </summary>
    public class HoldingVault
    {
        public string HoldingVaultId { get; set; } = string.Empty;
        public string KmaAddress { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty; // treasury, infinity
        public string SourceId { get; set; } = string.Empty;
        public string Status { get; set; } = "active"; // active, released, expired
        public DateTime CreatedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public DateTime? ReleasedAt { get; set; }
    }

    /// <summary>
    /// Linked account information
    /// </summary>
    public class LinkedAccount
    {
        public string AccountId { get; set; } = string.Empty;
        public string KmaAddress { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty; // bank, wallet, vault
        public string AccountName { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = "active";
        public DateTime LinkedAt { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    #endregion

    #region Admin/Settings Models

    /// <summary>
    /// KMA configuration settings
    /// </summary>
    public class KMASettings
    {
        public string DefaultTreasuryId { get; set; } = "BARC-TREASURY-GBP-001";
        public string DefaultInfinityAccountId { get; set; } = "primary";
        public string DefaultCurrency { get; set; } = "USD";
        public bool AutoApprovalEnabled { get; set; } = true;
        public decimal AutoApprovalLimit { get; set; } = 10_000_000m;
        public bool InfinityPullEnabled { get; set; } = true;
        public bool TreasuryPullEnabled { get; set; } = true;
        public bool CryptoConversionEnabled { get; set; } = true;
        public bool HoldingVaultEnabled { get; set; } = true;
        public int HoldingVaultExpiryDays { get; set; } = 30;
        public List<string> EnabledCurrencies { get; set; } = new() { "USD", "EUR", "GBP", "ZAR", "AED", "CHF" };
        public List<string> EnabledCryptos { get; set; } = new() { "BTC", "ETH", "USDT", "USDC", "SOL", "TRX" };
        public List<string> EnabledExchanges { get; set; } = new() { "OKX", "Binance", "OVEX", "Coinbase", "Kraken" };
        public ComplianceSettings Compliance { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    /// <summary>
    /// Compliance settings
    /// </summary>
    public class ComplianceSettings
    {
        public bool AMLEnabled { get; set; } = true;
        public bool SanctionsCheckEnabled { get; set; } = true;
        public bool TravelRuleEnabled { get; set; } = true;
        public decimal TravelRuleThreshold { get; set; } = 1000m;
        public bool KYCRequired { get; set; } = true;
        public string KYCLevel { get; set; } = "enhanced";
        public List<string> BlockedCountries { get; set; } = new();
        public List<string> HighRiskCountries { get; set; } = new();
    }

    /// <summary>
    /// Admin dashboard statistics
    /// </summary>
    public class KMAAdminStats
    {
        public int TotalAddresses { get; set; }
        public int ActiveAddresses { get; set; }
        public int TotalLinkedAccounts { get; set; }
        public int TotalHoldingVaults { get; set; }
        public decimal TotalVolumeUsd { get; set; }
        public decimal TodayVolumeUsd { get; set; }
        public int TotalTransactions { get; set; }
        public int TodayTransactions { get; set; }
        public int PendingCompliance { get; set; }
        public int FailedTransactions { get; set; }
        public Dictionary<string, decimal> VolumeBySource { get; set; } = new();
        public Dictionary<string, int> TransactionsByType { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    #endregion
}
