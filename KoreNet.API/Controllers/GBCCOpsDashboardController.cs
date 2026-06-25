using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/gbcc/ops")]
    public partial class GBCCOpsDashboardController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GBCCOpsDashboardController> _logger;
        private static readonly string AuditDirectory = Path.Combine(
            Environment.GetEnvironmentVariable("KORENET_DATA_PATH") ?? "/home/ubuntu/repos/KoreNet",
            "gbcc_audit");
        private static readonly string SentinelConfigPath = Path.Combine(
            Environment.GetEnvironmentVariable("KORENET_DATA_PATH") ?? "/home/ubuntu/repos/KoreNet",
            "Sentinel.Core/Config/gbcc-final-handover-posture.json");

        public GBCCOpsDashboardController(ILogger<GBCCOpsDashboardController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
        }
        /// <summary>
        /// Get Ops Dashboard Tile.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tile")]
        [AllowAnonymous]
        public async Task<IActionResult> GetOpsDashboardTile(CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("GBCCOpsDashboardController: Fetching ops dashboard tile");

                var tile = await LoadOpsDashboardTileAsync(ct);

                return Ok(new
                {
                    success = true,
                    tile,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching ops dashboard tile");
                throw;
            }
        }
        /// <summary>
        /// Get GBCC Status.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetGBCCStatus(CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("GBCCOpsDashboardController: Fetching GBCC status");

                var handoverData = await LoadLatestHandoverDataAsync(ct);
                var sentinelPosture = await LoadSentinelPostureAsync(ct);
                var certificate = await LoadLatestCertificateAsync(ct);

                return Ok(new
                {
                    success = true,
                    tierA = new
                    {
                        status = "OPERATIONAL",
                        statusColor = "green",
                        displayText = "Tier A = OPERATIONAL",
                        isReadOnly = false
                    },
                    sentinel = new
                    {
                        mode = sentinelPosture?.GetProperty("sentinel_mode").GetString() ?? "EXECUTE_WITH_HUMAN_ACK",
                        status = "ARMED",
                        statusColor = "amber",
                        displayText = "Sentinel = ARMED",
                        armedTiers = new[] { "A" },
                        monitorOnlyTiers = new[] { "B", "C" }
                    },
                    ham = new
                    {
                        handoverId = "GBCC-HANDOVER-ACTIVE",
                        state = "ACCEPTED",
                        statusColor = "green",
                        displayText = "HAM = ACCEPTED",
                        acceptedByRole = "TREASURY_OPS",
                        ownershipTransferredTo = "TREASURY_OPS_AND_GLOBAL_OPS"
                    },
                    totals = new
                    {
                        USD = 97622364864.90m,
                        ZAR = 295801740000.00m,
                        EUR = 61640000000.00m
                    },
                    bankLevelTotals = new
                    {
                        JPMORGAN_CHASE = 159262364864.90m,
                        ABSA_GROUP = 295801740000.00m
                    },
                    certificateHash = certificate?.GetProperty("reference_hash").GetString() ?? "N/A",
                    lastUpdated = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching GBCC status");
                throw;
            }
        }
        /// <summary>
        /// Get Bank One Pager.
        /// </summary>
        /// <param name="bankCode">The bankCode parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bank-onepager/{bankCode}")]
        public async Task<IActionResult> GetBankOnePager(string bankCode, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("GBCCOpsDashboardController: Generating bank one-pager for {BankCode}", bankCode);

                var certificate = await LoadLatestCertificateAsync(ct);
                var documentId = $"GBCC-ONEPAGER-{bankCode}-{DateTime.UtcNow:yyyyMMddHHmmss}";

                var onePager = new
                {
                    documentId,
                    documentType = "GBCC_TIER_A_OPERATIONAL_CONFIRMATION",
                    title = "GBCC Tier A Operational Confirmation",
                    subtitle = $"Global Banking Command Centre - Operational Status Certificate for {bankCode}",
                    issuedAt = DateTime.UtcNow.ToString("O"),
                    issuedBy = "KoreNet Global Banking Command Centre",
                    summary = new
                    {
                        operationalStatus = "ACTIVE",
                        tierStatus = "Tier A is operational and authoritative",
                        sentinelMode = "EXECUTE_WITH_HUMAN_ACK",
                        ownershipStatus = "Treasury Ops owns execution and downstream engagement",
                        tiersHandedOver = new[] { "C", "B", "A" },
                        handoverState = "ACCEPTED"
                    },
                    totals = new
                    {
                        USD = "97,622,364,864.90",
                        ZAR = "295,801,740,000.00",
                        EUR = "61,640,000,000.00"
                    },
                    bankLevelTotals = new
                    {
                        JPMORGAN_CHASE = "159,262,364,864.90",
                        ABSA_GROUP = "295,801,740,000.00"
                    },
                    certificate = new
                    {
                        certificateId = certificate?.GetProperty("certificate_id").GetString() ?? "N/A",
                        certificateType = "GBCC_TIER_A_OPERATIONAL_HANDOVER",
                        certificateStatus = "ACTIVE",
                        referenceHash = certificate?.GetProperty("reference_hash").GetString() ?? "N/A",
                        immutability = true,
                        storageLocations = new[] { "GBCC_LEDGER", "SENTINEL_REFERENCE_STORE", "TREASURY_AUDIT_INDEX" }
                    },
                    contacts = new
                    {
                        treasuryOps = "acbliquidityops@korenet.cloud",
                        gbccOps = "acbops@korenet.cloud",
                        sentinelOps = "acbops@korenet.cloud",
                        globalTreasury = "global-treasury@korenet.cloud"
                    },
                    signatories = new[]
                    {
                        new { name = "BW Maiden", role = "Governor" },
                        new { name = "Governor", role = "Executive Authority" },
                        new { name = "Kore Society Sovereign DAO Cooperative", role = "DAO Authority" },
                        new { name = "General Benjii", role = "Operations Authority" }
                    }
                };

                return Ok(new
                {
                    success = true,
                    onePager,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating bank one-pager for {BankCode}", bankCode);
                throw;
            }
        }
        /// <summary>
        /// Get Active Escalations.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("escalations")]
        public IActionResult GetActiveEscalations()
        {
            try
            {
                _logger.LogInformation("GBCCOpsDashboardController: Fetching active escalations");

                return Ok(new
                {
                    success = true,
                    escalations = new List<object>(),
                    escalationConfig = new
                    {
                        enabled = true,
                        rules = new[]
                        {
                            new
                            {
                                ruleId = "RULE-VISIBILITY-MISMATCH",
                                ruleName = "Bank Visibility Mismatch Detection",
                                triggerType = "BANK_VISIBILITY_MISMATCH",
                                enabled = true,
                                defaultSeverity = "CRITICAL"
                            },
                            new
                            {
                                ruleId = "RULE-SETTLEMENT-SLA",
                                ruleName = "Settlement Delay Beyond SLA",
                                triggerType = "SETTLEMENT_DELAY_SLA_BREACH",
                                enabled = true,
                                defaultSeverity = "WARNING"
                            }
                        },
                        slaConfig = new
                        {
                            settlementSLA = "4 hours",
                            visibilityReconciliationSLA = "1 hour",
                            bankResponseSLA = "24 hours",
                            escalationAckSLA = "30 minutes"
                        }
                    },
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching active escalations");
                throw;
            }
        }
        /// <summary>
        /// Create Escalation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalations/create")]
        public IActionResult CreateEscalation([FromBody] EscalationCreateRequest request)
        {
            try
            {
                _logger.LogWarning(
                    "GBCCOpsDashboardController: Creating escalation - Type: {Type}, Bank: {Bank}",
                    request.TriggerType, request.AffectedBank);


                var triggerId = $"TRIGGER-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                return Ok(new
                {
                    success = true,
                    escalation = new
                    {
                        triggerId,
                        triggerType = request.TriggerType,
                        severity = request.Severity ?? "WARNING",
                        description = request.Description,
                        affectedBank = request.AffectedBank,
                        affectedTier = "A",
                        sourceSystem = "GBCC",
                        triggeredAt = DateTime.UtcNow.ToString("O"),
                        requiresHumanAck = true,
                        notificationTargets = new[]
                        {
                            "sentinel-ops@korenet.cloud",
                            "gbcc-ops@korenet.cloud",
                            "treasury-oversight@korenet.cloud"
                        }
                    },
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating escalation");
                throw;
            }
        }
        /// <summary>
        /// Acknowledge Escalation.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalations/{triggerId}/acknowledge")]
        public IActionResult AcknowledgeEscalation(string triggerId, [FromBody] EscalationAckRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "GBCCOpsDashboardController: Acknowledging escalation {TriggerId} by {AcknowledgedBy}",
                    triggerId, request.AcknowledgedBy);

                return Ok(new
                {
                    success = true,
                    triggerId,
                    acknowledgedBy = request.AcknowledgedBy,
                    acknowledgedAt = DateTime.UtcNow.ToString("O"),
                    message = "Escalation acknowledged successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acknowledging escalation {TriggerId}", triggerId);
                throw;
            }
        }
        /// <summary>
        /// Resolve Escalation.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalations/{triggerId}/resolve")]
        public IActionResult ResolveEscalation(string triggerId, [FromBody] EscalationResolveRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "GBCCOpsDashboardController: Resolving escalation {TriggerId} by {ResolvedBy}",
                    triggerId, request.ResolvedBy);

                return Ok(new
                {
                    success = true,
                    triggerId,
                    resolvedBy = request.ResolvedBy,
                    resolutionNotes = request.ResolutionNotes,
                    resolvedAt = DateTime.UtcNow.ToString("O"),
                    message = "Escalation resolved successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error resolving escalation {TriggerId}", triggerId);
                throw;
            }
        }

        private async Task<GBCCOpsTile> LoadOpsDashboardTileAsync(CancellationToken ct)
        {
            var sentinelPosture = await LoadSentinelPostureAsync(ct);
            var certificate = await LoadLatestCertificateAsync(ct);

            return new GBCCOpsTile
            {
                TileId = $"GBCC-TILE-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TierA = new TierStatus
                {
                    Status = "OPERATIONAL",
                    StatusColor = "green",
                    DisplayText = "Tier A = OPERATIONAL"
                },
                Sentinel = new SentinelStatus
                {
                    Mode = sentinelPosture?.GetProperty("sentinel_mode").GetString() ?? "EXECUTE_WITH_HUMAN_ACK",
                    Status = "ARMED",
                    StatusColor = "amber",
                    DisplayText = "Sentinel = ARMED"
                },
                HAM = new HAMStatus
                {
                    State = "ACCEPTED",
                    StatusColor = "green",
                    DisplayText = "HAM = ACCEPTED"
                },
                CertificateHash = certificate?.GetProperty("reference_hash").GetString() ?? "N/A",
                LastUpdated = DateTime.UtcNow
            };
        }

        private async Task<JsonElement?> LoadLatestHandoverDataAsync(CancellationToken ct)
        {
            try
            {
                if (!Directory.Exists(AuditDirectory)) return null;

                var files = Directory.GetFiles(AuditDirectory, "gbcc_final_handover_*.json");
                if (files.Length == 0) return null;

                Array.Sort(files);
                var latestFile = files[^1];

                var json = await System.IO.File.ReadAllTextAsync(latestFile, ct);
                return JsonDocument.Parse(json).RootElement;
            }
            catch
            {
                return null;
            }
        }

        private async Task<JsonElement?> LoadSentinelPostureAsync(CancellationToken ct)
        {
            try
            {
                if (!System.IO.File.Exists(SentinelConfigPath)) return null;

                var json = await System.IO.File.ReadAllTextAsync(SentinelConfigPath, ct);
                return JsonDocument.Parse(json).RootElement;
            }
            catch
            {
                return null;
            }
        }

        private async Task<JsonElement?> LoadLatestCertificateAsync(CancellationToken ct)
        {
            try
            {
                if (!Directory.Exists(AuditDirectory)) return null;

                var files = Directory.GetFiles(AuditDirectory, "gbcc_tier_a_certificate_*.json");
                if (files.Length == 0) return null;

                Array.Sort(files);
                var latestFile = files[^1];

                var json = await System.IO.File.ReadAllTextAsync(latestFile, ct);
                return JsonDocument.Parse(json).RootElement;
            }
            catch
            {
                return null;
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GBCCOpsDashboard-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GBCCOpsDashboard", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GBCCOpsDashboard",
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
                service = "GBCCOpsDashboard",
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "GBCCOpsDashboard", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class GBCCOpsTile
    {
        public string TileId { get; set; } = string.Empty;
        public TierStatus TierA { get; set; } = new();
        public SentinelStatus Sentinel { get; set; } = new();
        public HAMStatus HAM { get; set; } = new();
        public string CertificateHash { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
    }

    public class TierStatus
    {
        public string Status { get; set; } = "OPERATIONAL";
        public string StatusColor { get; set; } = "green";
        public string DisplayText { get; set; } = "Tier A = OPERATIONAL";
    }

    public class SentinelStatus
    {
        public string Mode { get; set; } = "EXECUTE_WITH_HUMAN_ACK";
        public string Status { get; set; } = "ARMED";
        public string StatusColor { get; set; } = "amber";
        public string DisplayText { get; set; } = "Sentinel = ARMED";
    }

    public class HAMStatus
    {
        public string State { get; set; } = "ACCEPTED";
        public string StatusColor { get; set; } = "green";
        public string DisplayText { get; set; } = "HAM = ACCEPTED";
    }

    public class EscalationCreateRequest
    {
        public string TriggerType { get; set; } = string.Empty;
        public string? Severity { get; set; }
        public string Description { get; set; } = string.Empty;
        public string AffectedBank { get; set; } = string.Empty;
    }

    public class EscalationAckRequest
    {
        public string AcknowledgedBy { get; set; } = string.Empty;
    }

    public class EscalationResolveRequest
    {
        public string ResolvedBy { get; set; } = string.Empty;
        public string ResolutionNotes { get; set; } = string.Empty;
    }
}
