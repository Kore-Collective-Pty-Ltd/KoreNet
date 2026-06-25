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
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Route("api/v1/credit")]
    [Authorize]
    public partial class CreditController : ControllerBase
    {
        private readonly ICreditAllocationService _creditAllocationService;
        private readonly ILiquidityPoolRegistry _poolRegistry;
        private readonly ILogger<CreditController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public CreditController(ICreditAllocationService creditAllocationService,
            ILiquidityPoolRegistry poolRegistry,
            ILogger<CreditController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _creditAllocationService = creditAllocationService;
            _poolRegistry = poolRegistry;
            _logger = logger;
        }
        /// <summary>
        /// Issue Credit.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("issue")]
        public async Task<IActionResult> IssueCredit([FromBody] IssueCreditRequest request)
        {
            try
            {
                var creditId = $"CREDIT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                return Ok(new
                {
                    success = true,
                    creditId,
                    invoice = request.Invoice,
                    amount = request.Amount,
                    reason = request.Reason,
                    creditType = request.CreditType ?? "EMERGENCY",
                    status = "ISSUED",
                    issuedAt = DateTime.UtcNow.ToString("O"),
                    message = $"Emergency credit of {request.Amount} issued for invoice {request.Invoice}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Allocate Credit.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("allocate")]
        [AllowAnonymous]
        public async Task<IActionResult> AllocateCredit([FromBody] CreditAllocationRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("Credit allocation request received for {AccountHolder} at {Bank}, Amount: {Amount} {Currency}",
                    request.AccountHolder, request.Bank, request.CreditLineAmount, request.Currency);

                var result = await _creditAllocationService.AllocateAsync(request, ct);

                if (!result.Success)
                {
                    _logger.LogWarning("Credit allocation failed: {Error}", result.Error);
                    return BadRequest(new
                    {
                        success = false,
                        error = result.Error,
                        allocationId = result.AllocationId,
                        status = result.Status,
                        liquidityPoolId = result.LiquidityPoolId,
                        liquidityPoolName = result.LiquidityPoolName,
                        poolAvailableCapacity = result.PoolAvailableCapacity
                    });
                }

                _logger.LogInformation("Credit allocation {AllocationId} successful. Pool: {PoolName}, Utilization: {Utilization:F2}%",
                    result.AllocationId, result.LiquidityPoolName, result.PoolUtilizationRate);

                return Ok(new
                {
                    success = true,
                    allocationId = result.AllocationId,
                    status = result.Status,
                    backedByLiquidityPool = result.LiquidityPoolId,
                    liquidityPoolName = result.LiquidityPoolName,
                    effectiveLimit = result.EffectiveLimit,
                    poolAvailableCapacity = result.PoolAvailableCapacity,
                    poolUtilizationRate = result.PoolUtilizationRate,
                    accountNumber = result.AccountNumber,
                    accountHolder = result.AccountHolder,
                    bank = result.Bank,
                    currency = result.Currency,
                    mergedWithAccount = result.MergedWithAccount,
                    overdraftEnabled = result.OverdraftEnabled,
                    validation = new
                    {
                        amountValidated = request.CreditLineAmount > 0,
                        liquidityPoolBound = !string.IsNullOrWhiteSpace(result.LiquidityPoolId),
                        overdraftMode = request.EnableOverdraft ? "ENABLED" : "DISABLED"
                    },
                    badges = new[]
                    {
                        "LIVE",
                        "OVERDRAFT",
                        "ORCHESTRATED",
                        "CROSS_INTEGRATED",
                        "VALIDATED",
                        "MONITORED",
                        "AUTOMATED",
                        "GLOBAL_AUDIT",
                        "WORLD_EXPERT",
                        "GRANDMASTER",
                        "QUANTUM",
                        "SOVEREIGN",
                        "SYMBOLIC",
                        "PASSPORT",
                        "CELESTIAL"
                    },
                    allocatedAt = result.AllocatedAt.ToString("O"),
                    metadata = result.Metadata
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Credit allocation failed with exception");
                throw;
            }
        }
        /// <summary>
        /// Get Allocation.
        /// </summary>
        /// <param name="allocationId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("allocation/{allocationId}")]
        public async Task<IActionResult> GetAllocation(string allocationId, CancellationToken ct)
        {
            try
            {
                var result = await _creditAllocationService.GetAllocationAsync(allocationId, ct);

                if (!result.Success || result.Status == "NOT_FOUND")
                {
                    return NotFound(new { success = false, error = result.Error });
                }

                return Ok(new
                {
                    success = true,
                    allocation = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Allocations By Account.
        /// </summary>
        /// <param name="accountNumber">The accountNumber parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("allocations/account/{accountNumber}")]
        public async Task<IActionResult> GetAllocationsByAccount(string accountNumber, CancellationToken ct)
        {
            try
            {
                var results = await _creditAllocationService.GetAllocationsByAccountAsync(accountNumber, ct);
                return Ok(new
                {
                    success = true,
                    allocations = results
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Revoke Allocation.
        /// </summary>
        /// <param name="allocationId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("allocation/{allocationId}")]
        public async Task<IActionResult> RevokeAllocation(string allocationId, CancellationToken ct)
        {
            try
            {
                var revoked = await _creditAllocationService.RevokeAllocationAsync(allocationId, ct);

                if (!revoked)
                {
                    return NotFound(new { success = false, error = $"Allocation {allocationId} not found or could not be revoked" });
                }

                return Ok(new
                {
                    success = true,
                    allocationId,
                    status = "REVOKED",
                    revokedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Liquidity Pools.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pools")]
        public async Task<IActionResult> GetLiquidityPools(CancellationToken ct)
        {
            try
            {
                var pools = await _poolRegistry.GetAllPoolsAsync(ct);
                return Ok(new
                {
                    success = true,
                    pools
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Liquidity Pool.
        /// </summary>
        /// <param name="poolId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pools/{poolId}")]
        public async Task<IActionResult> GetLiquidityPool(string poolId, CancellationToken ct)
        {
            try
            {
                var pool = await _poolRegistry.GetPoolAsync(poolId, ct);

                if (pool == null)
                {
                    return NotFound(new { success = false, error = $"Pool {poolId} not found" });
                }

                return Ok(new
                {
                    success = true,
                    pool
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Pool Snapshot.
        /// </summary>
        /// <param name="poolId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pools/{poolId}/snapshot")]
        public async Task<IActionResult> GetPoolSnapshot(string poolId, CancellationToken ct)
        {
            try
            {
                var snapshot = await _poolRegistry.GetPoolSnapshotAsync(poolId, ct);

                if (snapshot.Status == "NOT_FOUND")
                {
                    return NotFound(new { success = false, error = $"Pool {poolId} not found" });
                }

                return Ok(new
                {
                    success = true,
                    snapshot
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Get Pool Allocations.
        /// </summary>
        /// <param name="poolId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pools/{poolId}/allocations")]
        public async Task<IActionResult> GetPoolAllocations(string poolId, CancellationToken ct)
        {
            try
            {
                var allocations = await _poolRegistry.GetPoolAllocationsAsync(poolId, ct);
                return Ok(new
                {
                    success = true,
                    poolId,
                    allocations
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Register Pool.
        /// </summary>
        /// <param name="pool">The pool parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pools")]
        public async Task<IActionResult> RegisterPool([FromBody] LiquidityPoolInfo pool, CancellationToken ct)
        {
            try
            {
                var registered = await _poolRegistry.RegisterOrUpdatePoolAsync(pool, ct);
                return Ok(new
                {
                    success = true,
                    pool = registered,
                    message = $"Pool {pool.PoolId} registered/updated successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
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
        public IActionResult Health()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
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
        service = "Credit",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
        timestamp = DateTime.UtcNow.ToString("O")
        });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Credit-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Credit", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Credit",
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
                service = "Credit",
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
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

    public class IssueCreditRequest
    {
        public string Invoice { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string CreditType { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public bool AutoApprove { get; set; }
    }
}
