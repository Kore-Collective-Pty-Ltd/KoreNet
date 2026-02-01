using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.SettlementTruth;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global Bank Ledger Sync Controller - Version 7.7.7
    /// 
    /// Provides API endpoints for synchronizing KoreNet ledger with global banks:
    /// - US: Citibank
    /// - EU: Deutsche Bank, ABN AMRO
    /// - UAE: Emirates Islamic, Dubai Islamic, Emirates NBD, FAB
    /// 
    /// Features:
    /// - 21 LICK variants
    /// - 16 UV variants
    /// - OmniVision integration
    /// - GBCC risk class enforcement
    /// </summary>
    [ApiController]
    [Route("api/global-bank-ledger-sync")]
    public class GlobalBankLedgerSyncController : ControllerBase
    {
        private readonly IGlobalBankLedgerSyncOrchestrator _orchestrator;
        private readonly ILogger<GlobalBankLedgerSyncController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalBankLedgerSyncController(
            IGlobalBankLedgerSyncOrchestrator orchestrator,
            ILogger<GlobalBankLedgerSyncController> logger,
            IAuditTrail auditTrail)
        {
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Sync with all configured banks.
        /// </summary>
        [HttpPost("sync-all")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalBankLedgerSyncResult>> SyncWithAllBanks(
            [FromBody] GlobalBankLedgerSyncApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GBS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "GLOBAL_BANK_LEDGER_SYNC: Starting operation {OperationId} - KoreId: {KoreId}, RequestedBy: {RequestedBy}",
                operationId, request.KoreId, request.RequestedBy);

            await _auditTrail.LogAsync("GlobalBankLedgerSyncApiRequest", new
            {
                operationId,
                koreId = request.KoreId,
                uetr = request.Uetr,
                requestedBy = request.RequestedBy,
                targetBanks = request.TargetBanks,
                syncMode = request.SyncMode,
                timestamp = DateTime.UtcNow
            });

            try
            {
                var serviceRequest = new GlobalBankLedgerSyncRequest
                {
                    OperationId = operationId,
                    KoreId = request.KoreId ?? operationId,
                    Uetr = request.Uetr ?? Guid.NewGuid().ToString().ToUpper(),
                    RequestedBy = request.RequestedBy ?? "API_REQUEST",
                    TargetBanks = request.TargetBanks,
                    SyncMode = request.SyncMode ?? "FULL",
                    IncludeOmniVision = request.IncludeOmniVision,
                    EnforceGbccRiskClass = request.EnforceGbccRiskClass,
                    LickVariants = request.LickVariants,
                    UvVariants = request.UvVariants
                };

                var result = await _orchestrator.SyncWithAllBanksAsync(serviceRequest, ct);

                if (result.Success)
                {
                    return Ok(result);
                }
                else
                {
                    return StatusCode(500, result);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_BANK_LEDGER_SYNC: Failed for {OperationId}", operationId);

                await _auditTrail.LogAsync("GlobalBankLedgerSyncApiFailed", new
                {
                    operationId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new
                {
                    error = "InternalError",
                    message = ex.Message,
                    operationId
                });
            }
        }

        /// <summary>
        /// Sync with all banks using auto-configuration (AllowAnonymous for scheduled jobs).
        /// </summary>
        [HttpPost("sync-all-auto")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(GlobalBankLedgerSyncResult), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SyncWithAllBanksAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global bank ledger sync");

                var operationId = $"GBS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

                var request = new GlobalBankLedgerSyncRequest
                {
                    OperationId = operationId,
                    KoreId = operationId,
                    Uetr = Guid.NewGuid().ToString().ToUpper(),
                    RequestedBy = "AutoScheduler",
                    SyncMode = "FULL",
                    IncludeOmniVision = true,
                    EnforceGbccRiskClass = true
                };

                var result = await _orchestrator.SyncWithAllBanksAsync(request, ct);

                if (result.Success)
                {
                    return Ok(result);
                }

                return BadRequest(new { error = result.ErrorMessage, result });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global bank ledger sync");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Sync with a specific bank.
        /// </summary>
        [HttpPost("sync/{bankCode}")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<BankSyncResult>> SyncWithBank(
            string bankCode,
            [FromBody] BankSyncApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"BSK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];

            _logger.LogInformation(
                "BANK_LEDGER_SYNC: Starting sync with {BankCode} - Operation: {OperationId}",
                bankCode, operationId);

            try
            {
                var result = await _orchestrator.SyncWithBankAsync(
                    bankCode,
                    request.KoreId ?? operationId,
                    request.SyncMode ?? "FULL",
                    ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BANK_LEDGER_SYNC: Failed to sync with {BankCode}", bankCode);
                return StatusCode(500, new { error = ex.Message, bankCode, operationId });
            }
        }

        /// <summary>
        /// Verify connectivity with all banks.
        /// </summary>
        [HttpGet("verify-connectivity")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<BankConnectivityResult>> VerifyAllBankConnectivity(
            CancellationToken ct)
        {
            try
            {
                var result = await _orchestrator.VerifyAllBankConnectivityAsync(ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BANK_LEDGER_SYNC: Failed to verify connectivity");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Get sync status for an operation.
        /// </summary>
        [HttpGet("status/{operationId}")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalBankLedgerSyncResult>> GetSyncStatus(
            string operationId,
            CancellationToken ct)
        {
            var result = await _orchestrator.GetSyncStatusAsync(operationId, ct);

            if (result == null)
            {
                return NotFound(new
                {
                    error = "NotFound",
                    message = $"Operation {operationId} not found"
                });
            }

            return Ok(result);
        }

        /// <summary>
        /// Health check endpoint for global bank ledger sync service.
        /// </summary>
        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return Ok(new
            {
                service = "GlobalBankLedgerSyncOrchestrator",
                version = "7.7.7",
                status = "healthy",
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "sync_with_all_banks",
                    "sync_with_specific_bank",
                    "verify_connectivity",
                    "21_lick_variants",
                    "16_uv_variants",
                    "omnivision_integration",
                    "gbcc_risk_class_enforcement"
                },
                supportedBanks = new[]
                {
                    new { region = "US", banks = new[] { "Citibank" } },
                    new { region = "EU", banks = new[] { "Deutsche Bank", "ABN AMRO" } },
                    new { region = "UAE", banks = new[] { "Emirates Islamic", "Dubai Islamic", "Emirates NBD", "FAB" } }
                },
                lickVariants = new[]
                {
                    "LICK_STANDARD", "LICK_ENHANCED", "LICK_SOVEREIGN", "LICK_CELESTIAL",
                    "LICK_QUANTUM", "LICK_OMEGA", "LICK_ULTRA", "LICK_INFINITY",
                    "LICK_PRIME", "LICK_GENESIS", "LICK_TRANSCENDENTAL", "LICK_PASSPORT",
                    "LICK_SYMBOLIC", "LICK_WORLD_EXPERT", "LICK_MILITARY",
                    "LICK_OMEGA_CELESTIAL", "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
                    "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM", "LICK_OMEGA_ULTRA_PRIME_INFINITY",
                    "LICK_PRIMEVAL_GRANDMASTER", "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
                },
                uvVariants = new[]
                {
                    "UV_STANDARD", "UV_ENHANCED", "UV_SOVEREIGN", "UV_CELESTIAL",
                    "UV_QUANTUM", "UV_OMEGA", "UV_ULTRA", "UV_INFINITY",
                    "UV_PRIME", "UV_GENESIS", "UV_TRANSCENDENTAL", "UV_PASSPORT",
                    "UV_SYMBOLIC", "UV_WORLD_EXPERT", "UV_MILITARY", "UV_OMNIVISION"
                }
            });
        }
    }

    #region API Request Models

    public class GlobalBankLedgerSyncApiRequest
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? RequestedBy { get; set; }
        public List<string>? TargetBanks { get; set; }
        public string? SyncMode { get; set; }
        public bool IncludeOmniVision { get; set; } = true;
        public bool EnforceGbccRiskClass { get; set; } = true;
        public List<string>? LickVariants { get; set; }
        public List<string>? UvVariants { get; set; }
    }

    public class BankSyncApiRequest
    {
        public string? KoreId { get; set; }
        public string? SyncMode { get; set; }
    }

    #endregion
}
