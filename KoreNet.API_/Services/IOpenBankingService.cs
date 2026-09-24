using KoreNet.API.Models;
using KoreNet.API.Models.OpenBanking;

namespace KoreNet.API.Services
{
    public interface IOpenBankingService
    {
        Task<IEnumerable<Models.BankAccount>> GetAccountsAsync(string consentId, string region);
        Task<PaymentInitiationResult> InitiatePaymentAsync(PaymentInitiationRequest request, string region);
        Task<PaymentStatus> GetPaymentStatusAsync(string paymentId);
        Task<ConsentAuthorizationResult> AuthorizeConsentAsync(ConsentAuthorizationRequest request, string region);
        Task<TransactionHistory> GetTransactionsAsync(string accountId, string consentId, DateTime? fromDate, DateTime? toDate);
        Task<BalanceInformation> GetBalanceAsync(string accountId, string consentId);
        Task<BankConsent?> ExchangeCodeForTokenAsync(string code, string state);
        Task<IEnumerable<BankConsent>> GetUserConsentsAsync(string userId);
        Task<bool> RevokeConsentAsync(string consentId);
    }

    public interface IRegionalComplianceService
    {
        Task<string> DetectRegionAsync(string consentId);
        Task<ConsentValidationResult> ValidateConsentAsync(string consentId, string region);
        Task<ConsentValidationResult> ValidatePaymentConsentAsync(string consentId, decimal amount, string region);
        Task<RegionalComplianceInfo> GetComplianceInfoAsync(string region);
        Task<bool> ValidateStrongCustomerAuthenticationAsync(string userId, string authMethod, string region);
    }

    public interface ISettlementRelayService
    {
        Task RelayMessageAsync(SettlementMessage message);
        Task<bool> ValidateWebhookSignatureAsync(SettlementWebhookRequest request);
        Task ProcessIncomingSettlementAsync(SettlementWebhookRequest request);
        Task<SettlementStatus> GetSettlementStatusAsync(string settlementReference);
        Task RegisterSettlementEndpointAsync(string region, string endpointUrl, string authToken);
        Task ProcessBankTransferSettlementAsync(SettlementMessage message);
        Task ProcessStripeWebhookAsync(Stripe.Event stripeEvent, string payload);
        
        /// <summary>
        /// Process ABSA OpenBanking webhook for bank payment status updates.
        /// Updates escrow smart contract when bank confirms payment.
        /// </summary>
        Task<AbsaWebhookResult> ProcessAbsaOpenBankingWebhookAsync(AbsaOpenBankingWebhook webhook);
        
        /// <summary>
        /// Validate ABSA OpenBanking webhook signature using LICK authentication.
        /// </summary>
        bool ValidateAbsaWebhookSignature(string payload, string signature, string timestamp);
    }
}
