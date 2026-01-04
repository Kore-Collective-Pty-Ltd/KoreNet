using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Services;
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
                SystemResults = new List<SystemBroadcastResult>(),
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

                foreach (var system in broadcastSystems)
                {
                    var systemResult = await BroadcastToSystemAsync(request, system, ct);
                    result.SystemResults.Add(systemResult);

                    if (systemResult.Status == "failed")
                    {
                        result.Errors.Add($"Broadcast to {system} failed: {systemResult.ErrorMessage}");
                    }
                }

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                var pid = request.Pid ?? request.KoreId;

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("broadcast_event", $"urn:ull:broadcast:{request.KoreId}", request.KoreId)
                };

                var tamperLockCert = await _ullRepository.AnchorTamperLockAsync(uetr, pid, request.KoreId, artifacts, ct);
                result.TxHash = tamperLockCert.TxId;

                await _ullRepository.BroadcastAsync(request.KoreId, uetr, pid, tamperLockCert.TxId, ct);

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
                
                result.Status = "failed";
                result.Success = false;
                result.Errors.Add($"ULL broadcast failed: {ex.Message}");

                return result;
            }
        }

        private async Task<Models.SystemBroadcastResult> BroadcastToSystemAsync(
            UllBroadcastRequest request,
            string systemName,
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
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                systemResult.MessageId = messageId;

                var broadcastData = new
                {
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    pid = request.Pid,
                    transactionData = request.TransactionData,
                    includeKyc = request.IncludeKyc,
                    includeAml = request.IncludeAml,
                    includeProofOfReserves = request.IncludeProofOfReserves,
                    includeValidations = request.IncludeValidations,
                    includeCertificates = request.IncludeCertificates,
                    messageId,
                    timestamp = systemResult.BroadcastedAt
                };

                await _messageBus.PublishAsync($"korenet.ull.broadcast.{systemName.ToLower()}", broadcastData);

                systemResult.Status = "broadcasted";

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
                systemResult.ErrorMessage = ex.Message;
                
                return systemResult;
            }
        }
    }
}
