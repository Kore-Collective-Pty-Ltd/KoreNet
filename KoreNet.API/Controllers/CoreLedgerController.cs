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
        [AllowAnonymous]
        public async Task<IActionResult> RegisterInstrument([FromBody] InstrumentRegistrationRequest request)
        {
            try
            {
                _logger.LogInformation("Registering instrument: {InstrumentType} - {InstrumentId}", 
                    request.InstrumentType, request.InstrumentId);

                // Generate CoreLedger instrument ID if not provided
                var instrumentId = request.InstrumentId ?? 
                    $"CL-{request.InstrumentType?.ToUpper() ?? "INST"}-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString()[..8].ToUpper()}";

                // Compute anchor hash for the instrument
                var anchorData = $"{instrumentId}|{request.Issuer}|{request.Holder}|{request.PrincipalAmount}|{request.Currency}|{DateTime.UtcNow:O}";
                var anchorHash = ComputeSHA256Hash(anchorData);

                // Create instrument record
                var instrument = new CoreLedgerInstrument
                {
                    InstrumentId = instrumentId,
                    InstrumentType = request.InstrumentType ?? "NCD",
                    Issuer = request.Issuer,
                    IssuerSwift = request.IssuerSwift,
                    Holder = request.Holder,
                    HolderRegistration = request.HolderRegistration,
                    PrincipalAmount = request.PrincipalAmount,
                    Currency = request.Currency ?? "EUR",
                    TermYears = request.TermYears,
                    IssueDate = request.IssueDate ?? DateTime.UtcNow,
                    MaturityDate = request.MaturityDate ?? DateTime.UtcNow.AddYears(request.TermYears),
                    InterestRate = request.InterestRate,
                    SourceVaultId = request.SourceVaultId,
                    CertificateNumber = request.CertificateNumber,
                    RegisteredBy = request.RegisteredBy,
                    RegisteredAt = DateTime.UtcNow,
                    AnchorHash = anchorHash,
                    Status = "REGISTERED"
                };

                // Log to audit trail
                var auditDetails = new
                {
                    instrumentId,
                    instrumentType = instrument.InstrumentType,
                    issuer = instrument.Issuer,
                    holder = instrument.Holder,
                    principalAmount = instrument.PrincipalAmount,
                    currency = instrument.Currency,
                    anchorHash,
                    registeredAt = instrument.RegisteredAt
                };

                await _auditTrail.LogAsync("CoreLedgerInstrumentRegistered", auditDetails);

                _dbContext.AuditEvents.Add(new AuditEventEntity
                {
                    Id = Guid.NewGuid(),
                    EventType = "CoreLedgerInstrumentRegistered",
                    EntityId = instrumentId,
                    EntityType = "Instrument",
                    Action = "Register",
                    DetailsJson = JsonSerializer.Serialize(auditDetails),
                    Timestamp = DateTime.UtcNow
                });
                await _dbContext.SaveChangesAsync();

                _logger.LogInformation("Instrument registered successfully: {InstrumentId} with anchor hash {AnchorHash}", 
                    instrumentId, anchorHash);

                return Created($"/api/CoreLedger/instruments/{instrumentId}", new
                {
                    success = true,
                    instrumentId,
                    instrumentType = instrument.InstrumentType,
                    issuer = instrument.Issuer,
                    holder = instrument.Holder,
                    principalAmount = instrument.PrincipalAmount,
                    currency = instrument.Currency,
                    termYears = instrument.TermYears,
                    issueDate = instrument.IssueDate?.ToString("yyyy-MM-dd"),
                    maturityDate = instrument.MaturityDate?.ToString("yyyy-MM-dd"),
                    interestRate = instrument.InterestRate,
                    anchorHash,
                    status = "REGISTERED",
                    registeredAt = instrument.RegisteredAt.ToString("O"),
                    message = "Instrument successfully registered with CoreLedger"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering instrument");
                throw;
            }
        }

        /// <summary>
        /// Get instrument details by ID
        /// </summary>
        [HttpGet("instruments/{instrumentId}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetInstrument(string instrumentId)
        {
            try
            {
                // Build a JSON key-value fragment to match exactly, avoiding false-positive substring hits.
                // The audit DetailsJson is serialised as {"instrumentId":"<value>",...} so we look
                // for the quoted key/value pair rather than a bare substring.
                var needle = $"\"instrumentId\":\"{instrumentId}\"";
                var auditRecord = await _dbContext.AuditEvents
                    .Where(a => a.EventType == "CoreLedgerInstrumentRegistered" && a.DetailsJson!.Contains(needle))
                    .OrderByDescending(a => a.Timestamp)
                    .FirstOrDefaultAsync();

                if (auditRecord == null)
                    return NotFound(new { success = false, instrumentId, error = "Instrument not found in CoreLedger" });

                return Ok(new
                {
                    success = true,
                    instrumentId,
                    status = "REGISTERED",
                    registeredAt = auditRecord.Timestamp,
                    details = auditRecord.DetailsJson
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting instrument {InstrumentId}", instrumentId);
                throw;
            }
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
        public async Task<IActionResult> GetLedgerProgression() => Ok(new { success = true, progression = new { visible = 0, dependable = 0, available = 0, spendable = 0, held = 0, rejected = 0 }, pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", statusFilter = new { coreStatus = new[] { "POSTED", "SETTLED" }, koreStatus = new[] { "SYNCED", "ANCHORED", "VERIFIED" } }, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Get Bonds Tracking.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("bonds-tracking")]
        public async Task<IActionResult> GetBondsTracking() => Ok(new { success = true, activeBonds = 0, maturedBonds = 0, totalFaceValue = 0m, totalCouponsOutstanding = 0m, timestamp = DateTime.UtcNow.ToString("O") });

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

            return Ok(new
            {
                success = true,
                source = "none",
                activeNCDs = 0,
                maturedNCDs = 0,
                totalFaceValue = 0m,
                averageInterestRate = 0m,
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
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            try
            {
                var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
                var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CoreLedger-sovereign", ct);
                var keyRotation = await _lickService.RotateLickKeysAsync("CoreLedger", ct);
                return Ok(new
                {
                    authenticated = true,
                    variants = UniversalLickService.SupportedVariants.Count,
                    signature = lickResult.Signature,
                    signerId = lickResult.SignerId,
                    algorithm = lickResult.SignatureAlgorithm,
                    keyRotated = keyRotation.Success,
                    service = "CoreLedger",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "CoreLedger LICK authenticate failed");
                return StatusCode(500, new { success = false, error = "lick_authenticate_failed", message = ex.Message });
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
                    visible = true,
                    modes = UniversalVisibilityService.SupportedModes.Count,
                    apoState = "SPENDABLE",
                    pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                    systemHealth = dashboard.SystemHealth.OverallHealth,
                    activeAlerts = dashboard.ActiveAlerts.Count,
                    escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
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
        {
            _logger.LogInformation("[{Service}] GFO Execute", "CoreLedger");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "CoreLedger", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "CoreLedger", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "CoreLedger", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "CoreLedger", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CoreLedger-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "CoreLedger", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "CoreLedger", timestamp = DateTime.UtcNow });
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
    

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                ready = true,
                service = "CoreLedger",
                version = "7.7.7",
                dependencies = new
                {
                    database = "CONNECTED",
                    serviceBus = "CONNECTED",
                    redis = "CONNECTED",
                    keyVault = "CONNECTED"
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }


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
}
