using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Security;
using KoreNet.API.Models;
using KoreNet.API.Services;

namespace KoreNet.API.Services
{
    public interface IInfinityAccountDrawdownService
    {
        Task<InfinityDrawdownResult> ExecuteMultiCurrencyDrawdownAsync(
            string infinityAccountId,
            List<CurrencyDrawdown> drawdowns);
    }

    public class InfinityAccountDrawdownService : IInfinityAccountDrawdownService
    {
        private readonly IVaultWithdrawalService _vaultWithdrawal;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<InfinityAccountDrawdownService> _logger;
        private readonly IEncryptionService _encryption;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IKoreEventHubPublisher _eventHub;

        private const int MaxRetries = 3;

        public InfinityAccountDrawdownService(
            IVaultWithdrawalService vaultWithdrawal,
            IAuditTrail auditTrail,
            ILogger<InfinityAccountDrawdownService> logger,
            IEncryptionService encryption,
            IHttpClientFactory httpClientFactory,
            IKoreEventHubPublisher eventHub)
        {
            _vaultWithdrawal = vaultWithdrawal;
            _auditTrail = auditTrail;
            _logger = logger;
            _encryption = encryption;
            _httpClientFactory = httpClientFactory;
            _eventHub = eventHub;
        }

        public async Task<InfinityDrawdownResult> ExecuteMultiCurrencyDrawdownAsync(
            string infinityAccountId,
            List<CurrencyDrawdown> drawdowns)
        {
            var drawdownId = $"DD-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var result = new InfinityDrawdownResult
            {
                DrawdownId = drawdownId,
                InfinityAccountId = infinityAccountId,
                StartTime = DateTime.UtcNow,
                Drawdowns = new List<DrawdownTransactionResult>()
            };

            try
            {
                _logger.LogInformation("Starting infinity account multi-currency drawdown: {DrawdownId}", drawdownId);

                await _auditTrail.LogAsync("InfinityDrawdownInitiated", new
                {
                    drawdownId,
                    infinityAccountId,
                    currencyCount = drawdowns.Count,
                    currencies = string.Join(", ", drawdowns.ConvertAll(d => $"{d.Amount} {d.Currency}")),
                    timestamp = DateTime.UtcNow
                });

                var drawdownTasks = new List<Task<DrawdownTransactionResult>>();
                foreach (var drawdown in drawdowns)
                {
                    drawdownTasks.Add(ExecuteSingleCurrencyDrawdownAsync(infinityAccountId, drawdown, drawdownId));
                }

                var drawdownResults = await Task.WhenAll(drawdownTasks);
                result.Drawdowns.AddRange(drawdownResults);

                result.Success = result.Drawdowns.TrueForAll(d => d.Success);
                result.CompletedTime = DateTime.UtcNow;
                result.TotalProcessingTime = (result.CompletedTime - result.StartTime).TotalSeconds;

                await _auditTrail.LogAsync("InfinityDrawdownCompleted", new
                {
                    drawdownId,
                    infinityAccountId,
                    success = result.Success,
                    successfulDrawdowns = result.Drawdowns.FindAll(d => d.Success).Count,
                    totalDrawdowns = result.Drawdowns.Count,
                    processingTime = result.TotalProcessingTime,
                    timestamp = DateTime.UtcNow
                });

                await _eventHub.SendAsync(
                    "settlement-events",
                    drawdownId,
                    JsonSerializer.Serialize(new
                    {
                        drawdownId,
                        infinityAccountId,
                        success = result.Success,
                        successfulDrawdowns = result.Drawdowns.FindAll(d => d.Success).Count,
                        totalDrawdowns = result.Drawdowns.Count,
                        processingTimeSecs = result.TotalProcessingTime,
                        completedAt = result.CompletedTime
                    }),
                    CancellationToken.None);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Infinity account drawdown failed: {DrawdownId}", drawdownId);

                await _eventHub.SendAsync(
                    "settlement-events",
                    drawdownId,
                    JsonSerializer.Serialize(new
                    {
                        drawdownId,
                        infinityAccountId,
                        success = false,
                        error = ex.Message,
                        failedAt = DateTime.UtcNow
                    }),
                    CancellationToken.None).ConfigureAwait(false);

                throw;
            }
        }

