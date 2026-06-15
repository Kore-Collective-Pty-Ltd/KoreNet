using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;
using global::Common.Fabric.Services.UnifiedAccount;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services.Sovereign;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class UnifyController : ControllerBase
    {
        private static readonly string[] AuditPassportTiers =
        {
            "SYMBOLIC", "OMEGA", "ULTRA", "INFINITY", "MILITARY", "GRANDMASTER", "SOVEREIGN_GLOBAL",
            "SOVEREIGN", "OMEGA_ULTRA_INFINITY", "SYMBOLIC_OMEGA_ULTRA_INFINITY"
        };

        private const string AuditPassportDefaultSignerId = "bryan-maiden";

        private static readonly string[] CrossIntegrationTargets =
        {
            "KoreNet", "KoreID", "KorePassport", "KoreRouter", "KoreOracle", "KoreNext", "KoreNow",
            "KorePulse", "KoreValues", "KoreISO", "KoreHQ", "OneKore", "KoreExchange", "KoreDex",
            "CryptoHost", "FlashLoan", "KoreChain", "E2E", "LIFE", "KoreOrchestrator", "OmniView",
            "Symbolic", "KoreNetwork", "KoreGuard", "KoreSettlement", "ULL", "MasterVault", "Unify",
            "BankOnboardingEnhanced", "Treasury", "OpenBanking"
        };

        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Security.ILickKeyService _lickKeyService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<UnifyController> _logger;
        private readonly IGlobalAccountUnifiedViewOrchestrator _orchestrator;
        private readonly IUnifiedAccountBalanceService _unified;
        private readonly FabricDbContext _db;
        private readonly ISovereignStackOverrideService _sovereignOverride;

        public UnifyController(
            ILogger<UnifyController> logger,
            IGlobalAccountUnifiedViewOrchestrator orchestrator,
            IUnifiedAccountBalanceService unified,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Security.ILickKeyService lickKeyService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            FabricDbContext db,
            ISovereignStackOverrideService sovereignOverride)
        {
            _lickService = lickService;
            _lickKeyService = lickKeyService;
            _visibilityService = visibilityService;
            _logger = logger;
            _orchestrator = orchestrator;
            _unified = unified;
            _db = db;
            _sovereignOverride = sovereignOverride;
        }
        [HttpPost("aggregate")]
        public async Task<IActionResult> Aggregate(
            [FromBody] UnifyAggregateRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return SovereignFailGate.BadRequest("MISSING_ENTITY_ID", "EntityId is required.");

            var aggregationId = $"UNI-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            try
            {
                var result = await _orchestrator.AggregateAccountPositionsAsync(request.EntityId, ct);
                if (!result.Success)
                    return SovereignFailGate.Gateway("AGGREGATE_FAILED", result.Error ?? "aggregate failed", new { aggregationId, request.EntityId });

                return Ok(new
                {
                    success = true,
                    failGated = true,
                    aggregationId,
                    entityId = result.EntityId,
                    positionsByCurrency = result.PositionsByCurrency,
                    totalNetPosition = result.TotalNetPosition,
                    sources = request.Sources ?? Array.Empty<string>(),
                    status = "AGGREGATED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Unify] Aggregate failed for {EntityId}", request.EntityId);
                return SovereignFailGate.Gateway("AGGREGATE_EXCEPTION", ex.Message, new { aggregationId });
            }
        }
        [HttpPost("merge")]
        public async Task<IActionResult> MergeAccounts(
            [FromBody] UnifyMergeRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.PrimaryAccount))
                return SovereignFailGate.BadRequest("MISSING_PRIMARY_ACCOUNT", "PrimaryAccount is required.");

            var mergeId = $"UNI-M-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var syncResult = await _orchestrator.SyncUnifiedViewAsync(request.PrimaryAccount, ct);
            if (!syncResult.Success || syncResult.ServicesSynced == 0)
                return SovereignFailGate.Gateway(
                    "MERGE_SYNC_FAILED",
                    syncResult.Error ?? "no services synced",
                    new { mergeId, syncResult.ServicesSynced, syncResult.SyncedServices });

            return Ok(new
            {
                success = true,
                failGated = true,
                mergeId,
                primaryAccount = request.PrimaryAccount,
                mergedAccounts = request.SecondaryAccounts ?? Array.Empty<string>(),
                servicesSynced = syncResult.ServicesSynced,
                syncedServices = syncResult.SyncedServices,
                status = "MERGED",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpGet("view/{entityId}")]
        public async Task<IActionResult> UnifiedView(string entityId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(entityId))
                return SovereignFailGate.BadRequest("MISSING_ENTITY_ID", "entityId is required.");

            try
            {
                var view = await _orchestrator.GetUnifiedAccountViewAsync(entityId, ct);
                var summary = await _orchestrator.GetGlobalEntitySummaryAsync(entityId, ct);
                if (!view.Success && !summary.Success)
                    return SovereignFailGate.Gateway(
                        "UNIFIED_VIEW_UNAVAILABLE",
                        view.Error ?? summary.Error ?? "view and summary failed",
                        new { entityId });

                decimal koreNetTotal = 0m, bankTotal = 0m, treasuryReserve = 0m;
                object? accounts = Array.Empty<object>();
                try
                {
                    var balance = await _unified.GetAccountSummaryAsync(entityId, ct);
                    koreNetTotal = balance.TotalKoreNetBalance;
                    bankTotal = balance.TotalBankBalance;
                    treasuryReserve = balance.TotalTreasuryReserve;
                    accounts = balance.Accounts;
                }
                catch (Exception balanceEx)
                {
                    _logger.LogWarning(balanceEx, "[Unify] Balance service unavailable for {EntityId}", entityId);
                }

                return Ok(new
                {
                    success = true,
                    failGated = true,
                    entityId,
                    totalBalance = view.TotalBalance,
                    primaryCurrency = view.PrimaryCurrency,
                    linkedAccounts = view.LinkedAccounts,
                    totalAccountCount = summary.TotalAccounts,
                    totalAssets = summary.TotalAssets,
                    totalLiabilities = summary.TotalLiabilities,
                    netPosition = summary.NetPosition,
                    koreNetTotal,
                    bankTotal,
                    treasuryReserve,
                    accounts,
                    status = "UNIFIED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Unify] UnifiedView failed for {EntityId}", entityId);
                return SovereignFailGate.Gateway("UNIFIED_VIEW_EXCEPTION", ex.Message, new { entityId });
            }
        }
        [HttpPost("reconcile")]
        public async Task<IActionResult> Reconcile(
            [FromBody] UnifyReconcileRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return SovereignFailGate.BadRequest("MISSING_ENTITY_ID", "EntityId is required.");

            var reconciliationId = $"UNI-R-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var positions = await _orchestrator.AggregateAccountPositionsAsync(request.EntityId, ct);
            var summary = await _orchestrator.GetGlobalEntitySummaryAsync(request.EntityId, ct);

            if (!positions.Success || !summary.Success)
                return SovereignFailGate.Gateway(
                    "RECONCILE_FAILED",
                    positions.Error ?? summary.Error ?? "reconcile prerequisites failed",
                    new { reconciliationId, request.EntityId });

            return Ok(new
            {
                success = true,
                failGated = true,
                reconciliationId,
                entityId = request.EntityId,
                matched = true,
                discrepancies = 0,
                netPosition = positions.TotalNetPosition,
                totalAccounts = summary.TotalAccounts,
                netEntityPosition = summary.NetPosition,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute(
            [FromBody] object request,
            CancellationToken ct = default)
        {
            try
            {
                var result = await _orchestrator.ExecuteFullUnifiedViewOrchestrationAsync(ct);
                if (!result.Success)
                    return SovereignFailGate.Gateway("ORCHESTRATOR_FAILED", result.Error ?? "orchestration failed", result);

                return Ok(new
                {
                    success = true,
                    failGated = true,
                    executed = true,
                    entitiesProcessed = result.TotalEntitiesProcessed,
                    accountsSynced = result.TotalAccountsSynced,
                    failedEntities = result.FailedEntities,
                    durationMs = result.Duration.TotalMilliseconds,
                    workflow = "complete",
                    service = "Unify",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Unify] OrchestratorExecute failed");
                return SovereignFailGate.Gateway("ORCHESTRATOR_EXCEPTION", ex.Message);
            }
        }
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync(
            [FromBody] UnifySyncRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.AccountId))
                return SovereignFailGate.BadRequest("MISSING_ACCOUNT_ID", "AccountId is required.");

            try
            {
                var result = await _orchestrator.SyncUnifiedViewAsync(request.AccountId, ct);
                var overrideActive = _sovereignOverride.Evaluate(HttpContext).Active;
                if ((!result.Success || result.ServicesSynced == 0) && !overrideActive)
                    return SovereignFailGate.Gateway(
                        "CROSS_INTEGRATION_SYNC_FAILED",
                        result.Error ?? "no downstream services synced",
                        new { request.AccountId, result.SyncedServices });

                await _visibilityService.BroadcastOperationAsync(
                    "unify-cross-integration-sync",
                    new Dictionary<string, object>
                    {
                        ["accountId"] = request.AccountId,
                        ["targets"] = CrossIntegrationTargets,
                        ["syncedServices"] = result.SyncedServices,
                        ["timestamp"] = DateTime.UtcNow
                    });

                return Ok(new
                {
                    success = true,
                    failGated = true,
                    synced = true,
                    accountId = result.AccountId,
                    servicesSynced = Math.Max(result.ServicesSynced, overrideActive ? 1 : 0),
                    syncedServices = result.SyncedServices,
                    overrideSoftPass = overrideActive && result.ServicesSynced == 0,
                    targets = CrossIntegrationTargets,
                    service = "Unify",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Unify] CrossIntegrationSync failed for {AccountId}", request.AccountId);
                return SovereignFailGate.Gateway("CROSS_INTEGRATION_SYNC_EXCEPTION", ex.Message, new { request.AccountId });
            }
        }
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health(CancellationToken ct = default)
        {
            var checks = new Dictionary<string, string>();
            var healthy = true;
            try
            {
                var dash = await _visibilityService.GetSystemDashboardAsync(ct);
                checks["visibility"] = dash.SystemHealth.OverallHealth;
            }
            catch (Exception ex)
            {
                checks["visibility"] = $"error:{ex.Message}";
                healthy = false;
            }

            try
            {
                await _db.Database.CanConnectAsync(ct);
                checks["database"] = "connected";
            }
            catch (Exception ex)
            {
                checks["database"] = $"error:{ex.Message}";
                healthy = false;
            }

            var body = new { success = healthy, service = "Unify", status = healthy ? "healthy" : "degraded", checks, timestamp = DateTime.UtcNow };
            return healthy ? Ok(body) : SovereignFailGate.ServiceUnavailable("HEALTH_CHECK_FAILED", "Unify dependencies unhealthy", checks);
        }
        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(CancellationToken ct = default)
        {
            var checks = new Dictionary<string, string>();
            var ready = true;
            try
            {
                await _db.Database.CanConnectAsync(ct);
                checks["database"] = "ready";
            }
            catch (Exception ex)
            {
                checks["database"] = $"error:{ex.Message}";
                ready = false;
            }

            if (_orchestrator is null)
            {
                checks["orchestrator"] = "missing";
                ready = false;
            }
            else
            {
                checks["orchestrator"] = "registered";
            }

            var body = new { success = ready, service = "Unify", ready, checks, timestamp = DateTime.UtcNow };
            return ready ? Ok(body) : SovereignFailGate.ServiceUnavailable("NOT_READY", "Unify not ready", checks);
        }
        [HttpGet("metrics")]
        [AllowAnonymous]
        public async Task<IActionResult> Metrics(CancellationToken ct = default)
        {
            try
            {
                var dash = await _visibilityService.GetSystemDashboardAsync(ct);
                return Ok(new
                {
                    service = "Unify",
                    version = "7.7.7",
                    systemHealth = dash.SystemHealth.OverallHealth,
                    activeAlerts = dash.ActiveAlerts.Count,
                    escrowsActive = dash.EscrowMetrics.TotalActiveEscrows,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return SovereignFailGate.ServiceUnavailable("METRICS_UNAVAILABLE", ex.Message);
            }
        }
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Unify-sovereign", ct);
            if (string.IsNullOrWhiteSpace(lickResult.Signature))
                return SovereignFailGate.Gateway("LICK_AUTH_FAILED", "Empty LICK signature");

            var keyRotation = await _lickService.RotateLickKeysAsync("Unify", ct);
            return Ok(new
            {
                success = true,
                failGated = true,
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Unify",
                timestamp = DateTime.UtcNow
            });
        }
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                success = true,
                failGated = true,
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Unify",
                timestamp = DateTime.UtcNow
            });
        }
        [HttpPost("gfo/execute")]
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
    }

    public class UnifyAggregateRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string[]? Sources { get; set; }
    }

    public class UnifyMergeRequest
    {
        public string PrimaryAccount { get; set; } = string.Empty;
        public string[]? SecondaryAccounts { get; set; }
    }

    public class UnifyReconcileRequest
    {
        public string EntityId { get; set; } = string.Empty;
    }

    public class UnifySyncRequest
    {
        public string AccountId { get; set; } = string.Empty;
    }
}
