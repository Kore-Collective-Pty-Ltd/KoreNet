using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using OmniView.Core.Models;

namespace OmniView.Core.Interfaces
{
    public interface ISourceAdapter
    {
        string SourceName { get; }
        string SourceType { get; }
        bool IsEnabled { get; }
        
        Task<bool> TestConnectionAsync(CancellationToken ct = default);
        Task<SourceIngestionResult> IngestTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default);
    }

    public interface ICoreLedgerSourceAdapter : ISourceAdapter
    {
        Task<List<LedgerEntry>> GetLedgerEntriesAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? accountId = null,
            CancellationToken ct = default);
        
        Task<decimal> GetAccountBalanceAsync(
            string accountId,
            DateTime asOf,
            CancellationToken ct = default);
    }

    public interface IVaultSourceAdapter : ISourceAdapter
    {
        Task<List<VaultTransaction>> GetVaultTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? vaultId = null,
            CancellationToken ct = default);
        
        Task<VaultBalance> GetVaultBalanceAsync(
            string vaultId,
            CancellationToken ct = default);
        
        Task<List<VaultPairing>> GetVaultPairingsAsync(
            string vaultId,
            CancellationToken ct = default);
    }

    public interface IChainIndexerSourceAdapter : ISourceAdapter
    {
        string ChainName { get; }
        
        Task<List<ChainTransaction>> GetChainTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? walletAddress = null,
            CancellationToken ct = default);
        
        Task<decimal> GetWalletBalanceAsync(
            string walletAddress,
            string? tokenContract = null,
            CancellationToken ct = default);
        
        Task<ChainTransactionStatus> GetTransactionStatusAsync(
            string txHash,
            CancellationToken ct = default);
    }

    public interface IPaymentGatewaySourceAdapter : ISourceAdapter
    {
        string GatewayName { get; }
        
        Task<List<GatewayTransaction>> GetGatewayTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default);
        
        Task<GatewayTransactionStatus> GetTransactionStatusAsync(
            string transactionId,
            CancellationToken ct = default);
    }

        public interface IMessageStoreAdapter : ISourceAdapter
        {
            Task<List<SwiftMessage>> GetSwiftMessagesAsync(
                DateTime dateFrom,
                DateTime dateTo,
                string? messageType = null,
                CancellationToken ct = default);
        
            Task<List<Iso20022Message>> GetIso20022MessagesAsync(
                DateTime dateFrom,
                DateTime dateTo,
                string? messageType = null,
                CancellationToken ct = default);
        }

        public interface IBankCoreSourceAdapter : ISourceAdapter
        {
            string BankName { get; }
        
            Task<List<BankTransaction>> GetBankTransactionsAsync(
                DateTime dateFrom,
                DateTime dateTo,
                string? accountId = null,
                CancellationToken ct = default);
        
            Task<BankAccountBalance> GetAccountBalanceAsync(
                string accountId,
                CancellationToken ct = default);
        
            Task<List<BankStatement>> GetStatementsAsync(
                string accountId,
                DateTime dateFrom,
                DateTime dateTo,
                CancellationToken ct = default);
        }

    public interface ICardProcessorSourceAdapter : ISourceAdapter
    {
        string ProcessorName { get; }
        
        Task<List<CardTransaction>> GetCardTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? cardToken = null,
            CancellationToken ct = default);
        
        Task<CardBalance> GetCardBalanceAsync(
            string cardToken,
            CancellationToken ct = default);
    }

        public interface IServiceBusSourceAdapter : ISourceAdapter
        {
            Task SubscribeToTopicsAsync(
                Func<TransactionUnified, Task> onTransactionReceived,
                CancellationToken ct = default);
        }

    public interface IAuditLogSourceAdapter : ISourceAdapter
    {
        Task<List<AuditLogEntry>> GetAuditLogsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? transactionId = null,
            CancellationToken ct = default);
    }

    public class SourceIngestionResult
    {
        public string SourceName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int RecordsIngested { get; set; }
        public List<TransactionUnified> Transactions { get; set; } = new();
        public TimeSpan Duration { get; set; }
        public DateTime IngestedAt { get; set; } = DateTime.UtcNow;
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string EntryType { get; set; } = string.Empty;
        public DateTime PostedAt { get; set; }
        public DateTime? ValueDate { get; set; }
        public string? Narrative { get; set; }
        public string? Reference { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class VaultTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? CounterpartyVaultId { get; set; }
        public string? CounterpartyWallet { get; set; }
        public string? BlockchainTxHash { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class VaultBalance
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal TotalBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal OnHoldBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime AsOf { get; set; } = DateTime.UtcNow;
    }

    public class VaultPairing
    {
        public string PairingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string PairedEntityType { get; set; } = string.Empty;
        public string PairedEntityId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime PairedAt { get; set; }
    }

    public class ChainTransaction
    {
        public string TxHash { get; set; } = string.Empty;
        public string ChainName { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? TokenSymbol { get; set; }
        public string? TokenContract { get; set; }
        public int Confirmations { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public decimal? GasFee { get; set; }
    }

    public class ChainTransactionStatus
    {
        public string TxHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public bool IsFinalized { get; set; }
        public string? ErrorMessage { get; set; }
    }

        public class GatewayTransaction
        {
            public string TransactionId { get; set; } = string.Empty;
            public string? GatewayTransactionId { get; set; }
            public string GatewayName { get; set; } = string.Empty;
            public string TransactionType { get; set; } = string.Empty;
            public string? Channel { get; set; }
            public decimal Amount { get; set; }
            public string Currency { get; set; } = "USD";
            public string Status { get; set; } = string.Empty;
            public string? CustomerId { get; set; }
            public string? CustomerEmail { get; set; }
            public string? PaymentMethod { get; set; }
            public DateTime CreatedAt { get; set; }
            public DateTime? CompletedAt { get; set; }
            public DateTime? PaidAt { get; set; }
            public string? Reference { get; set; }
            public Dictionary<string, object> Metadata { get; set; } = new();
        }

        public class GatewayTransactionStatus
        {
            public string TransactionId { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public string? GatewayStatus { get; set; }
            public decimal? Amount { get; set; }
            public string? Currency { get; set; }
            public DateTime? PaidAt { get; set; }
            public string? ErrorCode { get; set; }
            public string? ErrorMessage { get; set; }
        }

        public class SwiftMessage
        {
            public string MessageId { get; set; } = string.Empty;
            public string MessageType { get; set; } = string.Empty;
            public string? Uetr { get; set; }
            public string? TransactionReference { get; set; }
            public string? RelatedReference { get; set; }
            public string Direction { get; set; } = string.Empty;
            public string? SenderBic { get; set; }
            public string? ReceiverBic { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public DateTime? ValueDate { get; set; }
            public string? OrderingCustomer { get; set; }
            public string? OrderingAccount { get; set; }
            public string? OrderingInstitution { get; set; }
            public string? BeneficiaryCustomer { get; set; }
            public string? BeneficiaryAccount { get; set; }
            public string? BeneficiaryInstitution { get; set; }
            public string? RemittanceInfo { get; set; }
            public string? SenderToReceiverInfo { get; set; }
            public string? Status { get; set; }
            public DateTime ReceivedAt { get; set; }
            public DateTime? ProcessedAt { get; set; }
            public string? RawMessage { get; set; }
            public bool AckReceived { get; set; }
            public DateTime? AckReceivedAt { get; set; }
        }

        public class Iso20022Message
        {
            public string MessageId { get; set; } = string.Empty;
            public string MessageType { get; set; } = string.Empty;
            public string? Uetr { get; set; }
            public string? EndToEndId { get; set; }
            public string? InstructionId { get; set; }
            public string? TransactionId { get; set; }
            public DateTime? CreationDateTime { get; set; }
            public DateTime? SettlementDate { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? DebtorName { get; set; }
            public string? DebtorIban { get; set; }
            public string? DebtorBic { get; set; }
            public string? DebtorAgentBic { get; set; }
            public string? CreditorName { get; set; }
            public string? CreditorIban { get; set; }
            public string? CreditorBic { get; set; }
            public string? CreditorAgentBic { get; set; }
            public string? RemittanceInfo { get; set; }
            public string? ChargeBearer { get; set; }
            public string? Status { get; set; }
            public string? Direction { get; set; }
            public DateTime ReceivedAt { get; set; }
            public DateTime? ProcessedAt { get; set; }
            public string? RawXml { get; set; }
        }

        public class BankTransaction
        {
            public string TransactionId { get; set; } = string.Empty;
            public string AccountId { get; set; } = string.Empty;
            public string? Iban { get; set; }
            public decimal Amount { get; set; }
            public string Currency { get; set; } = "USD";
            public string? Type { get; set; }
            public string? Status { get; set; }
            public DateTime BookingDate { get; set; }
            public DateTime? ValueDate { get; set; }
            public string? Reference { get; set; }
            public string? EndToEndId { get; set; }
            public string? CounterpartyName { get; set; }
            public string? CounterpartyAccount { get; set; }
            public string? CounterpartyBic { get; set; }
            public string? RemittanceInfo { get; set; }
            public string? BankReference { get; set; }
        }

        public class BankAccountBalance
        {
            public string AccountId { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal BookedBalance { get; set; }
            public decimal PendingBalance { get; set; }
            public string Currency { get; set; } = "USD";
            public DateTime AsOf { get; set; } = DateTime.UtcNow;
        }

    public class BankStatement
    {
        public string StatementId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public decimal OpeningBalance { get; set; }
        public decimal ClosingBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public List<BankTransaction> Transactions { get; set; } = new();
    }

    public class CardTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string ProcessorName { get; set; } = string.Empty;
        public string CardToken { get; set; } = string.Empty;
        public string? AccountId { get; set; }
        public string? PanLastFour { get; set; }
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = string.Empty;
        public string? MerchantName { get; set; }
        public string? MerchantCategory { get; set; }
        public string? MerchantCategoryCode { get; set; }
        public string? MerchantCountry { get; set; }
        public DateTime TransactionDate { get; set; }
        public DateTime? SettlementDate { get; set; }
        public string? AuthorizationCode { get; set; }
        public decimal? OriginalAmount { get; set; }
        public string? OriginalCurrency { get; set; }
        public decimal? ExchangeRate { get; set; }
        public decimal? FeeAmount { get; set; }
        public bool IsInternational { get; set; }
        public bool IsContactless { get; set; }
        public bool IsOnline { get; set; }
        public string? ResponseCode { get; set; }
        public string? RetrievalReference { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

        public class CardBalance
        {
            public string CardToken { get; set; } = string.Empty;
            public decimal AvailableBalance { get; set; }
            public decimal CurrentBalance { get; set; }
            public decimal? PendingBalance { get; set; }
            public decimal PendingAmount { get; set; }
            public decimal? CreditLimit { get; set; }
            public string Currency { get; set; } = "USD";
            public DateTime AsOf { get; set; } = DateTime.UtcNow;
        }

    public class AuditLogEntry
    {
        public string LogId { get; set; } = string.Empty;
        public string? EntityType { get; set; }
        public string? EntityId { get; set; }
        public string? Action { get; set; }
        public string? ActorId { get; set; }
        public string? ActorType { get; set; }
        public DateTime Timestamp { get; set; }
        public string? TransactionId { get; set; }
        public string? AccountId { get; set; }
        public string? OldValues { get; set; }
        public string? NewValues { get; set; }
        public string? Metadata { get; set; }
        public string? IpAddress { get; set; }
        public string? UserAgent { get; set; }
        public string? CorrelationId { get; set; }
        public string? SessionId { get; set; }
    }
}
