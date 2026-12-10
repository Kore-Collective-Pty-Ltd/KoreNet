using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using Fabric.Data.Repositories;

namespace KoreNet.API.Services
{
    public interface IUllBroadcastOrchestrator
    {
        Task<UllBroadcastResult> BroadcastAsync(UllBroadcastRequest request, CancellationToken ct = default);
    }

    public class UllBroadcastOrchestrator : IUllBroadcastOrchestrator
    {
        private readonly ILogger<UllBroadcastOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly IULLRepository _ullRepository;
        private readonly IKoreIdService _koreIdService;

        public UllBroadcastOrchestrator(
            ILogger<UllBroadcastOrchestrator> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            IULLRepository ullRepository,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _ullRepository = ullRepository;
            _koreIdService = koreIdService;
        }

        public async Task<UllBroadcastResult> BroadcastAsync(UllBroadcastRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrEmpty(request.KoreId))
            {
                throw new ArgumentException("KoreId is required", nameof(request.KoreId));
            }

            _logger.LogInformation("Broadcasting to ULL: {KoreId}", request.KoreId);

            var result = new UllBroadcastResult
            {
                KoreId = request.KoreId,
                BroadcastedAt = DateTime.UtcNow,
                SystemResults = new List<Models.SystemBroadcastResult>(),
                Errors = new List<string>()
            };

            try
            {
                await _auditTrail.LogAsync("UllBroadcastStarted", new
                {
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    pid = request.Pid,
                    broadcastSystems = request.BroadcastSystems,
                    timestamp = result.BroadcastedAt
                });

                var broadcastSystems = request.BroadcastSystems.Count > 0
                    ? request.BroadcastSystems
                    : new List<string>
                    {
                        "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
                        "KoreSettlement", "BALKC", "KoreLedger", "KoreOracle",
                        "KoreOrchestrator", "ULL"
                    };

                var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr));
                var pid = request.Pid ?? request.KoreId;

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("broadcast_event", $"urn:ull:broadcast:{request.KoreId}", request.KoreId)
                };

                // Anchor first: the durable evidence record is established before any
                // broker message claims it. If the anchor fails nothing is published,
                // so a failed request cannot leave partially-applied side effects.
                try
                {
                    var tamperLockCert = await _ullRepository.AnchorTamperLockAsync(uetr, pid, request.KoreId, artifacts, ct);
                    result.TxHash = tamperLockCert.TxId;
                    result.AnchorType = tamperLockCert.AnchorType;
                    result.ExternallyAnchored = tamperLockCert.ExternallyAnchored;
                    result.AnchorDurable = tamperLockCert.Durable;
                }
                catch (Exception anchorEx)
                {
                    _logger.LogError(anchorEx, "ULL broadcast anchor failed before publish: {KoreId}", request.KoreId);
                    result.Errors.Add($"Blockchain anchor failed (nothing published): {anchorEx.Message}");
                    result.Status = "anchor_failed";
                    result.Success = false;

                    await _auditTrail.LogAsync("UllBroadcastAnchorFailed", new
                    {
                        koreId = request.KoreId,
                        error = anchorEx.Message,
                        timestamp = DateTime.UtcNow
                    });

                    return result;
                }

                foreach (var system in broadcastSystems)
                {
                    var systemResult = await BroadcastToSystemAsync(request, system, result.TxHash, ct);
                    result.SystemResults.Add(systemResult);

                    if (systemResult.Status != "broadcasted")
                    {
                        result.Errors.Add($"Broadcast to {system} {systemResult.Status}: {systemResult.ErrorMessage}");
                    }
                }

                try
                {
                    await _ullRepository.BroadcastAsync(request.KoreId, uetr, pid, result.TxHash, ct);
                }
                catch (Exception repoEx)
                {
                    // Anchor and broker publishes are already applied — report the
                    // persistence failure honestly instead of hiding it behind a 500.
                    _logger.LogError(repoEx, "ULL broadcast repository persist failed after anchor/publish: {KoreId}", request.KoreId);
                    result.Errors.Add($"ULL repository persist failed (anchor + broker legs already applied): {repoEx.Message}");
                }

                result.Status = result.Errors.Count == 0 ? "completed" : "completed_with_errors";
                result.Success = result.Errors.Count == 0;

                await _auditTrail.LogAsync("UllBroadcastCompleted", new
                {
                    koreId = request.KoreId,
                    status = result.Status,
                    systemsBroadcasted = result.SystemResults.Count,
                    txHash = result.TxHash,
                    errors = result.Errors.Count,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("ULL broadcast completed: {KoreId}, Status: {Status}", request.KoreId, result.Status);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ULL broadcast failed: {KoreId}", request.KoreId);
                throw;
            }
        }

        private async Task<Models.SystemBroadcastResult> BroadcastToSystemAsync(
            UllBroadcastRequest request,
            string systemName,
            string? anchorTxHash,
            CancellationToken ct)
        {
            _logger.LogInformation("Broadcasting to system: {SystemName}", systemName);

            var systemResult = new Models.SystemBroadcastResult
            {
                SystemName = systemName,
                BroadcastedAt = DateTime.UtcNow
            };

            try
            {
                var messageId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                systemResult.MessageId = messageId;

                var broadcastData = new
                {
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    pid = request.Pid,
                    anchorTxHash,
                    transactionData = request.TransactionData,
                    includeKyc = request.IncludeKyc,
                    includeAml = request.IncludeAml,
                    includeProofOfReserves = request.IncludeProofOfReserves,
                    includeValidations = request.IncludeValidations,
                    includeCertificates = request.IncludeCertificates,
                    messageId,
                    timestamp = systemResult.BroadcastedAt
                };

                var accepted = await _messageBus.TryPublishAsync(
                    $"korenet.ull.broadcast.{systemName.ToLower()}", broadcastData, messageId);

                if (accepted)
                {
                    systemResult.Status = "broadcasted";
                    systemResult.DeliveryEvidence = "BROKER_PUBLISH_ACCEPTED";
                }
                else
                {
                    // Broker skipped the publish (e.g. missing topic tolerated by
                    // configuration). Nothing was delivered — do not report success.
                    systemResult.Status = "skipped";
                    systemResult.DeliveryEvidence = "PUBLISH_SKIPPED_NOT_DELIVERED";
                    systemResult.ErrorMessage = "Publish skipped by message bus (missing entity tolerated); no broker delivery occurred.";
                }

                await _auditTrail.LogAsync($"UllBroadcastToSystem_{systemName}", new
                {
                    koreId = request.KoreId,
                    systemName,
                    messageId,
                    timestamp = systemResult.BroadcastedAt
                });

                return systemResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast to system: {SystemName}", systemName);

                systemResult.Status = "failed";
                systemResult.DeliveryEvidence = "PUBLISH_FAILED";
                systemResult.ErrorMessage = ex.Message;

                return systemResult;
            }
        }
    }
}
