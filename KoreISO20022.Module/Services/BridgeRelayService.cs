using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreISO20022.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreISO20022.Module.Services;

public interface IBridgeRelayService
{
    Task<BridgeValidationResult> ProcessBridgeTransferAsync(BitcoinSwiftBridgeRequest request);
    Task<List<BridgeValidationResult>> GetPendingReconciliationsAsync();
    Task<bool> ReconcileTransferAsync(string txid, string uetr);
}

public class BridgeRelayService : BackgroundService, IBridgeRelayService
{
    private readonly ILogger<BridgeRelayService> _logger;
    private readonly IDualLayerValidatorService _validatorService;
    private readonly IISO20022MappingService _mappingService;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly IMessageBus _messageBus;
    private readonly IConfiguration _configuration;
    private readonly Dictionary<string, BridgeValidationResult> _pendingReconciliations;
    private readonly SemaphoreSlim _reconciliationLock;

    public BridgeRelayService(
        ILogger<BridgeRelayService> logger,
        IDualLayerValidatorService validatorService,
        IISO20022MappingService mappingService,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IMessageBus messageBus,
        IConfiguration configuration)
    {
        _logger = logger;
        _validatorService = validatorService;
        _mappingService = mappingService;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _messageBus = messageBus;
        _configuration = configuration;
        _pendingReconciliations = new Dictionary<string, BridgeValidationResult>();
        _reconciliationLock = new SemaphoreSlim(1, 1);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Bridge Relay Service started");

        var reconcileInterval = _configuration.GetValue<int>("BridgeRelay:ReconcileIntervalSeconds", 5);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ReconcilePendingTransfersAsync();
                await Task.Delay(TimeSpan.FromSeconds(reconcileInterval), stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in bridge relay reconciliation loop");
                await Task.Delay(TimeSpan.FromSeconds(10), stoppingToken);
            }
        }

