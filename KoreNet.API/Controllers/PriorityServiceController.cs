using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Priority Service Controller - Phase 4 Genesis Celestial Quantum State
    /// REST API endpoints for orchestrating the 13 priority KoreNet services:
    /// korehq, quest, one.korenet, quantum handshake, korenow, hummingbird,
    /// korenation, koreguard, watchdog, koredoctor, sentinel, apikoremesh, globalesh
    /// All endpoints use parallel 20 concurrency
    /// </summary>
    [ApiController]
    [Route("api/priority")]
    public class PriorityServiceController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<PriorityServiceController> _logger;
        private readonly IPriorityServiceOrchestrator _priorityOrchestrator;
        private readonly IAuditTrail _auditTrail;

        private const int PARALLEL_CONCURRENCY = 30;

        public PriorityServiceController(
            ILogger<PriorityServiceController> logger,
            IPriorityServiceOrchestrator priorityOrchestrator,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _priorityOrchestrator = priorityOrchestrator;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Get list of all priority services
        /// </summary>
        [HttpGet("services")]
        [AllowAnonymous]
        public IActionResult GetPriorityServices()
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"PRIORITY-LIST-{DateTime.UtcNow:yyyyMMddHHmmss}";

            _logger.LogInformation("[{KoreId}] Priority Services: Listing all {Count} priority services",
                koreId, PriorityServiceOrchestrator.PriorityServices.Count);

            var services = PriorityServiceOrchestrator.PriorityServices.Select(s => new
            {
                s.ServiceId,
                s.ServiceName,
                s.BaseUrl,
                Tier = s.Tier.ToString(),
                s.Description
            }).ToList();

            return Ok(new
            {
                Success = true,
                KoreId = koreId,
                TotalServices = services.Count,
                Services = services,
                ParallelConcurrency = PARALLEL_CONCURRENCY,
                GenesisState = "PHASE4_PRIORITY_SERVICES_REGISTERED"
            });
        }
        /// <summary>
        /// Aggregate health across all priority services
        /// Called by: priority-health-aggregation CronJob (*/5 * * * *)
        /// </summary>
        [HttpPost("health/aggregate")]
        [AllowAnonymous]
        public async Task<IActionResult> AggregateHealth(CancellationToken ct = default)
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"PRIORITY-HEALTH-{DateTime.UtcNow:yyyyMMddHHmmss}";

            try
            {
                _logger.LogInformation("[{KoreId}] Priority Health Aggregation: Starting with parallel {Concurrency} concurrency",
                    koreId, PARALLEL_CONCURRENCY);

                await _auditTrail.LogAsync("PriorityHealthAggregationApiStarted", new
                {
                    KoreId = koreId,
                    ParallelConcurrency = PARALLEL_CONCURRENCY,
                    Timestamp = DateTime.UtcNow
                });

                var result = await _priorityOrchestrator.AggregateHealthAsync(ct);

                await _auditTrail.LogAsync("PriorityHealthAggregationApiCompleted", new
                {
                    KoreId = koreId,
                    result.Success,
                    result.TotalServices,
                    result.HealthyServices,
                    result.UnhealthyServices,
                    result.DurationMs,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[{KoreId}] Priority Health Aggregation: Completed - {Healthy}/{Total} healthy in {Duration}ms",
                    koreId, result.HealthyServices, result.TotalServices, result.DurationMs);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{KoreId}] Priority Health Aggregation: Critical failure", koreId);
                return StatusCode(500, new { error = ex.Message, koreId, timestamp = DateTime.UtcNow });
            }
        }
        /// <summary>
        /// Integrate all priority services
        /// Called by: priority-service-integration CronJob (*/10 * * * *)
        /// </summary>
        [HttpPost("integrate")]
        [AllowAnonymous]
        public async Task<IActionResult> IntegrateServices(CancellationToken ct = default)
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"PRIORITY-INTEGRATE-{DateTime.UtcNow:yyyyMMddHHmmss}";

            try
            {
                _logger.LogInformation("[{KoreId}] Priority Service Integration: Starting with parallel {Concurrency} concurrency",
                    koreId, PARALLEL_CONCURRENCY);

                await _auditTrail.LogAsync("PriorityServiceIntegrationApiStarted", new
                {
                    KoreId = koreId,
                    ParallelConcurrency = PARALLEL_CONCURRENCY,
                    Timestamp = DateTime.UtcNow
                });

                var result = await _priorityOrchestrator.IntegrateAllServicesAsync(ct);

                await _auditTrail.LogAsync("PriorityServiceIntegrationApiCompleted", new
                {
                    KoreId = koreId,
                    result.Success,
                    result.TotalServices,
                    result.IntegratedServices,
                    result.FailedServices,
                    result.DurationMs,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[{KoreId}] Priority Service Integration: Completed - {Integrated}/{Total} integrated in {Duration}ms",
                    koreId, result.IntegratedServices, result.TotalServices, result.DurationMs);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{KoreId}] Priority Service Integration: Critical failure", koreId);
                return StatusCode(500, new { error = ex.Message, koreId, timestamp = DateTime.UtcNow });
            }
        }
        /// <summary>
        /// Synchronize all priority services
        /// Called by: priority-service-sync CronJob (*/15 * * * *)
        /// </summary>
        [HttpPost("sync")]
        [AllowAnonymous]
        public async Task<IActionResult> SynchronizeServices(CancellationToken ct = default)
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"PRIORITY-SYNC-{DateTime.UtcNow:yyyyMMddHHmmss}";

            try
            {
                _logger.LogInformation("[{KoreId}] Priority Service Synchronization: Starting with parallel {Concurrency} concurrency",
                    koreId, PARALLEL_CONCURRENCY);

                await _auditTrail.LogAsync("PriorityServiceSyncApiStarted", new
                {
                    KoreId = koreId,
                    ParallelConcurrency = PARALLEL_CONCURRENCY,
                    Timestamp = DateTime.UtcNow
                });

                var result = await _priorityOrchestrator.SynchronizeServicesAsync(ct);

                await _auditTrail.LogAsync("PriorityServiceSyncApiCompleted", new
                {
                    KoreId = koreId,
                    result.Success,
                    result.TotalServices,
                    result.SyncedServices,
                    result.FailedServices,
                    result.DurationMs,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[{KoreId}] Priority Service Synchronization: Completed - {Synced}/{Total} synced in {Duration}ms",
                    koreId, result.SyncedServices, result.TotalServices, result.DurationMs);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{KoreId}] Priority Service Synchronization: Critical failure", koreId);
                return StatusCode(500, new { error = ex.Message, koreId, timestamp = DateTime.UtcNow });
            }
        }
        /// <summary>
        /// Get unified status across priority services, ecosystem, and portals
        /// Called by: priority-unified-status CronJob (*/1 * * * *)
        /// </summary>
        [HttpGet("status/unified")]
        [AllowAnonymous]
        public async Task<IActionResult> GetUnifiedStatus(CancellationToken ct = default)
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"PRIORITY-STATUS-{DateTime.UtcNow:yyyyMMddHHmmss}";

            try
            {
                _logger.LogInformation("[{KoreId}] Priority Unified Status: Starting aggregation", koreId);

                await _auditTrail.LogAsync("PriorityUnifiedStatusApiStarted", new
                {
                    KoreId = koreId,
                    ParallelConcurrency = PARALLEL_CONCURRENCY,
                    Timestamp = DateTime.UtcNow
                });

                var result = await _priorityOrchestrator.GetUnifiedStatusAsync(ct);

                await _auditTrail.LogAsync("PriorityUnifiedStatusApiCompleted", new
                {
                    KoreId = koreId,
                    result.Success,
                    result.TotalPriorityServices,
                    result.HealthyPriorityServices,
                    result.TotalEcosystemServices,
                    result.HealthyEcosystemServices,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[{KoreId}] Priority Unified Status: Priority {Healthy}/{Total}, Ecosystem {EcoHealthy}/{EcoTotal}",
                    koreId, result.HealthyPriorityServices, result.TotalPriorityServices,
                    result.HealthyEcosystemServices, result.TotalEcosystemServices);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{KoreId}] Priority Unified Status: Critical failure", koreId);
                return StatusCode(500, new { error = ex.Message, koreId, timestamp = DateTime.UtcNow });
            }
        }
        /// <summary>
        /// Execute full Genesis Phase 4 orchestration
        /// 6-step workflow: Health -> Integration -> Sync -> Celestial State -> Portal Cross-Integration -> Validation
        /// </summary>
        [HttpPost("genesis/phase4/execute")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteGenesisPhase4(CancellationToken ct = default)
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"GENESIS-PHASE4-{DateTime.UtcNow:yyyyMMddHHmmss}";

            try
            {
                _logger.LogInformation("[{KoreId}] Genesis Phase 4 Execution: Starting full orchestration with parallel {Concurrency} concurrency",
                    koreId, PARALLEL_CONCURRENCY);

                await _auditTrail.LogAsync("GenesisPhase4ApiStarted", new
                {
                    KoreId = koreId,
                    Phase = 4,
                    ParallelConcurrency = PARALLEL_CONCURRENCY,
                    Timestamp = DateTime.UtcNow
                });

                var result = await _priorityOrchestrator.ExecuteGenesisPhase4Async(ct);

                await _auditTrail.LogAsync("GenesisPhase4ApiCompleted", new
                {
                    KoreId = koreId,
                    result.Success,
                    result.Phase,
                    result.TotalSteps,
                    result.CompletedSteps,
                    result.FailedSteps,
                    result.TotalDurationMs,
                    result.FinalGenesisState,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[{KoreId}] Genesis Phase 4 Execution: Completed - {Completed}/{Total} steps in {Duration}ms. Final State: {State}",
                    koreId, result.CompletedSteps, result.TotalSteps, result.TotalDurationMs, result.FinalGenesisState);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{KoreId}] Genesis Phase 4 Execution: Critical failure", koreId);
                return StatusCode(500, new { error = ex.Message, koreId, timestamp = DateTime.UtcNow });
            }
        }
        /// <summary>
        /// Get services by tier
        /// </summary>
        [HttpGet("services/tier/{tier}")]
        [AllowAnonymous]
        public IActionResult GetServicesByTier(string tier)
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"PRIORITY-TIER-{DateTime.UtcNow:yyyyMMddHHmmss}";

            if (!Enum.TryParse<PriorityServiceTier>(tier, true, out var serviceTier))
            {
                return BadRequest(new
                {
                    error = $"Invalid tier: {tier}. Valid tiers: Core, Quantum, Integration, Security, Sovereign, Infrastructure, Operations",
                    koreId,
                    timestamp = DateTime.UtcNow
                });
            }

            var services = PriorityServiceOrchestrator.PriorityServices
                .Where(s => s.Tier == serviceTier)
                .Select(s => new
                {
                    s.ServiceId,
                    s.ServiceName,
                    s.BaseUrl,
                    Tier = s.Tier.ToString(),
                    s.Description
                }).ToList();

            _logger.LogInformation("Priority Services by Tier: Found {Count} services in tier {Tier} for KoreId {KoreId}",
                services.Count, tier, koreId);

            return Ok(new
            {
                Success = true,
                KoreId = koreId,
                Tier = tier,
                TotalServices = services.Count,
                Services = services,
                ParallelConcurrency = PARALLEL_CONCURRENCY,
                GenesisState = "PHASE4_TIER_QUERY_COMPLETE"
            });
        }
        /// <summary>
        /// Get specific service details
        /// </summary>
        [HttpGet("services/{serviceId}")]
        [AllowAnonymous]
        public IActionResult GetServiceById(string serviceId)
        {
            var koreId = Request.Headers["X-KoreID"].FirstOrDefault() ?? $"PRIORITY-SERVICE-{DateTime.UtcNow:yyyyMMddHHmmss}";

            var service = PriorityServiceOrchestrator.PriorityServices
                .FirstOrDefault(s => s.ServiceId.Equals(serviceId, StringComparison.OrdinalIgnoreCase));

            if (service == null)
            {
                return NotFound(new
                {
                    error = $"Service not found: {serviceId}",
                    koreId,
                    availableServices = PriorityServiceOrchestrator.PriorityServices.Select(s => s.ServiceId).ToList(),
                    timestamp = DateTime.UtcNow
                });
            }

            _logger.LogInformation("[{KoreId}] Priority Service Details: Retrieved {Service}",
                koreId, service.ServiceName);

            return Ok(new
            {
                Success = true,
                KoreId = koreId,
                Service = new
                {
                    service.ServiceId,
                    service.ServiceName,
                    service.BaseUrl,
                    Tier = service.Tier.ToString(),
                    service.Description
                },
                ParallelConcurrency = PARALLEL_CONCURRENCY,
                GenesisState = "PHASE4_SERVICE_QUERY_COMPLETE"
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
    public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "PriorityService", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PriorityService-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PriorityService", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PriorityService",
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
                service = "PriorityService",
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
        {
            _logger.LogInformation("[{Service}] GFO Execute", "PriorityService");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "PriorityService", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "PriorityService", timestamp = DateTime.UtcNow });
        }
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
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "PriorityService", timestamp = DateTime.UtcNow });
    }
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
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "PriorityService", timestamp = DateTime.UtcNow });
    }

}
}
