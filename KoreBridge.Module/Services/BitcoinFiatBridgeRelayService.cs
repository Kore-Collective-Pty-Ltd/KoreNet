using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Common.Fabric.Services;
using Common.Fabric.Audit;

namespace KoreBridge.Module.Services
{
    public interface IBitcoinFiatBridgeRelayService
    {
        Task<BridgeTransferResult> InitiateBridgeTransferAsync(BitcoinFiatBridgeTransferRequest request);
        Task<BridgeTransferStatus> GetTransferStatusAsync(string transferId);
        Task<List<BridgeTransferStatus>> GetPendingTransfersAsync();
        Task ProcessReconciliationCycleAsync();
    }

    /// <summary>
    /// Background relay that bridges Bitcoin on-chain activity to the ISO 20022
    /// SWIFT rails. Registered as a <see cref="BackgroundService"/> (singleton
    /// lifetime), so scoped collaborators (<see cref="IAuditTrail"/>,
    /// <see cref="IKoreIdService"/>, <see cref="IIso20022MessageMapper"/>,
    /// <see cref="IUtxoAccountReconciliationService"/>,
    /// <see cref="IDualLayerValidatorService"/>) must be resolved per-operation
    /// through <see cref="IServiceScopeFactory"/>. Injecting them directly
    /// would pin them to the singleton's lifetime (captive-dependency
    /// anti-pattern) — same fix shape applied to <c>PaymentMirrorEventPublisher</c>
    /// (#4428) and <c>KoreEventHubPublisher</c> (#4430).
    /// </summary>
    public class BitcoinFiatBridgeRelayService : BackgroundService, IBitcoinFiatBridgeRelayService
    {
        /// <summary>
        /// Max consecutive <see cref="BridgeStatus.ReconciliationFailed"/> attempts
        /// before a transfer is escalated to terminal <see cref="BridgeStatus.Failed"/>.
        /// Prevents the reconciliation loop from re-dispatching the same failed
        /// transfer every <see cref="_reconciliationInterval"/> indefinitely.
        /// Flagged by Devin Review #3106810949 on merged #4437.
        /// </summary>
        internal const int MaxReconciliationRetries = 3;

        private readonly ILogger<BitcoinFiatBridgeRelayService> _logger;
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ConcurrentDictionary<string, BridgeTransferStatus> _transfers;
        /// <summary>
        /// Tracks transferIds currently being reconciled so the fire-and-forget
        /// <see cref="Task.Run"/> in <see cref="InitiateBridgeTransferAsync"/>
        /// cannot race with <see cref="ProcessReconciliationCycleAsync"/> on
        /// the same transfer. Unsynchronised concurrent writes to
        /// <see cref="BridgeTransferStatus"/> were flagged in Devin Review
        /// #3106810880 on merged #4437.
        /// </summary>
        private readonly ConcurrentDictionary<string, byte> _inFlight;
        private readonly TimeSpan _reconciliationInterval;

        public BitcoinFiatBridgeRelayService(
            ILogger<BitcoinFiatBridgeRelayService> logger,
            IServiceScopeFactory scopeFactory)
        {
            _logger = logger;
            _scopeFactory = scopeFactory;
            _transfers = new ConcurrentDictionary<string, BridgeTransferStatus>();
            _inFlight = new ConcurrentDictionary<string, byte>();
            _reconciliationInterval = TimeSpan.FromSeconds(5); // Configurable
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("Bitcoin-Fiat Bridge Relay Service started");

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ProcessReconciliationCycleAsync();
                    await Task.Delay(_reconciliationInterval, stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    break;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in reconciliation cycle");
                    await Task.Delay(TimeSpan.FromSeconds(10), stoppingToken);
                }
            }

            _logger.LogInformation("Bitcoin-Fiat Bridge Relay Service stopped");
        }