        private async Task<DrawdownTransactionResult> ExecuteSingleCurrencyDrawdownAsync(
            string infinityAccountId,
            CurrencyDrawdown drawdown,
            string parentDrawdownId)
        {
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var result = new DrawdownTransactionResult
            {
                TransactionId = transactionId,
                Currency = drawdown.Currency,
                Amount = drawdown.Amount,
                DestinationAddress = drawdown.DestinationAddress,
                StartTime = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("Executing {Currency} drawdown: {Amount} to {Address}", 
                    drawdown.Currency, drawdown.Amount, drawdown.DestinationAddress);

                var vaultId = $"{infinityAccountId}-{drawdown.Currency.ToLower()}";

                CryptoWithdrawalResult withdrawalResult;

                if (drawdown.Currency.ToUpper() == "BTC" || drawdown.Currency.ToUpper() == "BITCOIN")
                {
                    withdrawalResult = await _vaultWithdrawal.WithdrawCryptoAsync(
                        vaultId: vaultId,
                        cryptocurrency: "BTC",
                        amount: drawdown.Amount,
                        destinationAddress: drawdown.DestinationAddress,
                        network: "mainnet",
                        priority: "high", // T+0 requires high priority
                        memo: $"Infinity drawdown: {parentDrawdownId}",
                        idempotencyKey: transactionId,
                        bypassBitcoinCore: false,
                        useHotWallet: false,
                        approvalRequestId: drawdown.ApprovalRequestId);
                }
                else if (drawdown.Currency.ToUpper() == "ETH" || drawdown.Currency.ToUpper() == "ETHEREUM")
                {
                    withdrawalResult = await _vaultWithdrawal.WithdrawCryptoAsync(
                        vaultId: vaultId,
                        cryptocurrency: "ETH",
                        amount: drawdown.Amount,
                        destinationAddress: drawdown.DestinationAddress,
                        network: "mainnet",
                        priority: "high",
                        memo: $"Infinity drawdown: {parentDrawdownId}",
                        idempotencyKey: transactionId,
                        bypassBitcoinCore: false,
                        useHotWallet: false,
                        approvalRequestId: drawdown.ApprovalRequestId);
                }
                else if (drawdown.Currency.ToUpper() == "USDT")
                {
                    withdrawalResult = await _vaultWithdrawal.WithdrawCryptoAsync(
                        vaultId: vaultId,
                        cryptocurrency: "USDT",
                        amount: drawdown.Amount,
                        destinationAddress: drawdown.DestinationAddress,
                        network: drawdown.Network ?? "TRC20", // Default to TRC20 for USDT
                        priority: "high",
                        memo: $"Infinity drawdown: {parentDrawdownId}",
                        idempotencyKey: transactionId,
                        bypassBitcoinCore: false,
                        useHotWallet: false,
                        approvalRequestId: drawdown.ApprovalRequestId);
                }
                else
                {
                    _logger.LogWarning("Currency {Currency} not natively supported, converting via FX bridge", drawdown.Currency);
                    return await ExecuteFxBridgeDrawdownInternalAsync(drawdown);
                }

                result.Success = withdrawalResult.Success;
                result.TransactionHash = withdrawalResult.TxHash;
                result.Status = withdrawalResult.Status;
                result.Error = withdrawalResult.ErrorMessage;
                result.CompletedTime = DateTime.UtcNow;

                await _auditTrail.LogAsync("InfinityDrawdownTransaction", new
                {
                    transactionId,
                    parentDrawdownId,
                    currency = drawdown.Currency,
                    amount = drawdown.Amount,
                    destinationAddress = drawdown.DestinationAddress,
                    txHash = result.TransactionHash,
                    success = result.Success,
                    timestamp = DateTime.UtcNow
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Single currency drawdown failed: {Currency} {Amount}");
                throw;
            }
        }

        private async Task<DrawdownTransactionResult> ExecuteFxBridgeDrawdownInternalAsync(CurrencyDrawdown drawdown)
        {
            var transactionId = $"FX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var result = new DrawdownTransactionResult
            {
                TransactionId = transactionId,
                Currency = drawdown.Currency,
                Amount = drawdown.Amount,
                DestinationAddress = drawdown.DestinationAddress,
                StartTime = DateTime.UtcNow
            };

            var requestPayload = JsonSerializer.Serialize(new
            {
                transactionId,
                currency = drawdown.Currency,
                amount = drawdown.Amount,
                destinationAccount = drawdown.DestinationAddress,
                network = drawdown.Network,
                transferType = "FIAT_DRAWDOWN",
                settlementType = "T0",
                idempotencyKey = transactionId
            });

            Exception? lastException = null;
            for (int attempt = 1; attempt <= MaxRetries; attempt++)
            {
                try
                {
                    var client = _httpClientFactory.CreateClient("FxBridge");
                    var content = new StringContent(requestPayload, Encoding.UTF8, "application/json");
                    var response = await client.PostAsync("drawdown/execute", content);

                    if (!response.IsSuccessStatusCode)
                    {
                        var errorBody = await response.Content.ReadAsStringAsync();
                        throw new InvalidOperationException(
                            $"FX bridge rejected {drawdown.Currency} drawdown {transactionId}: HTTP {(int)response.StatusCode} — {errorBody}");
                    }

                    var responseBody = await response.Content.ReadAsStringAsync();
                    using var doc = JsonDocument.Parse(responseBody);
                    var root = doc.RootElement;

                    result.Success = true;
                    result.TransactionHash = root.TryGetProperty("transactionHash", out var txHash) ? txHash.GetString() ?? transactionId : transactionId;
                    result.Status = root.TryGetProperty("status", out var status) ? status.GetString() ?? "COMPLETED" : "COMPLETED";
                    result.CompletedTime = DateTime.UtcNow;

                    _logger.LogInformation("FX bridge drawdown succeeded: {TransactionId} {Currency} {Amount}",
                        transactionId, drawdown.Currency, drawdown.Amount);
                    return result;
                }
                catch (Exception ex) when (ex is HttpRequestException || ex is TaskCanceledException || ex is InvalidOperationException)
                {
                    lastException = ex;
                    _logger.LogWarning(ex, "FX bridge drawdown attempt {Attempt}/{MaxRetries} failed for {Currency} {Amount}",
                        attempt, MaxRetries, drawdown.Currency, drawdown.Amount);

                    if (attempt < MaxRetries)
                    {
                        var delay = TimeSpan.FromSeconds(Math.Pow(2, attempt - 1)); // 1s, 2s, 4s
                        await Task.Delay(delay);
                    }
                }
            }

            result.Success = false;
            result.Error = lastException?.Message ?? "FX bridge drawdown failed after all retries";
            result.CompletedTime = DateTime.UtcNow;

            throw new InvalidOperationException(
                $"FX bridge drawdown failed after {MaxRetries} attempts for {drawdown.Currency} {drawdown.Amount}: {lastException?.Message}",
                lastException);
        }
    }

    public class CurrencyDrawdown
    {
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string? Network { get; set; }

        /// <summary>Approved maker-checker request authorising exactly this drawdown leg.</summary>
        public string? ApprovalRequestId { get; set; }
    }

    public class InfinityDrawdownResult
    {
        public string DrawdownId { get; set; } = string.Empty;
        public string InfinityAccountId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Error { get; set; } = string.Empty;
        public DateTime StartTime { get; set; }
        public DateTime CompletedTime { get; set; }
        public double TotalProcessingTime { get; set; }
        public List<DrawdownTransactionResult> Drawdowns { get; set; } = new List<DrawdownTransactionResult>();
    }

    public class DrawdownTransactionResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime StartTime { get; set; }
        public DateTime CompletedTime { get; set; }
    }
}
