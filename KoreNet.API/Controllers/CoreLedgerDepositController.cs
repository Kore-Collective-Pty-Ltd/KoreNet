using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Security;
using global::Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using System.Text.Json;
using System.Security.Cryptography;
using System.Text;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// CoreLedger Deposit Controller - Provides deposit creation and management
    /// with Universal LICK authentication for NCD-backed courtesy deposits.

    /// </summary>
    [ApiController]
    [Route("api/v1/coreledger")]
    [ApiExplorerSettings(GroupName = "coreledger")]
    [Authorize]
    public partial class CoreLedgerDepositController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<CoreLedgerDepositController> _logger;
        private readonly KoreNet.API.Services.CoreLedger.ICoreLedgerDepositService _deposits;

        public CoreLedgerDepositController(
            ILickSigner lickSigner,
            IConfiguration configuration,
            ILogger<CoreLedgerDepositController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            KoreNet.API.Services.CoreLedger.ICoreLedgerDepositService deposits)
        {
            _deposits = deposits;
            _lickService = lickService;
            _visibilityService = visibilityService;
            _lickSigner = lickSigner;
            _configuration = configuration;
            _logger = logger;
        }

        /// <summary>
        /// Validates LICK authentication headers (x-lick-sig, x-lick-ts)
        /// </summary>
        private bool ValidateLickAuth(string? body = null)
        {
            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var lickTsStr = Request.Headers["x-lick-ts"].FirstOrDefault();

            if (string.IsNullOrEmpty(lickSig) || string.IsNullOrEmpty(lickTsStr))
            {
                _logger.LogWarning("LICK authentication headers missing");
                return false;
            }

            if (!long.TryParse(lickTsStr, out var lickTs))
            {
                _logger.LogWarning("Invalid LICK timestamp format");
                return false;
            }

            var requestBody = body ?? "";
            var isValid = _lickSigner.Verify(requestBody, lickTs, lickSig);

            if (!isValid)
            {
                _logger.LogWarning("LICK signature verification failed");
            }

            return isValid;
        }
        /// <summary>
        /// Create a courtesy deposit on CoreLedger
        /// Route: POST /api/v1/coreledger/deposit
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("deposit")]
        public async Task<IActionResult> CreateDeposit(CancellationToken ct = default)
        {
            var body = await ReadBodyAsync();
            if (!ValidateLickAuth(body))
                return LickRejected();

            CreateDepositRequest? request;
            try
            {
                request = JsonSerializer.Deserialize<CreateDepositRequest>(body, JsonOptions);
            }
            catch (JsonException ex)
            {
                _logger.LogWarning("CreateDeposit: invalid JSON body: {Msg}", ex.Message);
                return BadRequest(new { error = "invalid_request_body", message = "Request body must be valid JSON." });
            }

            if (request == null)
                return BadRequest(new { error = "missing_required_fields", message = "BankId is required." });

            var result = await _deposits.CreateAsync(request, InitiatedBy(), CorrelationId(), ct);
            if (!result.Accepted)
                return BadRequest(new { error = "invalid_deposit", message = result.Error });

            var payload = ToResponse(result);
            return result.AlreadyExists ? Ok(payload) : StatusCode(StatusCodes.Status201Created, payload);
        }
        /// <summary>
        /// Get deposit by ID
        /// Route: GET /api/v1/coreledger/deposit/{depositId}
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers) over the request path and query
        /// </summary>
        [HttpGet("deposit/{depositId}")]
        public async Task<IActionResult> GetDeposit(string depositId, CancellationToken ct = default)
        {
            if (!ValidateLickAuth(PathAndQuery()))
                return LickRejected();

            var deposit = await _deposits.GetAsync(depositId, ct);
            return deposit == null
                ? NotFound(new { error = "deposit_not_found", deposit_id = depositId })
                : Ok(deposit);
        }
        /// <summary>
        /// Re-check a deposit against the adapter of the bank it is connected to
        /// Route: POST /api/v1/coreledger/deposit/{depositId}/verify
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers) over the request path and query
        /// </summary>
        [HttpPost("deposit/{depositId}/verify")]
        public async Task<IActionResult> VerifyDeposit(string depositId, CancellationToken ct = default)
        {
            if (!ValidateLickAuth(PathAndQuery()))
                return LickRejected();

            var result = await _deposits.VerifyAsync(depositId, CorrelationId(), ct);
            return result == null
                ? NotFound(new { error = "deposit_not_found", deposit_id = depositId })
                : Ok(ToResponse(result));
        }
        /// <summary>
        /// List all deposits
        /// Route: GET /api/v1/coreledger/deposits
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers) over the request path and query
        /// </summary>
        [HttpGet("deposits")]
        public async Task<IActionResult> ListDeposits(
            [FromQuery] string? bankId = null,
            [FromQuery] string? depositType = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 50,
            CancellationToken ct = default)
        {
            if (!ValidateLickAuth(PathAndQuery()))
                return LickRejected();

            var result = await _deposits.ListAsync(bankId, depositType, page, pageSize, ct);
            return Ok(new
            {
                deposits = result.Items.Select(ToListItem),
                page = result.Page,
                page_size = result.PageSize,
                total = result.Total,
                totals = result.Totals.Select(t => new { currency = t.Currency, status = t.Status, count = t.Count, amount = t.Amount }),
            });
        }
        /// <summary>
        /// Bulk create deposits
        /// Route: POST /api/v1/coreledger/deposits/bulk
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("deposits/bulk")]
        public async Task<IActionResult> CreateBulkDeposits(CancellationToken ct = default)
        {
            var body = await ReadBodyAsync();
            if (!ValidateLickAuth(body))
                return LickRejected();

            BulkDepositRequest? request;
            try
            {
                request = JsonSerializer.Deserialize<BulkDepositRequest>(body, JsonOptions);
            }
            catch (JsonException ex)
            {
                _logger.LogWarning("CreateBulkDeposits: invalid JSON body: {Msg}", ex.Message);
                return BadRequest(new { error = "invalid_request_body", message = "Request body must be valid JSON." });
            }

            var items = request?.Deposits ?? new List<CreateDepositRequest>();
            if (items.Count == 0 || items.Count > KoreNet.API.Services.CoreLedger.CoreLedgerDeposits.MaxBulk)
            {
                return BadRequest(new
                {
                    error = "invalid_bulk_size",
                    message = $"Deposits must contain 1-{KoreNet.API.Services.CoreLedger.CoreLedgerDeposits.MaxBulk} items.",
                });
            }

            var results = await _deposits.CreateBulkAsync(items, InitiatedBy(), CorrelationId(), ct);
            return StatusCode(StatusCodes.Status207MultiStatus, new
            {
                total = results.Count,
                accepted = results.Count(r => r.Accepted),
                rejected = results.Count(r => !r.Accepted),
                results = results.Select(ToResponse),
            });
        }

        private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

        private async Task<string> ReadBodyAsync()
        {
            using var reader = new System.IO.StreamReader(Request.Body, Encoding.UTF8);
            return await reader.ReadToEndAsync();
        }

        private string PathAndQuery() => $"{Request.Path}{Request.QueryString}";

        private IActionResult LickRejected() =>
            Unauthorized(new { error = "lick_auth_failed", message = "Invalid or missing LICK authentication headers." });

        private string InitiatedBy() =>
            User?.Identity?.IsAuthenticated == true && !string.IsNullOrWhiteSpace(User.Identity!.Name)
                ? User.Identity.Name!
                : "api";

        private string CorrelationId() =>
            Request.Headers["X-Correlation-ID"].FirstOrDefault()
            ?? HttpContext.TraceIdentifier
            ?? Guid.NewGuid().ToString("N");

        private static object ToListItem(KoreNet.API.Services.CoreLedger.CoreLedgerDepositView d) => new
        {
            deposit_id = d.TransferId,
            transfer_id = d.TransferId,
            bank_id = d.BankId,
            bank_name = JsonString(d.Parties, "BankName"),
            bank_swift = d.BankSwift,
            amount = d.Amount,
            currency = d.Currency,
            deposit_type = d.DepositType,
            ncd_isin = JsonString(d.Instrument, "NcdIsin"),
            status = d.Status,
            reference = d.Reference,
            uetr = d.Uetr,
            evidence_state = d.EvidenceState,
            paired_vault_id = JsonString(d.Parties, "pairedVaultId"),
            vault_link_status = JsonString(d.Parties, "vaultLinkStatus"),
            created_at = d.CreatedAt,
        };

        private static string? JsonString(JsonElement? element, string property) =>
            element is { ValueKind: JsonValueKind.Object } e
            && e.TryGetProperty(property, out var value)
            && value.ValueKind == JsonValueKind.String
                ? value.GetString()
                : null;

        private static object ToResponse(KoreNet.API.Services.CoreLedger.CoreLedgerDepositResult r) => new
        {
            deposit_id = r.TransferId,
            accepted = r.Accepted,
            already_exists = r.AlreadyExists,
            transfer_id = r.TransferId,
            status = r.Status,
            bank_id = r.BankId,
            amount = r.Amount,
            currency = r.Currency,
            reference = r.Reference,
            workflow_id = r.WorkflowId,
            evidence_state = r.EvidenceState,
            created_at = r.CreatedAt,
            error = r.Error,
        };

        /// <summary>
        /// Computes SHA256 hash of input string
        /// </summary>
        private static string ComputeSha256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower();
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
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "CoreLedgerDeposit");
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CoreLedgerDeposit-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("CoreLedgerDeposit", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "CoreLedgerDeposit",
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
                service = "CoreLedgerDeposit",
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

    }

    #region Request/Response Models

    public class CreateDepositRequest
    {
        public string BankId { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? BankLei { get; set; }
        public string? BankCountry { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? DepositType { get; set; }
        public string? InstrumentType { get; set; }
        public string? NcdIsin { get; set; }
        public decimal? NcdFaceValue { get; set; }
        public int? NcdMaturityYears { get; set; }
        public DateOnly? NcdIssueDate { get; set; }
        public DateOnly? NcdMaturityDate { get; set; }
        public decimal? NcdInterestRate { get; set; }
        public bool? ClearstreamRegistered { get; set; }
        public string? DepositorName { get; set; }
        public string? DepositorRegistration { get; set; }
        public string? DepositorLei { get; set; }
        public string? Reference { get; set; }
    }

    public class BulkDepositRequest
    {
        public List<CreateDepositRequest>? Deposits { get; set; }
    }

    public class CoreLedgerDepositRecord
    {
        public string DepositId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string DepositType { get; set; } = "COURTESY_DEPOSIT";
        public string InstrumentType { get; set; } = "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT";
        public string BankId { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? BankLei { get; set; }
        public string? BankCountry { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? NcdIsin { get; set; }
        public decimal NcdFaceValue { get; set; }
        public int NcdMaturityYears { get; set; } = 5;
        public DateOnly NcdIssueDate { get; set; }
        public DateOnly? NcdMaturityDate { get; set; }
        public decimal NcdInterestRate { get; set; } = 5.25m;
        public bool ClearstreamRegistered { get; set; }
        public string? DepositorName { get; set; }
        public string? DepositorRegistration { get; set; }
        public string? DepositorLei { get; set; }
        public string? Reference { get; set; }
        public List<LedgerEntry>? LedgerEntries { get; set; }
        public ComplianceInfo? Compliance { get; set; }
        public DepositBlockchainAnchor? BlockchainAnchor { get; set; }
        public string Status { get; set; } = "CONFIRMED";
        public DateTime CreatedAt { get; set; }
        public string? CreatedBy { get; set; }
    }

    public class LedgerEntry
    {
        public string Ledger { get; set; } = string.Empty;
        public string Account { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Description { get; set; }
    }

    public class ComplianceInfo
    {
        public bool AmlCleared { get; set; }
        public bool KycVerified { get; set; }
        public bool SanctionsScreened { get; set; }
        public string? SourceOfFunds { get; set; }
    }

    public class DepositBlockchainAnchor
    {
        public string Network { get; set; } = "korenet-mainnet-1";
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockHeight { get; set; }
        public DateTime Timestamp { get; set; }
    }
#endregion
}