        public async Task<BridgeTransferResult> InitiateBridgeTransferAsync(BitcoinFiatBridgeTransferRequest request)
        {
            var startTime = DateTime.UtcNow;

            await using var scope = _scopeFactory.CreateAsyncScope();
            var sp = scope.ServiceProvider;
            var koreIdService = sp.GetRequiredService<IKoreIdService>();
            var auditTrail = sp.GetRequiredService<IAuditTrail>();
            var iso20022Mapper = sp.GetRequiredService<IIso20022MessageMapper>();

            var transferId = koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await auditTrail.LogAsync("BridgeTransferInitiated", new
            {
                transferId,
                bitcoinTxId = request.BitcoinTxId,
                amount = request.Amount,
                currency = request.Currency,
                direction = request.Direction
            });

            try
            {
                var iso20022Request = new BitcoinFiatBridgeRequest
                {
                    BitcoinTxId = request.BitcoinTxId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SenderAccount = request.SenderAccount,
                    ReceiverAccount = request.ReceiverAccount,
                    SenderBic = request.SenderBic,
                    ReceiverBic = request.ReceiverBic
                };

                var iso20022Message = await iso20022Mapper.MapBitcoinToIso20022Async(iso20022Request);
                var iso20022Xml = await iso20022Mapper.GeneratePacs008XmlAsync(iso20022Message);

                _logger.LogInformation(
                    "Generated ISO 20022 message {MessageId} for Bitcoin TX {TxId}",
                    iso20022Message.MessageId, request.BitcoinTxId);

                var transferStatus = new BridgeTransferStatus
                {
                    TransferId = transferId,
                    BitcoinTxId = request.BitcoinTxId,
                    Uetr = iso20022Message.Uetr,
                    SwiftReference = $"SW{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Direction = request.Direction,
                    SenderAccount = request.SenderAccount,
                    ReceiverAccount = request.ReceiverAccount,
                    Status = BridgeStatus.Initiated,
                    BitcoinConfirmations = 0,
                    SwiftAcknowledged = false,
                    CreatedAt = DateTime.UtcNow,
                    LastUpdated = DateTime.UtcNow,
                    Iso20022MessageId = iso20022Message.MessageId,
                    Iso20022Xml = iso20022Xml
                };

                _transfers[transferId] = transferStatus;

                _ = Task.Run(async () =>
                {
                    try
                    {
                        // Fire-and-forget reconciliation runs in its own scope.
                        await ProcessTransferReconciliationAsync(transferId);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Error processing transfer reconciliation for {TransferId}", transferId);
                    }
                });

                await auditTrail.LogAsync("BridgeTransferCreated", new
                {
                    transferId,
                    bitcoinTxId = request.BitcoinTxId,
                    uetr = iso20022Message.Uetr,
                    messageId = iso20022Message.MessageId,
                    processingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                });

                return new BridgeTransferResult
                {
                    TransferId = transferId,
                    Success = true,
                    Uetr = iso20022Message.Uetr,
                    Iso20022MessageId = iso20022Message.MessageId,
                    Message = "Bridge transfer initiated successfully",
                    ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error initiating bridge transfer for Bitcoin TX {TxId}", request.BitcoinTxId);
                throw;
            }
        }

        public Task<BridgeTransferStatus> GetTransferStatusAsync(string transferId)
        {
            return Task.FromResult(
                _transfers.TryGetValue(transferId, out var status) ? status : null!);
        }

        public Task<List<BridgeTransferStatus>> GetPendingTransfersAsync()
        {
            // Exclude terminal statuses (Completed, Failed) and exhausted-retry
            // ReconciliationFailed so the periodic loop doesn't re-dispatch the
            // same permanently-failing transfer forever. Transfers that have
            // reached MaxReconciliationRetries are escalated to Failed inside
            // ProcessTransferReconciliationAsync, so this filter is just
            // defence-in-depth against any transient race.
            var pending = _transfers.Values
                .Where(t =>
                    t.Status != BridgeStatus.Completed &&
                    t.Status != BridgeStatus.Failed &&
                    !(t.Status == BridgeStatus.ReconciliationFailed &&
                      t.ReconciliationRetryCount >= MaxReconciliationRetries))
                .ToList();
            return Task.FromResult(pending);
        }

        public async Task ProcessReconciliationCycleAsync()
        {
            var pendingTransfers = await GetPendingTransfersAsync();

            if (pendingTransfers.Count == 0)
            {
                return;
            }

            _logger.LogInformation("Processing reconciliation cycle for {Count} pending transfers", pendingTransfers.Count);

            foreach (var transfer in pendingTransfers)
            {
                try
                {
                    await ProcessTransferReconciliationAsync(transfer.TransferId);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error reconciling transfer {TransferId}", transfer.TransferId);
                }
            }
        }

        private async Task ProcessTransferReconciliationAsync(string transferId)
        {
            if (!_transfers.TryGetValue(transferId, out var transfer))
            {
                return;
            }

            // Serialise reconciliation for a given transferId. Prevents the
            // fire-and-forget Task.Run in InitiateBridgeTransferAsync from
            // racing the periodic ProcessReconciliationCycleAsync on the same
            // BridgeTransferStatus instance (the status is mutable and its
            // writes are not individually atomic).
            if (!_inFlight.TryAdd(transferId, 0))
            {
                _logger.LogDebug(
                    "Skipping concurrent reconciliation for transfer {TransferId} (another thread holds the in-flight slot)",
                    transferId);
                return;
            }

            try
            {
                await ProcessTransferReconciliationCoreAsync(transferId, transfer);
            }
            finally
            {
                _inFlight.TryRemove(transferId, out _);
            }
        }

        private async Task ProcessTransferReconciliationCoreAsync(string transferId, BridgeTransferStatus transfer)
        {
            _logger.LogDebug("Processing reconciliation for transfer {TransferId}", transferId);

            await using var scope = _scopeFactory.CreateAsyncScope();
            var sp = scope.ServiceProvider;
            var dualValidator = sp.GetRequiredService<IDualLayerValidatorService>();
            var utxoReconciliation = sp.GetRequiredService<IUtxoAccountReconciliationService>();
            var auditTrail = sp.GetRequiredService<IAuditTrail>();

            var validationRequest = new DualValidationRequest
            {
                BitcoinTxId = transfer.BitcoinTxId,
                Uetr = transfer.Uetr,
                SwiftReference = transfer.SwiftReference,
                RequiredConfirmations = 3
            };

            var validationResult = await dualValidator.ValidateBothLayersAsync(validationRequest);

            transfer.BitcoinConfirmations = validationResult.BitcoinResult?.Confirmations ?? 0;
            transfer.SwiftAcknowledged = validationResult.SwiftResult?.IsValid ?? false;
            transfer.LastUpdated = DateTime.UtcNow;

            if (validationResult.IsValid)
            {
                transfer.Status = BridgeStatus.Validated;

                _logger.LogInformation(
                    "Transfer {TransferId} validated successfully. Bitcoin confirmations: {Confirmations}, SWIFT acknowledged: {SwiftAck}",
                    transferId, transfer.BitcoinConfirmations, transfer.SwiftAcknowledged);

                var reconciliationRequest = new UtxoReconciliationRequest
                {
                    BitcoinTxId = transfer.BitcoinTxId,
                    OutputIndex = 0, // Assuming first output
                    TargetAccountId = transfer.Direction == "BTC_TO_FIAT"
                        ? transfer.ReceiverAccount
                        : transfer.SenderAccount,
                    Amount = transfer.Amount,
                    Confirmations = transfer.BitcoinConfirmations,
                    Uetr = transfer.Uetr
                };

                var reconciliationResult = await utxoReconciliation.ReconcileUtxoToAccountAsync(reconciliationRequest);

                if (reconciliationResult.Success)
                {
                    transfer.Status = BridgeStatus.Completed;
                    transfer.CompletedAt = DateTime.UtcNow;

                    await auditTrail.LogAsync("BridgeTransferCompleted", new
                    {
                        transferId,
                        bitcoinTxId = transfer.BitcoinTxId,
                        uetr = transfer.Uetr,
                        reconciliationId = reconciliationResult.ReconciliationId,
                        accountBalance = reconciliationResult.AccountState?.Balance ?? 0
                    });

                    _logger.LogInformation(
                        "Transfer {TransferId} completed successfully. Reconciliation ID: {ReconciliationId}",
                        transferId, reconciliationResult.ReconciliationId);
                }
                else
                {
                    transfer.Status = BridgeStatus.ReconciliationFailed;
                    transfer.ErrorMessage = reconciliationResult.Message;
                    transfer.ReconciliationRetryCount++;

                    if (transfer.ReconciliationRetryCount >= MaxReconciliationRetries)
                    {
                        transfer.Status = BridgeStatus.Failed;

                        await auditTrail.LogAsync("BridgeTransferFailedMaxRetries", new
                        {
                            transferId,
                            bitcoinTxId = transfer.BitcoinTxId,
                            uetr = transfer.Uetr,
                            retries = transfer.ReconciliationRetryCount,
                            lastError = reconciliationResult.Message
                        });

                        _logger.LogError(
                            "Transfer {TransferId} exceeded max reconciliation retries ({Retries}) and was escalated to Failed. Last error: {Message}",
                            transferId, transfer.ReconciliationRetryCount, reconciliationResult.Message);
                    }
                    else
                    {
                        _logger.LogWarning(
                            "Transfer {TransferId} reconciliation failed (attempt {Retry}/{Max}): {Message}",
                            transferId, transfer.ReconciliationRetryCount, MaxReconciliationRetries, reconciliationResult.Message);
                    }
                }
            }
            else
            {
                if (validationResult.BitcoinResult?.IsValid == false)
                {
                    transfer.Status = BridgeStatus.PendingBitcoinConfirmations;
                }
                else if (validationResult.SwiftResult?.IsValid == false)
                {
                    transfer.Status = BridgeStatus.PendingSwiftAck;
                }

                _logger.LogDebug(
                    "Transfer {TransferId} validation incomplete. Status: {Status}",
                    transferId, transfer.Status);
            }
        }
    }

