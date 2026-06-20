using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface IErc20WithdrawalService
    {
        Erc20AddressValidationResult ValidateErc20Address(string address);

        Task<GasEstimateResult> EstimateGasAsync(
            string asset,
            decimal amount,
            string destinationAddress,
            string gasStrategy,
            CancellationToken ct = default);

        Task<Erc20WithdrawalResponse> ExecuteWithdrawalAsync(
            Erc20WithdrawalRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Direct ERC20 withdrawal for internal auto-execute operations.
        /// Bypasses external exchange API and uses internal liquidity bridge.
        /// </summary>
        Task<Erc20WithdrawalResponse> DirectExecuteWithdrawalAsync(
            Erc20WithdrawalRequest request,
            CancellationToken ct = default);

        Task<Erc20ConfirmationResult> WaitForConfirmationsAsync(
            string txId,
            int requiredConfirmations,
            TimeSpan timeout,
            CancellationToken ct = default);

        Task<Erc20TransactionStatus> GetTransactionStatusAsync(
            string txId,
            CancellationToken ct = default);
    }

    public class Erc20ConfirmationResult
    {
        public bool Success { get; set; }
        public string? TxId { get; set; }
        public int Confirmations { get; set; }
        public long? BlockNumber { get; set; }
        public string? BlockHash { get; set; }
        public decimal? ActualGasUsd { get; set; }
        public DateTime? ConfirmedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class Erc20TransactionStatus
    {
        public bool Success { get; set; }
        public string? TxId { get; set; }
        public string Status { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public long? BlockNumber { get; set; }
        public string? BlockHash { get; set; }
        public decimal? GasUsed { get; set; }
        public decimal? GasPrice { get; set; }
        public decimal? ActualGasUsd { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
