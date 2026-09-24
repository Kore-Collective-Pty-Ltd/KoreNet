using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    /// <summary>
    /// Request model for FNB eWallet transfer
    /// </summary>
    public class FnbEWalletRequest
    {
        /// <summary>
        /// Recipient's cellphone number (South African format: 0821234567 or +27821234567)
        /// </summary>
        public string Cellphone { get; set; } = string.Empty;

        /// <summary>
        /// Amount to send in ZAR (minimum R50, maximum R3000)
        /// </summary>
        public decimal Amount { get; set; }

        /// <summary>
        /// Reference/message for the transaction
        /// </summary>
        public string Reference { get; set; } = string.Empty;

        /// <summary>
        /// Optional: Recipient's name for display purposes
        /// </summary>
        public string? RecipientName { get; set; }

        /// <summary>
        /// Source vault ID for the funds
        /// </summary>
        public string? SourceVaultId { get; set; }

        /// <summary>
        /// Optional: Sender's name to display in SMS
        /// </summary>
        public string? SenderName { get; set; }

        /// <summary>
        /// Optional: Additional metadata
        /// </summary>
        public Dictionary<string, string>? Metadata { get; set; }
    }

    /// <summary>
    /// Result model for FNB eWallet operations
    /// </summary>
    public class FnbEWalletResult
    {
        /// <summary>
        /// Whether the operation was successful
        /// </summary>
        public bool Success { get; set; }

        /// <summary>
        /// KoreNet operation ID
        /// </summary>
        public string OperationId { get; set; } = string.Empty;

        /// <summary>
        /// External transaction ID from FNB or payment provider
        /// </summary>
        public string? TransactionId { get; set; }

        /// <summary>
        /// Voucher code for ATM withdrawal (if available)
        /// </summary>
        public string? VoucherCode { get; set; }

        /// <summary>
        /// Human-readable message
        /// </summary>
        public string Message { get; set; } = string.Empty;

        /// <summary>
        /// Recipient cellphone number
        /// </summary>
        public string? Cellphone { get; set; }

        /// <summary>
        /// Amount sent
        /// </summary>
        public decimal Amount { get; set; }

        /// <summary>
        /// Transaction reference
        /// </summary>
        public string? Reference { get; set; }

        /// <summary>
        /// Payment channel used (FNB_OPEN_BANKING, PAYSTACK_TRANSFER, etc.)
        /// </summary>
        public string? Channel { get; set; }

        /// <summary>
        /// Transaction status (PENDING, SUCCESS, FAILED, CANCELLED, WITHDRAWN)
        /// </summary>
        public string? Status { get; set; }

        /// <summary>
        /// Whether the eWallet has been withdrawn by the recipient
        /// </summary>
        public bool IsWithdrawn { get; set; }

        /// <summary>
        /// When the transaction was processed
        /// </summary>
        public DateTime? ProcessedAt { get; set; }

        /// <summary>
        /// When the eWallet expires (typically 30 days)
        /// </summary>
        public DateTime? ExpiresAt { get; set; }

        /// <summary>
        /// Any error details
        /// </summary>
        public string? ErrorCode { get; set; }

        /// <summary>
        /// Additional response data
        /// </summary>
        public Dictionary<string, object>? AdditionalData { get; set; }
    }
}
