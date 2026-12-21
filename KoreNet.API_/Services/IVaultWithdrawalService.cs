using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IVaultWithdrawalService
    {
        Task<VaultWithdrawalResult> ExecuteWithdrawalAsync(
            string vaultId,
            decimal amount,
            string currency,
            string beneficiaryAccount,
            string beneficiaryName,
            string reference,
            string? reservationId = null);

        Task<CryptoWithdrawalResult> WithdrawCryptoAsync(
            string vaultId,
            string cryptocurrency,
            decimal amount,
            string destinationAddress,
            string network,
            string priority,
            string memo,
            string idempotencyKey,
            bool bypassBitcoinCore,
            bool useHotWallet,
            string? approvalRequestId = null);

        Task<WithdrawalStatus> GetWithdrawalStatusAsync(string txId);
    }

    public class CryptoWithdrawalResult
    {
        /// <summary>Status returned when the maker-checker approval gate refuses the withdrawal — nothing was broadcast or debited.</summary>
        public const string ApprovalRefusedStatus = "approval_refused";

        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string TxHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public string ErrorDetails { get; set; } = string.Empty;
    }

    public class WithdrawalStatus
    {
        public string Status { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public string Timestamp { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }
}
