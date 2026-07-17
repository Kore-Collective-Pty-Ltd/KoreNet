using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface ICardZoneService
    {
        Task<CardTokenizationResult> TokenizeCardAsync(CardTokenizationRequest request);
        Task<CardValidationResult> ValidateCardAsync(CardValidationRequest request);
        Task<CardTransactionResult> ProcessCardTransactionAsync(CardZoneTransactionRequest request);
        Task<ThreeDSResult> Process3DSAuthenticationAsync(ThreeDSRequest request);
        Task<PCIComplianceResult> ValidatePCIComplianceAsync(PCIComplianceRequest request);
        Task<CardNetworkResult> RouteToNetworkAsync(CardNetworkRequest request);
        Task<List<CardToken>> GetActiveTokensAsync(string vaultId);
        Task<bool> RevokeTokenAsync(string tokenId, string reason);
    }

    public class CardTokenizationRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryMonth { get; set; } = string.Empty;
        public string ExpiryYear { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CardTokenizationResult
    {
        public string TokenId { get; set; } = string.Empty;
        public string MaskedCardNumber { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public string BIN { get; set; } = string.Empty;
        public string Last4Digits { get; set; } = string.Empty;
        public DateTime TokenCreatedAt { get; set; }
        public DateTime TokenExpiresAt { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class CardValidationRequest
    {
        public string TokenId { get; set; } = string.Empty;
        public string CardNumber { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string MerchantId { get; set; } = string.Empty;
    }

    public class CardValidationResult
    {
        public bool IsValid { get; set; }
        public string ValidationCode { get; set; } = string.Empty;
        public List<string> ValidationErrors { get; set; } = new();
        public CardRiskScore RiskScore { get; set; } = new();
        public bool RequiresAdditionalAuth { get; set; }
    }

    public class CardZoneTransactionRequest
    {
        public string TokenId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string MerchantId { get; set; } = string.Empty;
        public string MerchantName { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public Dictionary<string, object> AdditionalData { get; set; } = new();
    }

    public class CardTransactionResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public string AuthorizationCode { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal AuthorizedAmount { get; set; }
        public DateTime ProcessedAt { get; set; }
        public string NetworkResponse { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class ThreeDSRequest
    {
        public string TokenId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string MerchantId { get; set; } = string.Empty;
        public string ReturnUrl { get; set; } = string.Empty;
        public Dictionary<string, string> BrowserInfo { get; set; } = new();
    }

    public class ThreeDSResult
    {
        public string AuthenticationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string RedirectUrl { get; set; } = string.Empty;
        public string ChallengeRequired { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public bool Success { get; set; }
    }

    public class PCIComplianceRequest
    {
        public string Environment { get; set; } = string.Empty;
        public string DataType { get; set; } = string.Empty;
        public Dictionary<string, object> SecurityContext { get; set; } = new();
    }

    public class PCIComplianceResult
    {
        public bool IsCompliant { get; set; }
        public string ComplianceLevel { get; set; } = string.Empty;
        public List<string> RequiredActions { get; set; } = new();
        public List<string> Violations { get; set; } = new();
        public DateTime AssessedAt { get; set; }
    }

    public class CardNetworkRequest
    {
        public string NetworkType { get; set; } = string.Empty;
        public string BIN { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public Dictionary<string, object> NetworkData { get; set; } = new();
    }

    public class CardNetworkResult
    {
        public string NetworkResponse { get; set; } = string.Empty;
        public string RoutingDecision { get; set; } = string.Empty;
        public decimal ProcessingFee { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class CardToken
    {
        public string TokenId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string MaskedCardNumber { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CardRiskScore
    {
        public decimal Score { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public List<string> RiskFactors { get; set; } = new();
        public bool RequiresManualReview { get; set; }
    }
}
