using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Payments
{
    /// <summary>
    /// </summary>
    public interface IPaystackService
    {
        Task<PaystackPaymentResult> InitializePaymentAsync(PaystackPaymentRequest request, CancellationToken ct = default);
        Task<PaystackPaymentResult> VerifyPaymentAsync(string reference, CancellationToken ct = default);
        Task<PaystackPaymentResult> ChargeAuthorizationAsync(PaystackChargeRequest request, CancellationToken ct = default);
        Task<PaystackRefundResult> RefundPaymentAsync(string reference, decimal? amount, CancellationToken ct = default);
        
        Task<PaystackTransferResult> InitiateTransferAsync(PaystackTransferRequest request, CancellationToken ct = default);
        Task<PaystackTransferResult> VerifyTransferAsync(string transferCode, CancellationToken ct = default);
        Task<PaystackBulkTransferResult> InitiateBulkTransferAsync(List<PaystackTransferRequest> requests, CancellationToken ct = default);
        Task<PaystackTransferResult> FinalizeTransferAsync(string transferCode, string otp, CancellationToken ct = default);
        
        Task<PaystackRecipientResult> CreateTransferRecipientAsync(PaystackRecipientRequest request, CancellationToken ct = default);
        Task<PaystackRecipientResult> UpdateTransferRecipientAsync(string recipientCode, PaystackRecipientRequest request, CancellationToken ct = default);
        Task<bool> DeleteTransferRecipientAsync(string recipientCode, CancellationToken ct = default);
        Task<List<PaystackRecipientResult>> ListTransferRecipientsAsync(int page = 1, int perPage = 50, CancellationToken ct = default);
        
        Task<PaystackVirtualAccountResult> CreateVirtualAccountAsync(PaystackVirtualAccountRequest request, CancellationToken ct = default);
        Task<List<PaystackVirtualAccountResult>> ListVirtualAccountsAsync(string customerId, CancellationToken ct = default);
        Task<PaystackVirtualAccountResult> GetVirtualAccountAsync(string accountId, CancellationToken ct = default);
        
        Task<PaystackSubscriptionResult> CreateSubscriptionAsync(PaystackSubscriptionRequest request, CancellationToken ct = default);
        Task<PaystackSubscriptionResult> GetSubscriptionAsync(string subscriptionCode, CancellationToken ct = default);
        Task<bool> EnableSubscriptionAsync(string subscriptionCode, string emailToken, CancellationToken ct = default);
        Task<bool> DisableSubscriptionAsync(string subscriptionCode, string emailToken, CancellationToken ct = default);
        
        Task<PaystackCustomerResult> CreateCustomerAsync(PaystackCustomerRequest request, CancellationToken ct = default);
        Task<PaystackCustomerResult> GetCustomerAsync(string customerCode, CancellationToken ct = default);
        Task<PaystackCustomerResult> UpdateCustomerAsync(string customerCode, PaystackCustomerRequest request, CancellationToken ct = default);
        Task<PaystackCustomerValidationResult> ValidateCustomerAsync(string customerCode, string accountNumber, string bankCode, CancellationToken ct = default);
        
        Task<List<PaystackBank>> ListBanksAsync(string country = "NG", CancellationToken ct = default);
        Task<PaystackAccountValidationResult> ValidateAccountAsync(string accountNumber, string bankCode, CancellationToken ct = default);
        
        Task<PaystackTransactionResult> GetTransactionAsync(string transactionId, CancellationToken ct = default);
        Task<List<PaystackTransactionResult>> ListTransactionsAsync(DateTime? from = null, DateTime? to = null, int page = 1, int perPage = 50, CancellationToken ct = default);
        Task<PaystackTransactionTimelineResult> GetTransactionTimelineAsync(string transactionId, CancellationToken ct = default);
        Task<PaystackTransactionTotalsResult> GetTransactionTotalsAsync(DateTime? from = null, DateTime? to = null, CancellationToken ct = default);
        
        Task<bool> VerifyWebhookSignatureAsync(string signature, string payload, CancellationToken ct = default);
        Task<PaystackWebhookResult> ProcessWebhookAsync(string eventType, string payload, CancellationToken ct = default);
        
        Task<PaystackBalanceResult> GetBalanceAsync(CancellationToken ct = default);
        Task<List<PaystackBalanceLedgerResult>> GetBalanceLedgerAsync(DateTime? from = null, DateTime? to = null, CancellationToken ct = default);
        
        Task<PaystackDisputeResult> GetDisputeAsync(string disputeId, CancellationToken ct = default);
        Task<List<PaystackDisputeResult>> ListDisputesAsync(DateTime? from = null, DateTime? to = null, CancellationToken ct = default);
        Task<PaystackDisputeResult> UpdateDisputeAsync(string disputeId, string resolution, CancellationToken ct = default);
        
        Task<List<PaystackSettlementResult>> ListSettlementsAsync(DateTime? from = null, DateTime? to = null, CancellationToken ct = default);
        Task<PaystackSettlementResult> GetSettlementAsync(string settlementId, CancellationToken ct = default);
        
        Task<PaystackMobileMoneyResult> InitializeMobileMoneyAsync(PaystackMobileMoneyRequest request, CancellationToken ct = default);
        Task<PaystackMobileMoneyResult> VerifyMobileMoneyAsync(string reference, CancellationToken ct = default);
        
        Task<PaystackUssdResult> InitializeUssdAsync(PaystackUssdRequest request, CancellationToken ct = default);
        
        Task<PaystackComplianceResult> ValidateComplianceAsync(string transactionId, CancellationToken ct = default);
        Task<PaystackAuditResult> GetAuditTrailAsync(string transactionId, CancellationToken ct = default);
        Task<bool> EnableTwoFactorAuthAsync(string transferCode, CancellationToken ct = default);
    }
}