    public class BitcoinFiatBridgeTransferRequest
    {
        public string BitcoinTxId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Direction { get; set; } = "BTC_TO_FIAT"; // or FIAT_TO_BTC
        public string SenderAccount { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public string SenderBic { get; set; } = string.Empty;
        public string ReceiverBic { get; set; } = string.Empty;
    }

    public class BridgeTransferResult
    {
        public string TransferId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string Iso20022MessageId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public double ProcessingTimeMs { get; set; }
    }

    public class BridgeTransferStatus
    {
        public string TransferId { get; set; } = string.Empty;
        public string BitcoinTxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string SwiftReference { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Direction { get; set; } = string.Empty;
        public BridgeStatus Status { get; set; }
        public int BitcoinConfirmations { get; set; }
        public bool SwiftAcknowledged { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastUpdated { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Iso20022MessageId { get; set; } = string.Empty;
        public string Iso20022Xml { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;

        /// <summary>
        /// Consecutive reconciliation attempts that have returned failure. Incremented
        /// each time <see cref="BitcoinFiatBridgeRelayService"/> observes a failed
        /// <c>IUtxoAccountReconciliationService.ReconcileUtxoToAccountAsync</c>
        /// response. When it reaches
        /// <see cref="BitcoinFiatBridgeRelayService.MaxReconciliationRetries"/> the
        /// transfer is escalated to terminal <see cref="BridgeStatus.Failed"/>.
        /// </summary>
        public int ReconciliationRetryCount { get; set; }
    }

    public enum BridgeStatus
    {
        Initiated,
        PendingBitcoinConfirmations,
        PendingSwiftAck,
        Validated,
        ReconciliationFailed,
        Completed,
        Failed
    }
}
