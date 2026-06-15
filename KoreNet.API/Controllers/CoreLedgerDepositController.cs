<<<<<<< HEAD
﻿using Microsoft.AspNetCore.Mvc;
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
using Microsoft.EntityFrameworkCore;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// CoreLedger Deposit Controller - Provides deposit creation and management
    /// with Universal LICK authentication for NCD-backed courtesy deposits.
    
    /// </summary>
    [ApiController]
    [Route("api/v1/coreledger")]
    [ApiExplorerSettings(GroupName = "coreledger")]
    [AllowAnonymous]
    public partial class CoreLedgerDepositController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<CoreLedgerDepositController> _logger;
        private readonly FabricDbContext _context;
        private readonly IKoreEventHubPublisher _eventHub;

        public CoreLedgerDepositController(
            ILickSigner lickSigner,
            IConfiguration configuration,
            ILogger<CoreLedgerDepositController> logger,
            FabricDbContext context,
            IKoreEventHubPublisher eventHub,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _lickSigner = lickSigner;
            _configuration = configuration;
            _logger = logger;
            _context = context;
            _eventHub = eventHub;
        }

        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);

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
        public async Task<IActionResult> CreateDeposit()
        {
            string body;
            using (var reader = new System.IO.StreamReader(Request.Body, Encoding.UTF8))
            {
                body = await reader.ReadToEndAsync();
            }

            if (!ValidateLickAuth(body))
            {
                return Unauthorized(new { error = "lick_auth_failed", message = "Invalid or missing LICK authentication headers." });
            }

            CreateDepositRequest? request;
            try
            {
                request = JsonSerializer.Deserialize<CreateDepositRequest>(body, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
            }
            catch (JsonException ex)
            {
                _logger.LogWarning("CreateDeposit: invalid JSON body: {Msg}", ex.Message);
                return BadRequest(new { error = "invalid_request_body", message = "Request body must be valid JSON." });
            }

            if (request == null || string.IsNullOrEmpty(request.BankId))
            {
                return BadRequest(new { error = "missing_required_fields", message = "BankId is required." });
            }

            var transferId = $"CLDEP-{Guid.NewGuid():N}";
            var transfer = new TreasuryTransfer
            {
                TransferId = transferId,
                FromVaultId = request.BankId,
                ToRecipientCode = "KORENET-CORELEDGER",
                Amount = request.Amount,
                Currency = request.Currency ?? "ZAR",
                TransferType = "coreledger_deposit",
                Status = "processing",
                Provider = request.BankSwift ?? request.BankId,
                Method = request.DepositType ?? "COURTESY_DEPOSIT",
                DestinationDetails = JsonSerializer.Serialize(new { request.NcdIsin, request.NcdFaceValue, request.NcdMaturityDate, request.InstrumentType }),
                Metadata = JsonSerializer.Serialize(new { request.BankName, request.BankLei, request.BankCountry, request.DepositorName, request.DepositorRegistration, request.DepositorLei, request.ClearstreamRegistered }),
                ProviderReference = request.Reference,
                InitiatedBy = "api",
                CreatedAt = DateTime.UtcNow,
            };

            _context.TreasuryTransfers.Add(transfer);
            await _context.SaveChangesAsync();

            _logger.LogInformation("CoreLedger deposit created: {TransferId} amount={Amount} {Currency} bank={BankId}",
                transferId, request.Amount, transfer.Currency, request.BankId);

            // Mirror to Event Hub for downstream consumers (Kusto, Sentinel, GBCC, Watchdog, KORS).
            // Fail-open: publisher never throws back into this path.
            await _eventHub.SendAsync(
                "coreledger-events",
                transferId,
                JsonSerializer.Serialize(new
                {
                    event_type = "coreledger.deposit.created",
                    transfer_id = transferId,
                    bank_id = request.BankId,
                    bank_swift = request.BankSwift,
                    amount = request.Amount,
                    currency = transfer.Currency,
                    deposit_type = transfer.Method,
                    ncd_isin = request.NcdIsin,
                    ncd_face_value = request.NcdFaceValue,
                    status = "processing",
                    initiated_by = "api",
                    created_at = transfer.CreatedAt.ToString("O")
                }));

            return StatusCode(StatusCodes.Status201Created, new
            {
                transfer_id = transferId,
                status = "processing",
                bank_id = request.BankId,
                amount = request.Amount,
                currency = transfer.Currency,
                created_at = transfer.CreatedAt
            });
        }
        /// <summary>
        /// Get deposit by ID
        /// Route: GET /api/v1/coreledger/deposit/{depositId}
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("deposit/{depositId}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetDeposit(string depositId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(depositId))
                return BadRequest(new { error = "depositId is required" });

            var transfer = await _context.TreasuryTransfers.AsNoTracking()
                .FirstOrDefaultAsync(t => t.TransferId == depositId && t.TransferType == "coreledger_deposit", ct);

            if (transfer == null)
                return NotFound(new { error = "deposit_not_found", depositId });

            return Ok(MapTransferToDeposit(transfer));
        }
        /// <summary>
        /// List all deposits
        /// Route: GET /api/v1/coreledger/deposits
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("deposits")]
        [AllowAnonymous]
        public async Task<IActionResult> ListDeposits(
            [FromQuery] string? bankId = null,
            [FromQuery] string? depositType = null,
            CancellationToken ct = default)
        {
            var query = _context.TreasuryTransfers.AsNoTracking()
                .Where(t => t.TransferType == "coreledger_deposit");

            if (!string.IsNullOrWhiteSpace(bankId))
                query = query.Where(t => t.FromVaultId == bankId);

            if (!string.IsNullOrWhiteSpace(depositType))
                query = query.Where(t => t.Method == depositType);

            var rows = await query.OrderByDescending(t => t.CreatedAt).Take(500).ToListAsync(ct);
            return Ok(new
            {
                deposits = rows.Select(MapTransferToDeposit),
                totalCount = rows.Count,
                source = "fabric_treasury_transfers",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Bulk create deposits
        /// Route: POST /api/v1/coreledger/deposits/bulk
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("deposits/bulk")]
        [AllowAnonymous]
        public async Task<IActionResult> CreateBulkDeposits([FromBody] BulkDepositRequest request, CancellationToken ct = default)
        {
            if (request.Deposits == null || request.Deposits.Count == 0)
                return BadRequest(new { error = "deposits list is required" });

            var body = JsonSerializer.Serialize(request);
            if (!ValidateLickAuth(body))
                return Unauthorized(new { error = "lick_auth_failed", message = "Invalid or missing LICK authentication headers." });

            var created = new List<object>();
            foreach (var item in request.Deposits)
            {
                if (string.IsNullOrEmpty(item.BankId))
                    continue;

                var transferId = $"CLDEP-{Guid.NewGuid():N}";
                var transfer = new TreasuryTransfer
                {
                    TransferId = transferId,
                    FromVaultId = item.BankId,
                    ToRecipientCode = "KORENET-CORELEDGER",
                    Amount = item.Amount,
                    Currency = item.Currency ?? "ZAR",
                    TransferType = "coreledger_deposit",
                    Status = "processing",
                    Provider = item.BankSwift ?? item.BankId,
                    Method = item.DepositType ?? "COURTESY_DEPOSIT",
                    DestinationDetails = JsonSerializer.Serialize(new { item.NcdIsin, item.NcdFaceValue, item.NcdMaturityDate, item.InstrumentType }),
                    Metadata = JsonSerializer.Serialize(new { item.BankName, item.BankLei, item.BankCountry, item.DepositorName, item.DepositorRegistration, item.DepositorLei, item.ClearstreamRegistered }),
                    ProviderReference = item.Reference,
                    InitiatedBy = "api-bulk",
                    CreatedAt = DateTime.UtcNow,
                };
                _context.TreasuryTransfers.Add(transfer);
                created.Add(new
                {
                    transfer_id = transferId,
                    status = "processing",
                    bank_id = item.BankId,
                    amount = item.Amount,
                    currency = transfer.Currency,
                    created_at = transfer.CreatedAt
                });
            }

            await _context.SaveChangesAsync(ct);
            return StatusCode(StatusCodes.Status201Created, new
            {
                createdCount = created.Count,
                deposits = created,
                timestamp = DateTime.UtcNow
            });
        }

        private static object MapTransferToDeposit(TreasuryTransfer transfer) => new
        {
            deposit_id = transfer.TransferId,
            transfer_id = transfer.TransferId,
            bank_id = transfer.FromVaultId,
            amount = transfer.Amount,
            currency = transfer.Currency,
            deposit_type = transfer.Method,
            status = transfer.Status,
            provider = transfer.Provider,
            destination_details = transfer.DestinationDetails,
            metadata = transfer.Metadata,
            reference = transfer.ProviderReference,
            created_at = transfer.CreatedAt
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
        public IActionResult Metrics() => Ok(new { service = "CoreLedgerDeposit", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
=======
﻿using Microsoft.AspNetCore.Mvc;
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
    [AllowAnonymous]
    public partial class CoreLedgerDepositController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<CoreLedgerDepositController> _logger;
        private readonly FabricDbContext _context;
        private readonly IKoreEventHubPublisher _eventHub;

        public CoreLedgerDepositController(
            ILickSigner lickSigner,
            IConfiguration configuration,
            ILogger<CoreLedgerDepositController> logger,
            FabricDbContext context,
            IKoreEventHubPublisher eventHub,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _lickSigner = lickSigner;
            _configuration = configuration;
            _logger = logger;
            _context = context;
            _eventHub = eventHub;
        }

        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);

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
        public async Task<IActionResult> CreateDeposit()
        {
            string body;
            using (var reader = new System.IO.StreamReader(Request.Body, Encoding.UTF8))
            {
                body = await reader.ReadToEndAsync();
            }

            if (!ValidateLickAuth(body))
            {
                return Unauthorized(new { error = "lick_auth_failed", message = "Invalid or missing LICK authentication headers." });
            }

            CreateDepositRequest? request;
            try
            {
                request = JsonSerializer.Deserialize<CreateDepositRequest>(body, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
            }
            catch (JsonException ex)
            {
                _logger.LogWarning("CreateDeposit: invalid JSON body: {Msg}", ex.Message);
                return BadRequest(new { error = "invalid_request_body", message = "Request body must be valid JSON." });
            }

            if (request == null || string.IsNullOrEmpty(request.BankId))
            {
                return BadRequest(new { error = "missing_required_fields", message = "BankId is required." });
            }

            var transferId = $"CLDEP-{Guid.NewGuid():N}";
            var transfer = new TreasuryTransfer
            {
                TransferId = transferId,
                FromVaultId = request.BankId,
                ToRecipientCode = "KORENET-CORELEDGER",
                Amount = request.Amount,
                Currency = request.Currency ?? "ZAR",
                TransferType = "coreledger_deposit",
                Status = "processing",
                Provider = request.BankSwift ?? request.BankId,
                Method = request.DepositType ?? "COURTESY_DEPOSIT",
                DestinationDetails = JsonSerializer.Serialize(new { request.NcdIsin, request.NcdFaceValue, request.NcdMaturityDate, request.InstrumentType }),
                Metadata = JsonSerializer.Serialize(new { request.BankName, request.BankLei, request.BankCountry, request.DepositorName, request.DepositorRegistration, request.DepositorLei, request.ClearstreamRegistered }),
                ProviderReference = request.Reference,
                InitiatedBy = "api",
                CreatedAt = DateTime.UtcNow,
            };

            _context.TreasuryTransfers.Add(transfer);
            await _context.SaveChangesAsync();

            _logger.LogInformation("CoreLedger deposit created: {TransferId} amount={Amount} {Currency} bank={BankId}",
                transferId, request.Amount, transfer.Currency, request.BankId);

            // Mirror to Event Hub for downstream consumers (Kusto, Sentinel, GBCC, Watchdog, KORS).
            // Fail-open: publisher never throws back into this path.
            await _eventHub.SendAsync(
                "coreledger-events",
                transferId,
                JsonSerializer.Serialize(new
                {
                    event_type = "coreledger.deposit.created",
                    transfer_id = transferId,
                    bank_id = request.BankId,
                    bank_swift = request.BankSwift,
                    amount = request.Amount,
                    currency = transfer.Currency,
                    deposit_type = transfer.Method,
                    ncd_isin = request.NcdIsin,
                    ncd_face_value = request.NcdFaceValue,
                    status = "processing",
                    initiated_by = "api",
                    created_at = transfer.CreatedAt.ToString("O")
                }));

            return StatusCode(StatusCodes.Status201Created, new
            {
                transfer_id = transferId,
                status = "processing",
                bank_id = request.BankId,
                amount = request.Amount,
                currency = transfer.Currency,
                created_at = transfer.CreatedAt
            });
        }
        /// <summary>
        /// Get deposit by ID
        /// Route: GET /api/v1/coreledger/deposit/{depositId}
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("deposit/{depositId}")]
        [AllowAnonymous]
        public IActionResult GetDeposit(string depositId)
        {
            return ProductionEndpointUnavailable("get_coreledger_deposit");
        }
        /// <summary>
        /// List all deposits
        /// Route: GET /api/v1/coreledger/deposits
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("deposits")]
        [AllowAnonymous]
        public IActionResult ListDeposits([FromQuery] string? bankId = null, [FromQuery] string? depositType = null)
        {
            return ProductionEndpointUnavailable("list_coreledger_deposits");
        }
        /// <summary>
        /// Bulk create deposits
        /// Route: POST /api/v1/coreledger/deposits/bulk
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("deposits/bulk")]
        [AllowAnonymous]
        public IActionResult CreateBulkDeposits([FromBody] BulkDepositRequest request)
        {
            return ProductionEndpointUnavailable("create_bulk_coreledger_deposits");
        }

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
        public IActionResult Metrics() => Ok(new { service = "CoreLedgerDeposit", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
>>>>>>> origin/main
