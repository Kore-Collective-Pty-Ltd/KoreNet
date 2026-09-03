using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using global::Common.Fabric.Audit;
using Fabric.Data.Entities;
using System.Text.Json;
using KoreNet.API.Models;
using global::Common.Fabric.Services;
using KoreNet.API.Services;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class CoreLedgerController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IAuthServiceHealthProbe _healthProbe;
        private readonly ILogger<CoreLedgerController> _logger;

        public CoreLedgerController(
            FabricDbContext dbContext,
            IAuditTrail auditTrail,
            ILogger<CoreLedgerController> logger,
            IAuthServiceHealthProbe healthProbe,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _healthProbe = healthProbe;
            _dbContext = dbContext;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Register a new instrument (NCD, bond, etc.) with CoreLedger
        /// </summary>
        [HttpPost("register-instrument")]
        [Authorize]
        public Task<IActionResult> RegisterInstrument([FromBody] InstrumentRegistrationRequest request)
        {
            _logger.LogInformation("Registering instrument: {InstrumentType} - {InstrumentId}",
                request.InstrumentType, request.InstrumentId);

            return ProductionEndpointHelper.ResolveAsync(this, "coreledger/register-instrument", request);
        }

        /// <summary>
        /// Get instrument details by ID
        /// </summary>
        [HttpGet("instruments/{instrumentId}")]
        [Authorize]
        public Task<IActionResult> GetInstrument(string instrumentId)
        {
            _logger.LogInformation("Retrieving CoreLedger instrument {InstrumentId}", instrumentId);
            return ProductionEndpointHelper.ResolveAsync(this, "coreledger/instruments/get", new { instrumentId });
        }
        /// <summary>
        /// Health check for CoreLedger service
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health(CancellationToken ct = default)
        {
            var report = await _healthProbe.ProbeAsync("CoreLedger", ct: ct);
            var payload = new
            {
                status = report.Status,
                service = "CoreLedger",
                version = "7.7.7",
                timestamp = report.Timestamp,
                lick = new { available = report.LickAvailable, variants = report.LickVariants, error = report.LickError },
                visibility = new { available = report.VisibilityAvailable, modes = report.VisibilityModes, overallHealth = report.OverallHealth, error = report.VisibilityError }
            };
            return report.Status == "unhealthy"
                ? StatusCode(503, payload)
                : Ok(payload);
        }

        private string ComputeSHA256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(input);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }
        /// <summary>
        /// Get Ledger Progression.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("progression")]
        [Authorize]
        public async Task<IActionResult> GetLedgerProgression()
        {
            var statuses = await _dbContext.PaymentStatusViews
                .AsNoTracking()
                .Select(payment => new
                {
                    payment.CurrentState,
                    payment.VisibilityState,
                    payment.CustomerVisible,
                    payment.FundsAvailable,
                    payment.IsFrozen
                })
                .ToListAsync();

            var terminalFailureStates = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
            {
                "REJECTED", "RETURNED", "FAILED", "BLOCKED", "IMPAIRED"
            };

            return Ok(new
            {
                success = true,
                source = "payment_status_view",
                totalPayments = statuses.Count,
                progression = new
                {
                    visible = statuses.Count(payment => payment.CustomerVisible ||
                        string.Equals(payment.VisibilityState, "VISIBLE", StringComparison.OrdinalIgnoreCase)),
                    dependable = (int?)null,
                    available = statuses.Count(payment => payment.FundsAvailable),
                    spendable = statuses.Count(payment =>
                        string.Equals(payment.CurrentState, "SPENDABLE", StringComparison.OrdinalIgnoreCase)),
                    held = statuses.Count(payment => payment.IsFrozen ||
                        string.Equals(payment.VisibilityState, "HELD_POST_CREDIT", StringComparison.OrdinalIgnoreCase)),
                    rejected = statuses.Count(payment => terminalFailureStates.Contains(payment.CurrentState))
                },
                dependableEvidenceAvailable = false,
                dependableEvidenceUnavailableReason = "The payment status projection does not persist a dependable state.",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Bonds Tracking.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bonds-tracking")]
        [Authorize]
        public async Task<IActionResult> GetBondsTracking()
        {
            var now = DateTime.UtcNow;
            var bonds = await _dbContext.BondRecords
                .AsNoTracking()
                .Select(bond => new
                {
                    bond.IsActive,
                    bond.MaturityDate,
                    bond.FaceValue,
                    bond.Currency,
                    bond.Status
                })
                .ToListAsync();

            var active = bonds
                .Where(bond => bond.IsActive && bond.MaturityDate >= now)
                .ToList();
            var maturedCount = bonds.Count(bond =>
                bond.MaturityDate < now || string.Equals(bond.Status, "MATURED", StringComparison.OrdinalIgnoreCase));
            var activeFaceValueByCurrency = active
                .GroupBy(bond => bond.Currency, StringComparer.OrdinalIgnoreCase)
                .ToDictionary(group => group.Key, group => group.Sum(bond => bond.FaceValue), StringComparer.OrdinalIgnoreCase);

            return Ok(new
            {
                success = true,
                source = "bond_records",
                activeBonds = active.Count,
                maturedBonds = maturedCount,
                activeFaceValueByCurrency,
                couponExposureAvailable = false,
                couponExposureUnavailableReason = "Coupon schedules are not persisted in the bond record schema.",
                timestamp = now.ToString("O")
            });
        }
        /// <summary>
        /// Get NCD Tracking.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("ncd-tracking")]
        public async Task<IActionResult> GetNCDTracking()
        {
            var now = DateTime.UtcNow;
            var ncdBonds = await _dbContext.BondRecords
                .AsNoTracking()
                .Where(b => b.BondType.Contains("NCD", StringComparison.OrdinalIgnoreCase)
                    || b.BondId.Contains("NCD", StringComparison.OrdinalIgnoreCase))
                .ToListAsync();

            if (ncdBonds.Count > 0)
            {
                var active = ncdBonds.Where(b => b.IsActive && b.MaturityDate >= now).ToList();
                var matured = ncdBonds.Where(b => b.MaturityDate < now).ToList();
                return Ok(new
                {
                    success = true,
                    source = "bond_records",
                    activeNCDs = active.Count,
                    maturedNCDs = matured.Count,
                    totalFaceValue = active.Sum(b => b.FaceValue),
                    averageInterestRate = 0m,
                    timestamp = now.ToString("O")
                });
            }

            var registryPath = Environment.GetEnvironmentVariable("NCD_ISIN_REGISTRY_PATH")
                ?? Path.Combine(Directory.GetCurrentDirectory(), "registries", "isin_registry.json");
            if (!System.IO.File.Exists(registryPath))
                registryPath = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "registries", "isin_registry.json"));

            if (System.IO.File.Exists(registryPath))
            {
                await using var stream = System.IO.File.OpenRead(registryPath);
                using var doc = await JsonDocument.ParseAsync(stream);
                if (doc.RootElement.TryGetProperty("isins", out var isins))
                {
                    var activeCount = 0;
                    var maturedCount = 0;
                    decimal totalFace = 0m;
                    var rateSum = 0m;
                    var rateCount = 0;

                    foreach (var entry in isins.EnumerateObject())
                    {
                        var item = entry.Value;
                        if (!item.TryGetProperty("instrument_type", out var type) ||
                            !string.Equals(type.GetString(), "NCD", StringComparison.OrdinalIgnoreCase))
                        {
                            continue;
                        }

                        var maturity = item.TryGetProperty("maturity_date", out var matEl) &&
                                       DateTime.TryParse(matEl.GetString(), out var mat)
                            ? mat
                            : now.AddYears(5);

                        if (maturity < now)
                            maturedCount++;
                        else
                        {
                            activeCount++;
                            if (item.TryGetProperty("principal", out var principal))
                                totalFace += principal.GetDecimal();
                            if (item.TryGetProperty("additional_data", out var add) &&
                                add.TryGetProperty("interest_rate", out var rate))
                            {
                                rateSum += rate.GetDecimal();
                                rateCount++;
                            }
                        }
                    }

                    return Ok(new
                    {
                        success = true,
                        source = "isin_registry",
                        activeNCDs = activeCount,
                        maturedNCDs = maturedCount,
                        totalFaceValue = totalFace,
                        averageInterestRate = rateCount > 0 ? rateSum / rateCount : 0m,
                        timestamp = now.ToString("O")
                    });
                }
            }

            return StatusCode(503, new
            {
                success = false,
                error = "ncd_source_unavailable",
                message = "No NCD records or ISIN registry are available; NCD exposure cannot be reported.",
                timestamp = now.ToString("O")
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
        public async Task<IActionResult> LickAuthenticate([FromBody] LickAuthRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.SignerId) ||
                string.IsNullOrWhiteSpace(request.Payload) ||
                string.IsNullOrWhiteSpace(request.Signature))
            {
                return BadRequest(new
                {
                    authenticated = false,
                    error = "lick_proof_required",
                    message = "SignerId, payload, and signature are required."
                });
            }

            try
            {
                var validation = await _lickService.ValidateLickSignatureAsync(
                    request.Payload!,
                    request.Signature!,
                    request.SignerId,
                    ct);

                if (!validation.IsValid)
                {
                    return Unauthorized(new
                    {
                        authenticated = false,
                        error = "invalid_lick_signature",
                        signerId = request.SignerId,
                        service = "CoreLedger"
                    });
                }

                return Ok(new
                {
                    authenticated = true,
                    signerId = validation.SignerId,
                    validationMethod = validation.ValidationMethod,
                    complianceLevel = validation.ComplianceLevel,
                    validatedAt = validation.ValidatedAt,
                    service = "CoreLedger",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CoreLedger LICK authenticate failed");
                return StatusCode(503, new
                {
                    authenticated = false,
                    error = "lick_verifier_unavailable",
                    message = "LICK verification is temporarily unavailable."
                });
            }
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
            try
            {
                var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
                return Ok(new
                {
                    source = "visibility_dashboard",
                    modes = UniversalVisibilityService.SupportedModes.Count,
                    systemHealth = dashboard.SystemHealth.OverallHealth,
                    activeAlerts = dashboard.ActiveAlerts.Count,
                    escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                    apoStateAsserted = false,
                    apoStateUnavailableReason = "The visibility dashboard reports system health only and does not establish per-payment APO state.",
                    service = "CoreLedger",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CoreLedger UV visibility failed");
                return StatusCode(500, new { success = false, error = "uv_visibility_failed", message = ex.Message });
            }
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
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public async Task<IActionResult> Readiness(CancellationToken ct = default)
        {
            var dbReady = false;
            try
            {
                dbReady = await _dbContext.Database.CanConnectAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "CoreLedger database readiness check failed");
            }

            var report = await _healthProbe.ProbeAsync("CoreLedger", () => dbReady, ct);
            var ready = dbReady && report.Status != "unhealthy";
            var payload = new
            {
                ready,
                service = "CoreLedger",
                status = report.Status,
                databaseReady = dbReady,
                tenantConfigured = report.TenantConfigured,
                lickAvailable = report.LickAvailable,
                visibilityAvailable = report.VisibilityAvailable,
                timestamp = report.Timestamp
            };
            return ready ? Ok(payload) : StatusCode(503, payload);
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
                service = "CoreLedger",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class InstrumentRegistrationRequest
    {
        public string InstrumentType { get; set; }
        public string InstrumentId { get; set; }
        public string Issuer { get; set; }
        public string IssuerSwift { get; set; }
        public string Holder { get; set; }
        public string HolderRegistration { get; set; }
        public decimal PrincipalAmount { get; set; }
        public string Currency { get; set; }
        public int TermYears { get; set; }
        public DateTime? IssueDate { get; set; }
        public DateTime? MaturityDate { get; set; }
        public decimal InterestRate { get; set; }
        public string SourceVaultId { get; set; }
        public string CertificateNumber { get; set; }
        public string RegisteredBy { get; set; }
        public DateTime? RegisteredAt { get; set; }
    }

    public class CoreLedgerInstrument
    {
        public string InstrumentId { get; set; }
        public string InstrumentType { get; set; }
        public string Issuer { get; set; }
        public string IssuerSwift { get; set; }
        public string Holder { get; set; }
        public string HolderRegistration { get; set; }
        public decimal PrincipalAmount { get; set; }
        public string Currency { get; set; }
        public int TermYears { get; set; }
        public DateTime? IssueDate { get; set; }
        public DateTime? MaturityDate { get; set; }
        public decimal InterestRate { get; set; }
        public string SourceVaultId { get; set; }
        public string CertificateNumber { get; set; }
        public string RegisteredBy { get; set; }
        public DateTime RegisteredAt { get; set; }
        public string AnchorHash { get; set; }
        public string Status { get; set; }
    




    }
}