        _logger.LogInformation("Bridge Relay Service stopped");
    }

    public async Task<BridgeValidationResult> ProcessBridgeTransferAsync(BitcoinSwiftBridgeRequest request)
    {
        try
        {
            _logger.LogInformation("Processing bridge transfer - TXID: {Txid}, UETR: {Uetr}", 
                request.Txid, request.Uetr);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            var pacs008Xml = await _mappingService.GeneratePACS008FromBitcoinTxAsync(
                request.Txid,
                request.Uetr,
                request.Amount,
                request.Currency,
                request.SenderAccount,
                request.ReceiverAccount);

            await _auditTrail.LogAsync("BridgeTransferInitiated", new
            {
                KoreId = koreId,
                Txid = request.Txid,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                PACS008Generated = true
            });

            await _messageBus.PublishAsync("bridge.transfer.initiated", new
            {
                KoreId = koreId,
                Txid = request.Txid,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                PACS008Xml = pacs008Xml,
                Timestamp = DateTime.UtcNow
            });

            var validationResult = await _validatorService.ValidateBitcoinSwiftBridgeAsync(
                request.Txid,
                request.Uetr,
                request.Amount,
                DateTime.UtcNow);

            if (validationResult.State != "confirmed_both")
            {
                await AddPendingReconciliationAsync(request.Txid, request.Uetr, validationResult);
            }
            else
            {
                await _messageBus.PublishAsync("bridge.transfer.confirmed", new
                {
                    KoreId = koreId,
                    Txid = request.Txid,
                    Uetr = request.Uetr,
                    State = validationResult.State,
                    ProofHash = validationResult.ProofHash,
                    Timestamp = DateTime.UtcNow
                });
            }

            return validationResult;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing bridge transfer");
            return new BridgeValidationResult
            {
                Success = false,
                State = "processing_error",
                ErrorMessage = ex.Message,
                Timestamp = DateTime.UtcNow
            };
        }
    }

    public async Task<List<BridgeValidationResult>> GetPendingReconciliationsAsync()
    {
        await _reconciliationLock.WaitAsync();
        try
        {
            return new List<BridgeValidationResult>(_pendingReconciliations.Values);
        }
        finally
        {
            _reconciliationLock.Release();
        }
    }

    public async Task<bool> ReconcileTransferAsync(string txid, string uetr)
    {
        try
        {
            _logger.LogInformation("Manual reconciliation requested for TXID: {Txid}, UETR: {Uetr}", txid, uetr);

            var key = $"{txid}:{uetr}";
            
            await _reconciliationLock.WaitAsync();
            try
            {
                if (!_pendingReconciliations.ContainsKey(key))
                {
                    _logger.LogWarning("No pending reconciliation found for {Key}", key);
                    return false;
                }

                var pendingResult = _pendingReconciliations[key];
                
                var validationResult = await _validatorService.ValidateBitcoinSwiftBridgeAsync(
                    txid,
                    uetr,
                    0,
                    DateTime.UtcNow);

                if (validationResult.State == "confirmed_both")
                {
                    _pendingReconciliations.Remove(key);
                    
                    await _messageBus.PublishAsync("bridge.transfer.reconciled", new
                    {
                        Txid = txid,
                        Uetr = uetr,
                        State = validationResult.State,
                        ProofHash = validationResult.ProofHash,
                        Timestamp = DateTime.UtcNow
                    });

                    await _auditTrail.LogAsync("BridgeTransferReconciled", new
                    {
                        Txid = txid,
                        Uetr = uetr,
                        State = validationResult.State,
                        ProofHash = validationResult.ProofHash
                    });

                    return true;
                }
                else
                {
                    _pendingReconciliations[key] = validationResult;
                    return false;
                }
            }
            finally
            {
                _reconciliationLock.Release();
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error reconciling transfer");
            return false;
        }
    }

    private async Task ReconcilePendingTransfersAsync()
    {
        await _reconciliationLock.WaitAsync();
        try
        {
            if (_pendingReconciliations.Count == 0)
            {
                return;
            }

            _logger.LogInformation("Reconciling {Count} pending transfers", _pendingReconciliations.Count);

            var keysToRemove = new List<string>();

            foreach (var kvp in _pendingReconciliations)
            {
                var parts = kvp.Key.Split(':');
                if (parts.Length != 2) continue;

                var txid = parts[0];
                var uetr = parts[1];

                try
                {
                    var validationResult = await _validatorService.ValidateBitcoinSwiftBridgeAsync(
                        txid,
                        uetr,
                        0,
                        DateTime.UtcNow);

                    if (validationResult.State == "confirmed_both")
                    {
                        keysToRemove.Add(kvp.Key);

                        await _messageBus.PublishAsync("bridge.transfer.reconciled", new
                        {
                            Txid = txid,
                            Uetr = uetr,
                            State = validationResult.State,
                            ProofHash = validationResult.ProofHash,
                            Timestamp = DateTime.UtcNow
                        });

                        await _auditTrail.LogAsync("BridgeTransferAutoReconciled", new
                        {
                            Txid = txid,
                            Uetr = uetr,
                            State = validationResult.State,
                            ProofHash = validationResult.ProofHash
                        });

                        _logger.LogInformation("Transfer reconciled: TXID={Txid}, UETR={Uetr}", txid, uetr);
                    }
                    else
                    {
                        _pendingReconciliations[kvp.Key] = validationResult;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error reconciling transfer {Key}", kvp.Key);
                }
            }

            foreach (var key in keysToRemove)
            {
                _pendingReconciliations.Remove(key);
            }

            if (keysToRemove.Count > 0)
            {
                _logger.LogInformation("Reconciled {Count} transfers", keysToRemove.Count);
            }
        }
        finally
        {
            _reconciliationLock.Release();
        }
    }

    private async Task AddPendingReconciliationAsync(string txid, string uetr, BridgeValidationResult result)
    {
        await _reconciliationLock.WaitAsync();
        try
        {
            var key = $"{txid}:{uetr}";
            _pendingReconciliations[key] = result;

            await _auditTrail.LogAsync("BridgeTransferPendingReconciliation", new
            {
                Txid = txid,
                Uetr = uetr,
                State = result.State
            });

            _logger.LogInformation("Added pending reconciliation: {Key}, State: {State}", key, result.State);
        }
        finally
        {
            _reconciliationLock.Release();
        }
    }
}
