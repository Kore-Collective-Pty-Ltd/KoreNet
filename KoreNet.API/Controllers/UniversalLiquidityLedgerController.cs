using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.ULL;
using global::Common.Fabric.Banking;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Validators;
using global::Common.Fabric.CBDC;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class UniversalLiquidityLedgerController : ControllerBase
        {
            private readonly ILogger<UniversalLiquidityLedgerController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IUniversalLiquidityLedgerService _ullService;
        private readonly IGlobalBankingIntegrationService _bankingService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IAzureGlobalValidatorNetwork _validatorNetwork;
        private readonly ICBDCIntegrationService _cbdcService;
        private readonly IULLStateStore _store;
        private readonly IULLLedgerIngestionService _ingestion;

        public UniversalLiquidityLedgerController(
            IUniversalLiquidityLedgerService ullService,
            IGlobalBankingIntegrationService bankingService,
            IRegulatoryComplianceEngine complianceEngine,
            IAzureGlobalValidatorNetwork validatorNetwork,
            ICBDCIntegrationService cbdcService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IULLStateStore store,
            IULLLedgerIngestionService ingestion)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _ullService = ullService;
            _bankingService = bankingService;
            _complianceEngine = complianceEngine;
            _validatorNetwork = validatorNetwork;
            _cbdcService = cbdcService;
            _store = store;
            _ingestion = ingestion;
        }

        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);
        /// <summary>
        /// Get System Status.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetSystemStatus(CancellationToken ct = default)
        {
            var status = await _ullService.GetSystemStatusAsync(ct);
            return Ok(status);
        }
        /// <summary>
        /// Deploy Global System.
        /// </summary>
        /// <param name="config">The config parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("deploy")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> DeployGlobalSystem([FromBody] ULLDeploymentConfig config, CancellationToken ct = default)
        {
            var result = await _ullService.DeployGlobalSystemAsync(config, ct);
            return Ok(result);
        }
        /// <summary>
        /// Get Liquidity Snapshot.
        /// </summary>
        /// <param name="timestamp">The timestamp parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("liquidity/snapshot")]
        public async Task<IActionResult> GetLiquiditySnapshot([FromQuery] DateTime? timestamp, CancellationToken ct = default)
        {
            var snapshotTime = timestamp ?? DateTime.UtcNow;
            var snapshot = await _ullService.ComputeGlobalLiquidityAsync(snapshotTime, ct);
            return Ok(snapshot);
        }

        /// <summary>
        /// Ingest a core-ledger entry envelope directly (replay/backfill path). Same validation
        /// and idempotency as the Service Bus consumer: rejected entries are counted, duplicates
        /// are skipped, nothing is double-applied.
        /// </summary>
        [HttpPost("ingest")]
        public async Task<IActionResult> IngestLedgerEntry([FromBody] ULLCoreLedgerEntry entry, CancellationToken ct = default)
        {
            var result = await _ingestion.IngestAsync(entry, "api:ingest", ct);
            return result.Accepted ? Ok(result) : UnprocessableEntity(result);
        }

        /// <summary>Recent applied journal entries, newest first.</summary>
        [HttpGet("journal")]
        public async Task<IActionResult> GetJournal([FromQuery] int limit = 50, CancellationToken ct = default)
            => Ok(await _store.GetJournalAsync(limit));

        /// <summary>Institutions ULL tracks, with positions and account balances.</summary>
        [HttpGet("institutions")]
        public async Task<IActionResult> GetInstitutions(CancellationToken ct = default)
        {
            var institutions = await _store.GetInstitutionsAsync();
            var positions = await _store.GetPositionsAsync();
            var result = new List<object>();
            foreach (var i in institutions)
            {
                result.Add(new
                {
                    i.InstitutionId, i.Bic, i.Name, i.Region, i.Jurisdiction, i.Type, i.FirstSeenAt,
                    positions = positions.Where(p => p.InstitutionId == i.InstitutionId).ToList(),
                    accounts = await _store.GetAccountPositionsAsync(i.InstitutionId)
                });
            }
            return Ok(result);
        }

        /// <summary>Ingestion liveness: subscription state plus applied/rejected counters.</summary>
        [HttpGet("ingest/stats")]
        public async Task<IActionResult> GetIngestionStats(CancellationToken ct = default)
        {
            var stats = await _store.GetIngestionStatsAsync();
            return Ok(new
            {
                stats.EntriesApplied, stats.DuplicatesSkipped, stats.EntriesRejected,
                stats.LastAppliedAt, stats.LastTrn, stats.AppliedLastMinute, stats.AppliedLastHour,
                subscribed = _ingestion.Subscribed,
                subscribedAt = _ingestion.SubscribedAt,
                subscriptionError = _ingestion.SubscriptionError
            });
        }

        /// <summary>Release a CBDC circuit breaker for a jurisdiction.</summary>
        [HttpPost("emergency/circuit-breaker/{jurisdiction}/release")]
        public async Task<IActionResult> ReleaseCircuitBreaker(string jurisdiction, CancellationToken ct = default)
        {
            var released = await _cbdcService.ReleaseEmergencyCircuitBreakerAsync(jurisdiction, User?.Identity?.Name ?? "api", ct);
            return released ? Ok(new { released = true, jurisdiction }) : NotFound(new { released = false, jurisdiction, detail = "no engaged circuit breaker for this jurisdiction" });
        }
        /// <summary>
        /// Validate Compliance.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("compliance/validate")]
        public async Task<IActionResult> ValidateCompliance(CancellationToken ct = default)
        {
            var result = await _ullService.ValidateGlobalComplianceAsync(ct);
            return Ok(result);
        }
        /// <summary>
        /// Integrate Banking.
        /// </summary>
        /// <param name="bankIds">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("banking/integrate")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> IntegrateBanking([FromBody] List<string> bankIds, CancellationToken ct = default)
        {
            var result = await _ullService.IntegrateGlobalBankingAsync(bankIds, ct);
            return Ok(result);
        }
        /// <summary>
        /// Get Validator Network Status.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("validators/status")]
        public async Task<IActionResult> GetValidatorNetworkStatus(CancellationToken ct = default)
        {
            var status = await _validatorNetwork.GetNetworkStatusAsync(ct);
            return Ok(status);
        }
        /// <summary>
        /// Deploy Validator.
        /// </summary>
        /// <param name="region">The region parameter.</param>
        /// <param name="config">The config parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validators/deploy")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> DeployValidator([FromQuery] string region, [FromBody] ValidatorConfig config, CancellationToken ct = default)
        {
            var result = await _validatorNetwork.DeployValidatorToRegionAsync(region, config, ct);
            return Ok(result);
        }
        /// <summary>
        /// Connect CBDC.
        /// </summary>
        /// <param name="centralBankId">The unique identifier.</param>
        /// <param name="config">The config parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cbdc/connect")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> ConnectCBDC([FromQuery] string centralBankId, [FromBody] CBDCConnectionConfig config, CancellationToken ct = default)
        {
            var result = await _cbdcService.ConnectToCentralBankAsync(centralBankId, config, ct);
            return Ok(result);
        }
        /// <summary>
        /// Issue CBDC.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cbdc/issue")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> IssueCBDC([FromBody] CBDCIssuanceRequest request, CancellationToken ct = default)
        {
            var result = await _cbdcService.IssueCBDCAsync(request, ct);
            return Ok(result);
        }
        /// <summary>
        /// Transfer CBDC.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cbdc/transfer")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> TransferCBDC([FromBody] CBDCTransferRequest request, CancellationToken ct = default)
        {
            var result = await _cbdcService.TransferCBDCAsync(request, ct);
            return Ok(result);
        }
        /// <summary>
        /// Validate Basel Compliance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("compliance/basel")]
        public async Task<IActionResult> ValidateBaselCompliance([FromBody] BaselComplianceRequest request, CancellationToken ct = default)
        {
            var result = await _complianceEngine.ValidateBaselIIIComplianceAsync(request, ct);
            return Ok(result);
        }
        /// <summary>
        /// Validate FATF Compliance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("compliance/fatf")]
        public async Task<IActionResult> ValidateFATFCompliance([FromBody] FatfTravelRuleRequest request, CancellationToken ct = default)
        {
            var result = await _complianceEngine.ValidateFATFTravelRuleAsync(request, ct);
            return Ok(result);
        }
        /// <summary>
        /// Validate OFAC Compliance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("compliance/ofac")]
        public async Task<IActionResult> ValidateOFACCompliance([FromBody] OfacSanctionsRequest request, CancellationToken ct = default)
        {
            var result = await _complianceEngine.ValidateOFACSanctionsAsync(request, ct);
            return Ok(result);
        }
        /// <summary>
        /// Trigger Emergency Circuit Breaker.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("emergency/circuit-breaker")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> TriggerEmergencyCircuitBreaker([FromBody] EmergencyCircuitBreakerRequest request, CancellationToken ct = default)
        {
            var result = await _cbdcService.TriggerEmergencyCircuitBreakerAsync(request, ct);
            return Ok(result);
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
        public async Task<IActionResult> Metrics()
        {
            if (!_store.IsAvailable)
                return StatusCode(503, new { service = "UniversalLiquidityLedger", status = "UNAVAILABLE", detail = "state store disconnected", timestamp = DateTime.UtcNow.ToString("O") });
            var (requests, errors) = await _store.GetRequestCountersAsync();
            var ing = await _store.GetIngestionStatsAsync();
            return Ok(new
            {
                service = "UniversalLiquidityLedger",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = requests,
                errorCount = errors,
                ledgerEntriesApplied = ing.EntriesApplied,
                ledgerEntriesRejected = ing.EntriesRejected,
                duplicatesSkipped = ing.DuplicatesSkipped,
                appliedLastMinute = ing.AppliedLastMinute,
                appliedLastHour = ing.AppliedLastHour,
                lastAppliedAt = ing.LastAppliedAt,
                lastTrn = ing.LastTrn,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "UniversalLiquidityLedger-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("UniversalLiquidityLedger", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "UniversalLiquidityLedger",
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "UniversalLiquidityLedger",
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
            return ProductionEndpointUnavailable("gfo/execute");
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
        return ProductionEndpointUnavailable("cross-integration/sync");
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
        return ProductionEndpointUnavailable("orchestrator/execute");
    }

}

}
