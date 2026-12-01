using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/bonds")]
    [Authorize]
    public partial class BondsExtendedController : ControllerBase
    {
        private readonly IBondsExtendedService _bondsExtendedService;
        private readonly ILogger<BondsExtendedController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly FabricDbContext _dbContext;

        public BondsExtendedController(IBondsExtendedService bondsExtendedService, ILogger<BondsExtendedController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            FabricDbContext dbContext)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;
        _dbContext = dbContext;

            _bondsExtendedService = bondsExtendedService;
            _logger = logger;
        }
        /// <summary>
        /// Issue Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("issue")]
        public async Task<IActionResult> IssueBond([FromBody] BondIssueRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.Issuer))
            {
                return BadRequest(new { error = "Issuer is required" });
            }

            if (request.FaceValue <= 0)
            {
                return BadRequest(new { error = "Face value must be greater than zero" });
            }

            if (!DateTime.TryParse(request.MaturityDate, out var maturityDate))
            {
                return BadRequest(new { error = "Maturity date is invalid" });
            }

            var issuedAt = DateTime.UtcNow;
            var bondId = $"BND-{issuedAt:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var metadata = SerializeBondMetadata(request);

            var record = new BondRecord
            {
                BondId = bondId,
                BondType = request.BondType ?? "corporate",
                FaceValue = request.FaceValue,
                Currency = request.Currency,
                Beneficiary = request.Issuer,
                Counterparty = request.SourceBank,
                Guarantor = request.DepositoryBank,
                VaultId = string.IsNullOrWhiteSpace(request.VaultId) ? null : request.VaultId,
                Status = "ACTIVE",
                MaturityDate = maturityDate,
                Metadata = metadata,
                CreatedAt = issuedAt,
                UpdatedAt = issuedAt
            };

            _dbContext.BondRecords.Add(record);
            await _dbContext.SaveChangesAsync();

            return Ok(new
            {
                success = true,
                bondId = record.BondId,
                bondNumber = record.BondId,
                bondType = record.BondType,
                faceValue = request.FaceValue,
                currency = request.Currency,
                issuer = request.Issuer,
                maturityDate = request.MaturityDate,
                couponRate = request.CouponRate,
                sourceBank = request.SourceBank,
                custodialBank = request.CustodialBank,
                depositoryBank = request.DepositoryBank,
                registrationVenue = request.RegistrationVenue,
                status = "ACTIVE",
                issuedAt = issuedAt.ToString("O")
            });
        }
        /// <summary>
        /// Call Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/call")]
        public async Task<IActionResult> CallBond(string bondId)
        {
            var bond = await _dbContext.BondRecords.FirstOrDefaultAsync(b => b.BondId == bondId);
            if (bond == null)
            {
                return NotFound(new { error = "Bond not found" });
            }

            bond.Status = "CALLED";
            bond.UpdatedAt = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync();

            return Ok(new
            {
                success = true,
                bondId,
                callId = $"BCALL-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                status = "CALLED",
                settlementDate = DateTime.UtcNow.AddDays(2).ToString("yyyy-MM-dd"),
                calledAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Redeem Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/redeem")]
        public async Task<IActionResult> RedeemBond(string bondId)
        {
            var bond = await _dbContext.BondRecords.FirstOrDefaultAsync(b => b.BondId == bondId);
            if (bond == null)
            {
                return NotFound(new { error = "Bond not found" });
            }

            bond.Status = "CLAIMED";
            bond.UpdatedAt = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync();

            return Ok(new
            {
                success = true,
                bondId,
                redemptionId = $"BRDM-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                status = "CLAIMED",
                redeemedAt = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpPost("{bondId}/claim")]
        public Task<IActionResult> ClaimBond(string bondId)
        {
            return RedeemBond(bondId);
        }
        /// <summary>
        /// Get Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}")]
        public async Task<IActionResult> GetBond(string bondId)
        {
            var record = await _dbContext.BondRecords.AsNoTracking().FirstOrDefaultAsync(b => b.BondId == bondId);
            if (record == null)
            {
                return NotFound(new { error = "Bond not found" });
            }

            var metadata = ParseBondMetadata(record.Metadata);
            var bond = MapBond(record, metadata);

            return Ok(new
            {
                success = true,
                bond,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Portfolio.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("portfolio")]
        public async Task<IActionResult> GetPortfolio()
        {
            var records = await _dbContext.BondRecords
                .AsNoTracking()
                .OrderByDescending(b => b.CreatedAt)
                .ToListAsync();

            var bonds = records
                .Select(record => MapBond(record, ParseBondMetadata(record.Metadata)))
                .ToArray();

            return Ok(new
            {
                success = true,
                bonds,
                totalValue = bonds.Sum(bond => bond.CurrentValue),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Coupon Payment.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/coupon-payment")]
        public async Task<IActionResult> CouponPayment(string bondId)
        {
            // W25: real dispatch to the korenet-bonds cluster service via the
            // registered IBondsExtendedService proxy; honest failure when the
            // service is unreachable — never a fabricated PAID status.
            var bond = await _dbContext.BondRecords.FirstOrDefaultAsync(b => b.BondId == bondId);
            if (bond == null)
            {
                return NotFound(new { error = "Bond not found" });
            }
            var metadata = ParseBondMetadata(bond.Metadata);
            var parameters = new Dictionary<string, object>
            {
                ["bondId"] = bond.BondId,
                ["faceValue"] = bond.FaceValue,
                ["currency"] = bond.Currency,
                ["couponRate"] = metadata.CouponRate,
                ["beneficiary"] = bond.Beneficiary,
                ["counterparty"] = bond.Counterparty,
                ["maturityDate"] = bond.MaturityDate.ToString("O"),
                ["requestedAt"] = DateTime.UtcNow.ToString("O")
            };
            var result = await _bondsExtendedService.ExecuteAsync("coupon-payment", parameters);
            var json = JsonSerializer.Serialize(result);
            using var doc = JsonDocument.Parse(json);
            var root = doc.RootElement;
            var success = root.TryGetProperty("success", out var s) && s.ValueKind == JsonValueKind.True;
            var status = root.TryGetProperty("status", out var st) ? st.GetString() : null;
            if (status == "UNKNOWN" || (!success && status == null))
            {
                return StatusCode(503, new
                {
                    success = false,
                    status = "UNAVAILABLE",
                    error = "Bond coupon payment service unreachable",
                    bondId,
                    processor = "korenet-bonds",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            if (!success)
            {
                return StatusCode(502, new
                {
                    success = false,
                    status = "REJECTED",
                    error = root.TryGetProperty("error", out var e) ? e.GetString() : "Coupon payment rejected by bonds service",
                    bondId,
                    processor = "korenet-bonds",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            return Ok(new
            {
                success = true,
                status = status ?? "DISPATCHED",
                bondId,
                payment = root,
                processor = "korenet-bonds",
                fundsMovement = "NOT_EVIDENCED — external bond paying agent rail",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        private static BondMetadata ParseBondMetadata(string? metadata)
        {
            if (string.IsNullOrWhiteSpace(metadata))
            {
                return new BondMetadata();
            }

            try
            {
                return JsonSerializer.Deserialize<BondMetadata>(metadata) ?? new BondMetadata();
            }
            catch
            {
                return new BondMetadata();
            }
        }

        private static string SerializeBondMetadata(BondIssueRequest request)
        {
            return JsonSerializer.Serialize(new BondMetadata
            {
                Issuer = request.Issuer,
                CouponRate = request.CouponRate,
                CallableDate = request.CallableDate,
                Collateral = request.Collateral,
                SourceBank = request.SourceBank,
                CustodialBank = request.CustodialBank,
                DepositoryBank = request.DepositoryBank,
                RegistrationVenue = request.RegistrationVenue
            });
        }

        private static BondDto MapBond(BondRecord record, BondMetadata metadata)
        {
            var normalizedStatus = (record.Status ?? "ACTIVE").ToLowerInvariant() switch
            {
                "redeemed" => "claimed",
                _ => (record.Status ?? "active").ToLowerInvariant()
            };

            return new BondDto
            {
                Id = record.BondId,
                BondNumber = record.BondId,
                Issuer = metadata.Issuer ?? record.Beneficiary ?? record.Counterparty ?? string.Empty,
                FaceValue = record.FaceValue,
                Currency = record.Currency,
                IssueDate = record.CreatedAt.ToString("O"),
                MaturityDate = record.MaturityDate.ToString("O"),
                CouponRate = metadata.CouponRate,
                Status = normalizedStatus,
                CallableDate = metadata.CallableDate,
                CurrentValue = record.FaceValue,
                YieldToMaturity = metadata.CouponRate,
                BondType = NormalizeBondType(record.BondType),
                Collateral = metadata.Collateral,
                VaultId = record.VaultId,
                SourceBank = metadata.SourceBank,
                CustodialBank = metadata.CustodialBank,
                DepositoryBank = metadata.DepositoryBank,
                RegistrationVenue = metadata.RegistrationVenue
            };
        }

        private static string NormalizeBondType(string? bondType)
        {
            return (bondType ?? string.Empty).ToLowerInvariant() switch
            {
                "sovereign" => "sovereign",
                "municipal" => "municipal",
                "surety" => "surety",
                _ => "corporate"
            };
        }

        private sealed class BondMetadata
        {
            public string? Issuer { get; set; }
            public decimal CouponRate { get; set; }
            public string? CallableDate { get; set; }
            public string? Collateral { get; set; }
            public string? SourceBank { get; set; }
            public string? CustodialBank { get; set; }
            public string? DepositoryBank { get; set; }
            public string? RegistrationVenue { get; set; }
        }

        private sealed class BondDto
        {
            public string Id { get; set; } = string.Empty;
            public string BondNumber { get; set; } = string.Empty;
            public string Issuer { get; set; } = string.Empty;
            public decimal FaceValue { get; set; }
            public string Currency { get; set; } = string.Empty;
            public string IssueDate { get; set; } = string.Empty;
            public string MaturityDate { get; set; } = string.Empty;
            public decimal CouponRate { get; set; }
            public string Status { get; set; } = string.Empty;
            public string? CallableDate { get; set; }
            public decimal CurrentValue { get; set; }
            public decimal YieldToMaturity { get; set; }
            public string BondType { get; set; } = string.Empty;
            public string? Collateral { get; set; }
            public string? VaultId { get; set; }
            public string? SourceBank { get; set; }
            public string? CustodialBank { get; set; }
            public string? DepositoryBank { get; set; }
            public string? RegistrationVenue { get; set; }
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
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness()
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
            return Ok(new
            {
                service = "Bonds Extended",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BondsExtended-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BondsExtended", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BondsExtended",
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
                service = "BondsExtended",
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

    public class BondIssueRequest
    {
        public string? BondType { get; set; }
        public decimal FaceValue { get; set; }
        public string Currency { get; set; } = "USD";
        public string Issuer { get; set; } = string.Empty;
        public string MaturityDate { get; set; } = string.Empty;
        public decimal CouponRate { get; set; }
        public string? CallableDate { get; set; }
        public string? Collateral { get; set; }
        public string? VaultId { get; set; }
        public string? SourceBank { get; set; }
        public string? CustodialBank { get; set; }
        public string? DepositoryBank { get; set; }
        public string? RegistrationVenue { get; set; }
    }
}
