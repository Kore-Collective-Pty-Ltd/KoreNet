using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class BondCessionRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string FromBeneficiary { get; set; } = string.Empty;
        public string ToBeneficiary { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
    }

    public class BondCessionResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string NewBeneficiary { get; set; } = string.Empty;
        public DateTime CessionDate { get; set; }
        public string CessionId { get; set; } = string.Empty;
    }

    public class BondDrawdownRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
        public decimal? Percentage { get; set; }
        public string Purpose { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BondDrawdownResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public decimal DrawdownAmount { get; set; }
        public decimal RemainingBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime DrawdownDate { get; set; }
        public string DrawdownId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
    }

    public class BondCallRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string BondKoreID { get; set; } = string.Empty;
        public string CallerKoreID { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
        public decimal CallAmount { get; set; }
        public decimal? Percentage { get; set; }
        public string CallReason { get; set; } = string.Empty;
        public string CalledBy { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string VaultAccountNumber { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string LickSignature { get; set; } = string.Empty;
        public string PurchaseAgreementHash { get; set; } = string.Empty;
    }

    public class BondCallResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string CallKoreID { get; set; } = string.Empty;
        public string TransferID { get; set; } = string.Empty;
        public string MT103Reference { get; set; } = string.Empty;
        public decimal CallAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime CallDate { get; set; }
        public DateTime ProcessedAt { get; set; }
        public string CallId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime EstimatedPayoutDate { get; set; }
        public string PayoutInstructions { get; set; } = string.Empty;
    }

    public class BondReturnRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string ReturnedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BondReturnResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public decimal RefundAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime ReturnDate { get; set; }
        public string ReturnId { get; set; } = string.Empty;
    }

    public class BondCancellationRequest
    {
        public string BondId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string CancelledBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BondCancellationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public DateTime CancellationDate { get; set; }
        public string CancellationId { get; set; } = string.Empty;
        public string Status { get; set; } = "cancelled";
    }

    public class BondVerificationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public bool KoreChainVerified { get; set; }
        public bool LloydsVerified { get; set; }
        public bool BinanceVerified { get; set; }
        public bool LickSignatureValid { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime VerificationDate { get; set; }
        public List<string> VerificationDetails { get; set; } = new List<string>();
    }

    public class BondTokenizationRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal TokenizationPercentage { get; set; } = 100m;
        public string TokenSymbol { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BondTokenizationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string TokenId { get; set; } = string.Empty;
        public string TokenSymbol { get; set; } = string.Empty;
        public decimal TokenAmount { get; set; }
        public string ContractAddress { get; set; } = string.Empty;
        public string BlockchainNetwork { get; set; } = "Binance_Smart_Chain";
        public DateTime TokenizationDate { get; set; }
    }

    public class BondTokenTradeRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal TokenAmount { get; set; }
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal PricePerToken { get; set; }
        public string Currency { get; set; } = "USD";
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BondTokenTradeResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string TradeId { get; set; } = string.Empty;
        public decimal TokenAmount { get; set; }
        public decimal TradeValue { get; set; }
        public string Currency { get; set; } = "USD";
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime TradeDate { get; set; }
    }

    public class BondTokenCashOutRequest
    {
        public string BondId { get; set; } = string.Empty;
        public decimal TokenAmount { get; set; }
        public string WalletAddress { get; set; } = string.Empty;
        public string BankAccount { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class BondTokenCashOutResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string CashOutId { get; set; } = string.Empty;
        public decimal TokenAmount { get; set; }
        public decimal CashAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string TransactionReference { get; set; } = string.Empty;
        public DateTime CashOutDate { get; set; }
        public DateTime EstimatedSettlementDate { get; set; }
    }
}
