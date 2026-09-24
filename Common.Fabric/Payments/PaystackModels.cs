using System;
using System.Collections.Generic;

namespace Common.Fabric.Payments
{
    public class PaystackPaymentRequest
    {
        public string Email { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "NGN";
        public string Reference { get; set; } = string.Empty;
        public string CallbackUrl { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public List<string> Channels { get; set; } = new();
        public string SubAccount { get; set; } = string.Empty;
        public decimal? TransactionCharge { get; set; }
        public string Bearer { get; set; } = "account";
    }

    public class PaystackPaymentResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string AuthorizationUrl { get; set; } = string.Empty;
        public string AccessCode { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? PaidAt { get; set; }
        public string Channel { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public PaystackAuthorization? Authorization { get; set; }
        public PaystackCustomer? Customer { get; set; }
    }

    public class PaystackChargeRequest
    {
        public string Email { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string AuthorizationCode { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Currency { get; set; } = "NGN";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PaystackRefundResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string RefundId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime RefundedAt { get; set; }
    }

    public class PaystackTransferRequest
    {
        public string Source { get; set; } = "balance";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "NGN";
        public string Recipient { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PaystackTransferResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string TransferCode { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Recipient { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? TransferredAt { get; set; }
        public string FailureReason { get; set; } = string.Empty;
    }

    public class PaystackBulkTransferResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string BatchCode { get; set; } = string.Empty;
        public int TotalTransfers { get; set; }
        public int SuccessfulTransfers { get; set; }
        public int FailedTransfers { get; set; }
        public List<PaystackTransferResult> Transfers { get; set; } = new();
    }

    public class PaystackRecipientRequest
    {
        public string Type { get; set; } = "nuban";
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string Currency { get; set; } = "NGN";
        public string Description { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PaystackRecipientResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string RecipientCode { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class PaystackVirtualAccountRequest
    {
        public string Customer { get; set; } = string.Empty;
        public string PreferredBank { get; set; } = string.Empty;
        public string SubAccount { get; set; } = string.Empty;
        public bool SplitCode { get; set; }
    }

    public class PaystackVirtualAccountResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class PaystackSubscriptionRequest
    {
        public string Customer { get; set; } = string.Empty;
        public string Plan { get; set; } = string.Empty;
        public string Authorization { get; set; } = string.Empty;
        public DateTime? StartDate { get; set; }
    }

    public class PaystackSubscriptionResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string SubscriptionCode { get; set; } = string.Empty;
        public string EmailToken { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime NextPaymentDate { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class PaystackCustomerRequest
    {
        public string Email { get; set; } = string.Empty;
        public string FirstName { get; set; } = string.Empty;
        public string LastName { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PaystackCustomerResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string CustomerCode { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string FirstName { get; set; } = string.Empty;
        public string LastName { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public DateTime CreatedAt { get; set; }
    }

    public class PaystackCustomerValidationResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
    }

    public class PaystackBank
    {
        public string Name { get; set; } = string.Empty;
        public string Code { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public bool IsActive { get; set; }
    }

    public class PaystackAccountValidationResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
    }

    public class PaystackTransactionResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? PaidAt { get; set; }
        public PaystackCustomer? Customer { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PaystackTransactionTimelineResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public List<PaystackTimelineEvent> Timeline { get; set; } = new();
    }

    public class PaystackTimelineEvent
    {
        public string Type { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime Time { get; set; }
    }

    public class PaystackTransactionTotalsResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public decimal TotalVolume { get; set; }
        public int TotalTransactions { get; set; }
        public int PendingTransfers { get; set; }
    }

    public class PaystackWebhookResult
    {
        public bool Success { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, object> Data { get; set; } = new();
    }

    public class PaystackBalanceResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class PaystackBalanceLedgerResult
    {
        public string EntryId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class PaystackDisputeResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string DisputeId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
    }

    public class PaystackSettlementResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime SettlementDate { get; set; }
    }

    public class PaystackMobileMoneyRequest
    {
        public string Email { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "GHS";
        public string MobileNumber { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class PaystackMobileMoneyResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string DisplayText { get; set; } = string.Empty;
    }

    public class PaystackUssdRequest
    {
        public string Email { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "NGN";
        public string Reference { get; set; } = string.Empty;
        public string UssdType { get; set; } = string.Empty;
    }

    public class PaystackUssdResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string UssdCode { get; set; } = string.Empty;
        public string DisplayText { get; set; } = string.Empty;
    }

    public class PaystackComplianceResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public List<string> ComplianceChecks { get; set; } = new();
        public Dictionary<string, bool> CheckResults { get; set; } = new();
    }

    public class PaystackAuditResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public List<PaystackAuditEntry> AuditTrail { get; set; } = new();
    }

    public class PaystackAuditEntry
    {
        public string Action { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, string> Details { get; set; } = new();
    }

    public class PaystackAuthorization
    {
        public string AuthorizationCode { get; set; } = string.Empty;
        public string Bin { get; set; } = string.Empty;
        public string Last4 { get; set; } = string.Empty;
        public string ExpMonth { get; set; } = string.Empty;
        public string ExpYear { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public string Brand { get; set; } = string.Empty;
        public bool Reusable { get; set; }
    }

    public class PaystackCustomer
    {
        public string CustomerCode { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string FirstName { get; set; } = string.Empty;
        public string LastName { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
    }
}
