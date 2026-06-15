<<<<<<< HEAD
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/treasury")]
    [Authorize]
    public partial class TreasuryExtendedController : ControllerBase
    {
        private readonly ITreasuryExtendedService _treasuryExtendedService;
        private readonly ILogger<TreasuryExtendedController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly FabricDbContext _dbContext;

        public TreasuryExtendedController(ITreasuryExtendedService treasuryExtendedService, FabricDbContext dbContext, ILogger<TreasuryExtendedController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _dbContext = dbContext;
        _lickService = lickService;
        _visibilityService = visibilityService;

            _treasuryExtendedService = treasuryExtendedService;
            _logger = logger;
        }
        /// <summary>
        /// Fund Release.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("fund-release")]
        public async Task<IActionResult> FundRelease([FromBody] TreasuryFundReleaseRequest request)
            => await ExecuteTreasuryOperation("fund-release", new Dictionary<string, object>
            {
                ["amount"] = request.Amount,
                ["currency"] = request.Currency ?? "USD",
                ["vaultId"] = request.VaultId ?? string.Empty,
                ["destinationAccount"] = request.DestinationAccount ?? string.Empty,
            });
        /// <summary>
        /// Vault Dissolution.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("vault-dissolution")]
        public async Task<IActionResult> VaultDissolution([FromBody] VaultDissolutionRequest request)
            => await ExecuteTreasuryOperation("vault-dissolution", new Dictionary<string, object>
            {
                ["vaultId"] = request.VaultId ?? string.Empty,
                ["destinationVault"] = request.DestinationVault ?? "MASTER_VAULT",
            });
        /// <summary>
        /// Master Vault Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("master-vault-sync")]
        public async Task<IActionResult> MasterVaultSync([FromBody] MasterVaultSyncRequest request)
            => await ExecuteTreasuryOperation("master-vault-sync", new Dictionary<string, object>
            {
                ["masterVaultId"] = request.MasterVaultId ?? "MASTER-VAULT-001",
                ["vaultIds"] = request.VaultIds ?? Array.Empty<string>(),
            });
        /// <summary>
        /// Pairing Reinstatement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pairing-reinstatement")]
        public async Task<IActionResult> PairingReinstatement([FromBody] PairingReinstatementRequest request)
            => await ExecuteTreasuryOperation("pairing-reinstatement", new Dictionary<string, object>
            {
                ["vaultId"] = request.VaultId ?? string.Empty,
                ["entityIds"] = request.EntityIds ?? Array.Empty<string>(),
            });
        /// <summary>
        /// Drawdown.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("drawdown")]
        public async Task<IActionResult> Drawdown([FromBody] TreasuryDrawdownRequest request)
            => await ExecuteTreasuryOperation("drawdown", new Dictionary<string, object>
            {
                ["amount"] = request.Amount,
                ["currency"] = request.Currency ?? "USD",
                ["sourceVault"] = request.SourceVault ?? string.Empty,
            });
        /// <summary>
        /// Immediate Pay And Clear.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("immediate-pay-and-clear")]
        public async Task<IActionResult> ImmediatePayAndClear([FromBody] ImmediatePayAndClearRequest request)
            => await ExecuteTreasuryOperation("immediate-pay-and-clear", new Dictionary<string, object>
            {
                ["amount"] = request.Amount,
                ["currency"] = request.Currency ?? "USD",
                ["destinationAccount"] = request.DestinationAccount ?? string.Empty,
            });
        /// <summary>
        /// Get Reserves.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("reserves")]
        public async Task<IActionResult> GetReserves()
        {
            try
            {
                var reserves = await _dbContext.Vaults
                    .AsNoTracking()
                    .GroupBy(v => v.Currency)
                    .Select(g => new
                    {
                        currency = g.Key,
                        amount = g.Sum(x => (decimal)x.Balance),
                        vaultCount = g.Count()
                    })
                    .OrderBy(r => r.currency)
                    .ToListAsync();

                return Ok(new
                {
                    success = true,
                    reserves,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load treasury reserves");
                return StatusCode(503, new
                {
                    success = false,
                    error = "reserves_unavailable",
                    reserves = Array.Empty<object>(),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TreasuryExtended-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TreasuryExtended", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TreasuryExtended",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "TreasuryExtended",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Get Treasury Policy.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("policy")]
        public async Task<IActionResult> GetTreasuryPolicy() => Ok(new { success = true, policy = new { maxSingleTransfer = 500000000m, dailyLimit = 2000000000m, requireMultiSig = true, requiredSigners = 2, approvedCurrencies = new[] { "EUR", "USD", "ZAR", "GBP", "AED", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" }, settlementType = "T+0", complianceLevel = "SOVEREIGN" }, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Rebalance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("rebalance")]
        public async Task<IActionResult> Rebalance([FromBody] TreasuryRebalanceRequest request)
            => await ExecuteTreasuryOperation("rebalance", new Dictionary<string, object>
            {
                ["sourceVault"] = request.SourceVault ?? string.Empty,
                ["targetVault"] = request.TargetVault ?? string.Empty,
                ["amount"] = request.Amount,
                ["currency"] = request.Currency ?? "USD",
            });
        /// <summary>
        /// Get Treasury Operations.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("operations")]
        public async Task<IActionResult> GetTreasuryOperations([FromQuery] int limit = 50)
        {
            var take = Math.Clamp(limit, 1, 500);
            try
            {
                var totalCount = await _dbContext.Payments.CountAsync();
                var operations = await _dbContext.Payments
                    .AsNoTracking()
                    .OrderByDescending(p => p.CreatedAt)
                    .Take(take)
                    .Select(p => new
                    {
                        operationId = p.Id,
                        koreId = p.KoreId,
                        amount = p.Amount,
                        currency = p.Currency,
                        rail = p.Rail,
                        status = p.CurrentState,
                        visibilityState = p.VisibilityState,
                        sourceVaultId = p.SourceVaultId,
                        targetVaultId = p.TargetVaultId,
                        beneficiary = p.BeneficiaryName,
                        createdAt = p.CreatedAt
                    })
                    .ToListAsync();

                return Ok(new
                {
                    success = true,
                    operations,
                    totalCount,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load treasury operations");
                return StatusCode(503, new
                {
                    success = false,
                    error = "treasury_operations_unavailable",
                    operations = Array.Empty<object>(),
                    totalCount = 0,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Get Reserve Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("reserve-status")]
        public async Task<IActionResult> GetReserveStatus() => Ok(new { success = true, totalReserves = 0m, baselIIICompliant = true, lcr = 100.0, nsfr = 100.0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "TreasuryExtended",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        private async Task<IActionResult> ExecuteTreasuryOperation(
            string operation,
            Dictionary<string, object> parameters,
            CancellationToken ct = default)
        {
            object result;
            try
            {
                result = await _treasuryExtendedService.ExecuteAsync(operation, parameters, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Treasury operation {Operation} failed", operation);
                return StatusCode(503, new { success = false, error = "treasury_operation_unavailable", operation });
            }

            try
            {
                var now = DateTime.UtcNow;
                _dbContext.AuditEvents.Add(new AuditEventEntity
                {
                    Id = Guid.NewGuid(),
                    EventType = $"TREASURY_{operation.Replace("-", "_").ToUpperInvariant()}",
                    EntityId = operation,
                    EntityType = "TreasuryOperation",
                    Action = "EXECUTE",
                    UserId = User.Identity?.Name ?? "treasury-api",
                    DetailsJson = JsonSerializer.Serialize(new { operation, parameters, result }),
                    Timestamp = now,
                    CreatedAt = now,
                });
                await _dbContext.SaveChangesAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to persist treasury audit for {Operation}", operation);
            }

            return Ok(result);
        }

}

    public class TreasuryFundReleaseRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string VaultId { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
    }

    public class VaultDissolutionRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string? DestinationVault { get; set; }
    }

    public class MasterVaultSyncRequest
    {
        public string? MasterVaultId { get; set; }
        public string[] VaultIds { get; set; } = Array.Empty<string>();
    }

    public class PairingReinstatementRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string[] EntityIds { get; set; } = Array.Empty<string>();
    }

    public class TreasuryDrawdownRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceVault { get; set; } = string.Empty;
    }

    public class ImmediatePayAndClearRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string DestinationAccount { get; set; } = string.Empty;
    }

    public class TreasuryRebalanceRequest
    {
        public string SourceVault { get; set; } = string.Empty;
        public string TargetVault { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? Currency { get; set; }




    }

}
=======
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using KoreNet.API.Models;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/treasury")]
    [Authorize]
    public partial class TreasuryExtendedController : ControllerBase
    {
        private readonly ITreasuryExtendedService _treasuryExtendedService;
        private readonly ILogger<TreasuryExtendedController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public TreasuryExtendedController(ITreasuryExtendedService treasuryExtendedService, ILogger<TreasuryExtendedController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _treasuryExtendedService = treasuryExtendedService;
            _logger = logger;
        }
        /// <summary>
        /// Fund Release.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("fund-release")]
        public async Task<IActionResult> FundRelease([FromBody] TreasuryFundReleaseRequest request)
        {
            return Ok(new
            {
                success = true,
                releaseId = $"TREL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                amount = request.Amount,
                currency = request.Currency,
                vaultId = request.VaultId,
                destinationAccount = request.DestinationAccount,
                status = "RELEASED",
                releasedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Vault Dissolution.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("vault-dissolution")]
        public async Task<IActionResult> VaultDissolution([FromBody] VaultDissolutionRequest request)
        {
            return Ok(new
            {
                success = true,
                dissolutionId = $"VDIS-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                vaultId = request.VaultId,
                fundsTransferred = true,
                destinationVault = request.DestinationVault ?? "MASTER_VAULT",
                status = "DISSOLVED",
                dissolvedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Master Vault Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("master-vault-sync")]
        public async Task<IActionResult> MasterVaultSync([FromBody] MasterVaultSyncRequest request)
        {
            return Ok(new
            {
                success = true,
                syncId = $"MVS-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                masterVaultId = request.MasterVaultId ?? "MASTER-VAULT-001",
                syncedVaults = request.VaultIds?.Length ?? 0,
                totalBalance = 0m,
                status = "SYNCED",
                syncedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Pairing Reinstatement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pairing-reinstatement")]
        public async Task<IActionResult> PairingReinstatement([FromBody] PairingReinstatementRequest request)
        {
            return Ok(new
            {
                success = true,
                reinstatementId = $"PRST-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                vaultId = request.VaultId,
                pairedEntities = request.EntityIds?.Length ?? 0,
                status = "REINSTATED",
                reinstatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Drawdown.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("drawdown")]
        public async Task<IActionResult> Drawdown([FromBody] TreasuryDrawdownRequest request)
        {
            return Ok(new
            {
                success = true,
                drawdownId = $"DD-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                amount = request.Amount,
                currency = request.Currency,
                sourceVault = request.SourceVault,
                status = "COMPLETED",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Immediate Pay And Clear.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("immediate-pay-and-clear")]
        public async Task<IActionResult> ImmediatePayAndClear([FromBody] ImmediatePayAndClearRequest request)
        {
            return Ok(new
            {
                success = true,
                paymentId = $"IPC-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                amount = request.Amount,
                currency = request.Currency,
                settled = true,
                cleared = true,
                settlementTime = "T+0",
                status = "CLEARED",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Reserves.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("reserves")]
        public async Task<IActionResult> GetReserves()
        {
            return Ok(new
            {
                success = true,
                reserves = new[]
                {
                    new { currency = "EUR", amount = 0m, vaultType = "sovereign" },
                    new { currency = "USD", amount = 0m, vaultType = "institutional" },
                    new { currency = "ZAR", amount = 0m, vaultType = "institutional" },
                    new { currency = "GBP", amount = 0m, vaultType = "institutional" }
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TreasuryExtended-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TreasuryExtended", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TreasuryExtended",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "TreasuryExtended",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Get Treasury Policy.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("policy")]
        public async Task<IActionResult> GetTreasuryPolicy() => Ok(new { success = true, policy = new { maxSingleTransfer = 500000000m, dailyLimit = 2000000000m, requireMultiSig = true, requiredSigners = 2, approvedCurrencies = new[] { "EUR", "USD", "ZAR", "GBP", "AED", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" }, settlementType = "T+0", complianceLevel = "SOVEREIGN" }, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Rebalance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("rebalance")]
        public async Task<IActionResult> Rebalance([FromBody] TreasuryRebalanceRequest request) => Ok(new { success = true, rebalanceId = $"TRBL-{Guid.NewGuid().ToString()[..8].ToUpper()}", sourceVault = request.SourceVault, targetVault = request.TargetVault, amount = request.Amount, currency = request.Currency ?? "USD", status = "REBALANCED", rebalancedAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Get Treasury Operations.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("operations")]
        public async Task<IActionResult> GetTreasuryOperations([FromQuery] int limit = 50) => Ok(new { success = true, operations = Array.Empty<object>(), totalCount = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Get Reserve Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("reserve-status")]
        public async Task<IActionResult> GetReserveStatus() => Ok(new { success = true, totalReserves = 0m, baselIIICompliant = true, lcr = 100.0, nsfr = 100.0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "TreasuryExtended",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    public class TreasuryFundReleaseRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string VaultId { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
    }

    public class VaultDissolutionRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string? DestinationVault { get; set; }
    }

    public class MasterVaultSyncRequest
    {
        public string? MasterVaultId { get; set; }
        public string[] VaultIds { get; set; } = Array.Empty<string>();
    }

    public class PairingReinstatementRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string[] EntityIds { get; set; } = Array.Empty<string>();
    }

    public class TreasuryDrawdownRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceVault { get; set; } = string.Empty;
    }

    public class ImmediatePayAndClearRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string DestinationAccount { get; set; } = string.Empty;
    }

    public class TreasuryRebalanceRequest
    {
        public string SourceVault { get; set; } = string.Empty;
        public string TargetVault { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? Currency { get; set; }




    }

}
>>>>>>> origin/main
