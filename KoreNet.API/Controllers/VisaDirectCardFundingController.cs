using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Handlers;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.ULL;
using KoreNet.API.Messaging;
using KoreCardGateway.Module.Services;
using KoreCardGateway.Module.Models;
using KoreRouter.Module.Services;
using KoreLedger.Module.Services;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api")]
    [Authorize]
    public class VisaDirectCardFundingController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IEventPublisher _eventPublisher;
        private readonly ILogger<VisaDirectCardFundingController> _logger;
        private readonly IULLComplianceBroadcastService _ullBroadcastService;
        private readonly ICardNetworkService _visaDirectService;
        private readonly IKoreRouterService _routerService;
        private readonly IEscrowEngineService _escrowService;
        private readonly IKoreLedgerService _ledgerService;

        public VisaDirectCardFundingController(
            IVaultHandler vaultHandler,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IEventPublisher eventPublisher,
            IULLComplianceBroadcastService ullBroadcastService,
            ICardNetworkService visaDirectService,
            IKoreRouterService routerService,
            IEscrowEngineService escrowService,
            IKoreLedgerService ledgerService,
            ILogger<VisaDirectCardFundingController> logger)
        {
            _vaultHandler = vaultHandler;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _eventPublisher = eventPublisher;
            _ullBroadcastService = ullBroadcastService;
            _visaDirectService = visaDirectService;
            _routerService = routerService;
            _escrowService = escrowService;
            _ledgerService = ledgerService;
            _logger = logger;
        }

        [HttpPost("orchestrator/initiate")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> InitiateOrchestration([FromBody] OrchestratorInitiateRequest request)
        {
            try
            {
                _logger.LogInformation("Initiating orchestration {OrchestrationId} for workflow {WorkflowType}",
                    request.OrchestrationId, request.WorkflowType);

                var orchestrationId = request.OrchestrationId ?? _koreIdService.GenerateTransactionKoreId();
                var koreId = request.KoreId ?? _koreIdService.GenerateTransactionKoreId();

                await _auditTrail.LogAsync("OrchestrationInitiated", new
                {
                    orchestrationId,
                    koreId,
                    workflowType = request.WorkflowType,
                    sourceVault = request.SourceVault,
                    targetCard = $"****{request.TargetCard?.Substring(Math.Max(0, request.TargetCard.Length - 4))}",
                    amount = request.Amount,
                    currency = request.Currency,
                    productionMode = request.ProductionMode,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    orchestrationId,
                    koreId,
                    status = "initiated",
                    workflowType = request.WorkflowType,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate orchestration");
                return StatusCode(500, new { error = "Orchestration initiation failed", message = ex.Message });
            }
        }

        [HttpPost("escrow/lock")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> LockEscrow([FromBody] EscrowLockRequest request)
        {
            try
            {
                _logger.LogInformation("Locking escrow {EscrowId} for vault {VaultId} amount {Amount} {Currency}",
                    request.EscrowId, request.VaultId, request.Amount, request.Currency);

                var balance = await _vaultHandler.GetBalanceAsync(request.VaultId);
                if ((decimal)balance < request.Amount)
                {
                    return BadRequest(new { error = "Insufficient vault balance", available = balance, requested = request.Amount });
                }

                var escrowCreationRequest = new EscrowCreationRequest
                {
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Purpose = $"Card funding escrow - {request.LockType}",
                    ExpiryDate = DateTime.UtcNow.AddHours(24),
                    ReleaseConditions = new List<Common.Fabric.Models.EscrowCondition>
                    {
                        new Common.Fabric.Models.EscrowCondition
                        {
                            Type = "visa_direct_confirmation",
                            Description = "Visa Direct transaction must be confirmed",
                            IsRequired = true
                        }
                    },
                    Metadata = new Dictionary<string, object>
                    {
                        ["lockType"] = request.LockType,
                        ["koreId"] = request.KoreId ?? string.Empty
                    }
                };

                var escrowResult = await _escrowService.CreateEscrowAsync(escrowCreationRequest);

                if (!escrowResult.Success)
                {
                    return StatusCode(500, new { error = "Failed to create escrow", errors = escrowResult.Errors });
                }

                await _auditTrail.LogAsync("EscrowLocked", new
                {
                    escrowId = escrowResult.EscrowId,
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency,
                    lockType = request.LockType,
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("Escrow.Locked", new
                {
                    escrowId = escrowResult.EscrowId,
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    escrowId = escrowResult.EscrowId,
                    vaultId = request.VaultId,
                    lockedAmount = $"{request.Amount} {request.Currency}",
                    status = "locked",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to lock escrow");
                return StatusCode(500, new { error = "Escrow lock failed", message = ex.Message });
            }
        }

        [HttpPost("router/calculate")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> CalculateRoute([FromBody] RouterCalculateRequest request)
        {
            try
            {
                _logger.LogInformation("Calculating route {RouteId} from {SourceType}:{SourceId} to {DestType}:{DestNetwork}",
                    request.RouteId, request.Source?.Type, request.Source?.Id, request.Destination?.Type, request.Destination?.Network);

                var routeId = request.RouteId ?? $"ROUTE-{_koreIdService.GenerateTransactionKoreId()}";

                var routerRequest = new ServiceRequest(
                    "calculate_route",
                    new Dictionary<string, object>
                    {
                        ["routeId"] = routeId,
                        ["source"] = request.Source ?? new RouteSource(),
                        ["destination"] = request.Destination ?? new RouteDestination(),
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["priority"] = request.Priority,
                        ["koreId"] = request.KoreId ?? string.Empty
                    }
                );

                var routerResult = await _routerService.ProcessAsync(routerRequest);

                await _auditTrail.LogAsync("RouteCalculated", new
                {
                    routeId,
                    source = request.Source,
                    destination = request.Destination,
                    amount = request.Amount,
                    currency = request.Currency,
                    priority = request.Priority,
                    koreId = request.KoreId,
                    routerSuccess = routerResult.Success,
                    timestamp = DateTime.UtcNow
                });

                var optimalRoute = "visa-direct";
                var estimatedFee = 0.00m;
                var confidence = routerResult.Success ? 100 : 50;

                return Ok(new
                {
                    success = true,
                    routeId,
                    optimalRoute,
                    estimatedTime = "instant",
                    estimatedFee,
                    confidence,
                    alternativeRoutes = new[] { "visa-direct" },
                    routerData = routerResult.Data,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to calculate route");
                return StatusCode(500, new { error = "Route calculation failed", message = ex.Message });
            }
        }

        [HttpPost("card-gateway/visa-direct/push")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> PushFunds([FromBody] VisaDirectPushRequest request)
        {
            try
            {
                _logger.LogInformation("Processing Visa Direct push funds for transaction {TransactionId} card ****{CardLast4} amount {Amount} {Currency}",
                    request.TransactionId, request.CardNumber?.Substring(Math.Max(0, request.CardNumber.Length - 4)), request.Amount, request.Currency);

                var visaRequest = new CardNetworkRequest
                {
                    TransactionId = request.TransactionId,
                    CardNumber = request.CardNumber ?? string.Empty,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Type = TransactionType.Authorization,
                    Metadata = new Dictionary<string, string>
                    {
                        ["koreId"] = request.KoreId ?? string.Empty,
                        ["uetr"] = request.Uetr ?? string.Empty,
                        ["reference"] = request.Reference ?? string.Empty,
                        ["transactionType"] = request.TransactionType,
                        ["vaultId"] = request.Metadata?.GetValueOrDefault("vaultId") ?? string.Empty
                    }
                };

                var visaResponse = await _visaDirectService.AuthorizeAsync(visaRequest);

                if (!visaResponse.Success)
                {
                    _logger.LogWarning("Visa Direct push funds failed for transaction {TransactionId}: {Message}",
                        request.TransactionId, visaResponse.Message);
                    return BadRequest(new
                    {
                        success = false,
                        transactionId = request.TransactionId,
                        error = "Visa Direct transaction failed",
                        message = visaResponse.Message,
                        status = visaResponse.Status
                    });
                }

                var vaultId = request.Metadata?.GetValueOrDefault("vaultId") ?? string.Empty;
                if (!string.IsNullOrEmpty(vaultId))
                {
                    await _vaultHandler.UpdateBalanceAsync(vaultId, -(double)request.Amount);
                }

                await _auditTrail.LogAsync("VisaDirectPushFunds", new
                {
                    transactionId = request.TransactionId,
                    cardNumber = $"****{request.CardNumber?.Substring(Math.Max(0, request.CardNumber.Length - 4))}",
                    amount = request.Amount,
                    currency = request.Currency,
                    transactionType = request.TransactionType,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    visaSuccess = visaResponse.Success,
                    actionCode = visaResponse.Metadata.GetValueOrDefault("actionCode"),
                    networkTransactionId = visaResponse.NetworkTransactionId,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    transactionId = request.TransactionId,
                    actionCode = visaResponse.Metadata.GetValueOrDefault("actionCode"),
                    approvalCode = visaResponse.AuthorizationCode,
                    networkTransactionId = visaResponse.NetworkTransactionId,
                    status = visaResponse.Status,
                    message = visaResponse.Message,
                    processedAmount = visaResponse.ProcessedAmount,
                    processedAt = visaResponse.ProcessedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process Visa Direct push funds");
                return StatusCode(500, new { error = "Visa Direct push failed", message = ex.Message });
            }
        }

        [HttpPost("escrow/release")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ReleaseEscrow([FromBody] EscrowReleaseRequest request)
        {
            try
            {
                _logger.LogInformation("Releasing escrow {EscrowId} reason {ReleaseReason}",
                    request.EscrowId, request.ReleaseReason);

                var releaseRequest = new Common.Fabric.Models.EscrowReleaseRequest
                {
                    EscrowId = request.EscrowId,
                    ReleaseType = "visa_direct_confirmed",
                    Reason = request.ReleaseReason,
                    AuthorizedSigners = new List<string>(),
                    Metadata = new Dictionary<string, object>
                    {
                        ["visaDirectTxnId"] = request.VisaDirectTxnId ?? string.Empty,
                        ["koreId"] = request.KoreId ?? string.Empty
                    }
                };

                var releaseResult = await _escrowService.ReleaseEscrowAsync(releaseRequest);

                if (!releaseResult.Success)
                {
                    return StatusCode(500, new { error = "Failed to release escrow", errors = releaseResult.Errors });
                }

                await _auditTrail.LogAsync("EscrowReleased", new
                {
                    escrowId = request.EscrowId,
                    releaseReason = request.ReleaseReason,
                    visaDirectTxnId = request.VisaDirectTxnId,
                    koreId = request.KoreId,
                    releasedAmount = releaseResult.ReleasedAmount,
                    transactionId = releaseResult.TransactionId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("Escrow.Released", new
                {
                    escrowId = request.EscrowId,
                    releaseReason = request.ReleaseReason,
                    transactionId = releaseResult.TransactionId,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    escrowId = request.EscrowId,
                    status = "released",
                    releaseReason = request.ReleaseReason,
                    transactionId = releaseResult.TransactionId,
                    releasedAmount = releaseResult.ReleasedAmount,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release escrow");
                return StatusCode(500, new { error = "Escrow release failed", message = ex.Message });
            }
        }

        [HttpPost("vault/master-sync")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SyncMasterVault([FromBody] MasterVaultSyncRequest request)
        {
            try
            {
                _logger.LogInformation("Syncing master vault for transaction {TransactionId} vault {SourceVaultId}",
                    request.TransactionId, request.SourceVaultId);

                await _auditTrail.LogAsync("MasterVaultSync", new
                {
                    sourceVaultId = request.SourceVaultId,
                    masterVaultId = request.MasterVaultId,
                    syncType = request.SyncType,
                    transactionId = request.TransactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    broadcastTargets = request.BroadcastTargets,
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("MasterVault.SyncRequested", new
                {
                    sourceVaultId = request.SourceVaultId,
                    masterVaultId = request.MasterVaultId,
                    transactionId = request.TransactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    status = "synced",
                    syncStatus = "completed",
                    broadcastTargets = string.Join(", ", request.BroadcastTargets ?? new string[0]),
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync master vault");
                return StatusCode(500, new { error = "Master vault sync failed", message = ex.Message });
            }
        }

        [HttpPost("ull/broadcast")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> BroadcastULL([FromBody] ULLBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("Broadcasting to ULL for transaction {TransactionId} type {TransactionType}",
                    request.TransactionId, request.TransactionType);

                var broadcastResult = await _ullBroadcastService.BroadcastTransactionAsync(
                    request.TransactionId,
                    request.Amount,
                    request.Currency,
                    request.TransactionType,
                    new Dictionary<string, object>
                    {
                        ["koreId"] = request.KoreId ?? string.Empty,
                        ["uetr"] = request.Uetr ?? string.Empty,
                        ["trn"] = request.Trn ?? string.Empty,
                        ["sourceVault"] = request.SourceVault ?? string.Empty,
                        ["targetCard"] = request.TargetCard ?? string.Empty,
                        ["status"] = request.Status,
                        ["broadcastTargets"] = request.BroadcastTargets ?? new string[0]
                    }
                );

                await _auditTrail.LogAsync("ULLBroadcast", new
                {
                    broadcastId = broadcastResult.BroadcastId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    trn = request.Trn,
                    transactionType = request.TransactionType,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceVault = request.SourceVault,
                    targetCard = request.TargetCard,
                    status = request.Status,
                    broadcastTargets = request.BroadcastTargets,
                    ullSuccess = broadcastResult.Success,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("ULL.BroadcastRequested", new
                {
                    broadcastId = broadcastResult.BroadcastId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    transactionType = request.TransactionType,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = broadcastResult.Success,
                    broadcastId = broadcastResult.BroadcastId,
                    ullValue = broadcastResult.UllValue,
                    status = "broadcast",
                    targets = request.BroadcastTargets,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast to ULL");
                return StatusCode(500, new { error = "ULL broadcast failed", message = ex.Message });
            }
        }

        [HttpPost("balkc/ledger/sync")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SyncBALKCLedger([FromBody] BALKCLedgerSyncRequest request)
        {
            try
            {
                _logger.LogInformation("Syncing BALKC ledger for transaction {TransactionId} type {LedgerType}",
                    request.TransactionId, request.LedgerType);

                var ledgerRequest = new ServiceRequest(
                    "sync_balkc_ledger",
                    new Dictionary<string, object>
                    {
                        ["transactionId"] = request.TransactionId,
                        ["koreId"] = request.KoreId ?? string.Empty,
                        ["ledgerType"] = request.LedgerType,
                        ["debitAccount"] = request.DebitAccount,
                        ["creditAccount"] = request.CreditAccount,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["timestamp"] = request.Timestamp
                    }
                );

                var ledgerResult = await _ledgerService.ProcessAsync(ledgerRequest);

                var ledgerEntryId = ledgerResult.Data.GetValueOrDefault("ledgerEntryId")?.ToString() 
                    ?? $"BALKC-{_koreIdService.GenerateTransactionKoreId()}";

                await _auditTrail.LogAsync("BALKCLedgerSync", new
                {
                    ledgerEntryId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    ledgerType = request.LedgerType,
                    debitAccount = request.DebitAccount,
                    creditAccount = request.CreditAccount,
                    amount = request.Amount,
                    currency = request.Currency,
                    ledgerSuccess = ledgerResult.Success,
                    timestamp = request.Timestamp
                });

                await _eventPublisher.PublishAsync("BALKC.LedgerSyncRequested", new
                {
                    ledgerEntryId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    ledgerType = request.LedgerType,
                    debitAccount = request.DebitAccount,
                    creditAccount = request.CreditAccount,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = ledgerResult.Success,
                    ledgerEntry = ledgerEntryId,
                    ledgerEntryId,
                    status = "synced",
                    ledgerData = ledgerResult.Data,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync BALKC ledger");
                return StatusCode(500, new { error = "BALKC ledger sync failed", message = ex.Message });
            }
        }
    }

    public class OrchestratorInitiateRequest
    {
        public string? OrchestrationId { get; set; }
        public string WorkflowType { get; set; } = string.Empty;
        public string SourceVault { get; set; } = string.Empty;
        public string? TargetCard { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string[]? Signers { get; set; }
        public bool ProductionMode { get; set; }
    }

    public class EscrowLockRequest
    {
        public string? EscrowId { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LockType { get; set; } = string.Empty;
        public Dictionary<string, object>? ReleaseConditions { get; set; }
        public string? KoreId { get; set; }
    }

    public class RouterCalculateRequest
    {
        public string? RouteId { get; set; }
        public RouteSource? Source { get; set; }
        public RouteDestination? Destination { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Priority { get; set; } = "STANDARD";
        public string? KoreId { get; set; }
    }

    public class RouteSource
    {
        public string Type { get; set; } = string.Empty;
        public string Id { get; set; } = string.Empty;
    }

    public class RouteDestination
    {
        public string Type { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string? Pan { get; set; }
    }

    public class VisaDirectPushRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? CardNumber { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Reference { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class EscrowReleaseRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string ReleaseReason { get; set; } = string.Empty;
        public string? VisaDirectTxnId { get; set; }
        public string? KoreId { get; set; }
    }

    public class MasterVaultSyncRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string MasterVaultId { get; set; } = "master-vault-global";
        public string SyncType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string[]? BroadcastTargets { get; set; }
        public string? KoreId { get; set; }
    }

    public class ULLBroadcastRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? SourceVault { get; set; }
        public string? TargetCard { get; set; }
        public string Status { get; set; } = "COMPLETED";
        public Dictionary<string, object>? ComplianceData { get; set; }
        public string[]? BroadcastTargets { get; set; }
    }

    public class BALKCLedgerSyncRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string LedgerType { get; set; } = string.Empty;
        public string DebitAccount { get; set; } = string.Empty;
        public string CreditAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? Timestamp { get; set; }
    }
}
