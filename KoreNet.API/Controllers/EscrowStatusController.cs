using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using KoreNet.API.Data;
using KoreNet.API.Utilities;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Lightweight Escrow Status Controller - queries EscrowSettlements directly via DbContext.
    /// Avoids heavy DI chain of EscrowSettlementService.
    /// </summary>
    [ApiController]
    [Route("api/escrow-db")]
    public class EscrowStatusController : ControllerBase
    {
        private readonly ILogger<EscrowStatusController> _logger;
        private readonly KoreNetDbContext _dbContext;
        private readonly IConfiguration _configuration;

        public EscrowStatusController(
            ILogger<EscrowStatusController> logger,
            KoreNetDbContext dbContext,
            IConfiguration configuration)
        {
            _logger = logger;
            _dbContext = dbContext;
            _configuration = configuration;
        }

        /// <summary>
        /// Queue of escrow settlements awaiting dual sign-off, with the caller's
        /// roster-designated sign-off role so the UI can offer the correct leg.
        /// </summary>
        [HttpGet("settlement/signoff-queue")]
        [Authorize(Policy = KoreNet.API.Authorization.NostroAuthorization.AccessPolicy)]
        public async Task<IActionResult> GetSignOffQueue(
            [FromQuery] int limit = 500,
            CancellationToken ct = default)
        {
            try
            {
                if (limit > 1000) limit = 1000;
                if (limit < 1) limit = 500;

                var entities = await _dbContext.EscrowSettlements
                    .AsNoTracking()
                    .Where(e => e.FinalStatus == "INITIATED_AWAITING_BANK_CONFIRMATION")
                    .OrderBy(e => e.CreatedAt)
                    .Take(limit)
                    .ToListAsync(ct);

                var callerEntry = KoreNet.API.Services.EscrowSignerRoster.ResolveSigner(
                    _configuration, User, _logger);
                var callerRole = KoreNet.API.Services.EscrowSignerRoster
                    .MapRosterRoleToSignOffRole(callerEntry?.Role);

                return Ok(new
                {
                    count = entities.Count,
                    callerSignerId = callerEntry?.SignerId,
                    callerRole,
                    settlements = entities.Select(e => new
                    {
                        escrowId = e.EscrowId,
                        purpose = e.Purpose,
                        amount = e.Amount,
                        currency = e.Currency,
                        beneficiaryAccountName = e.BeneficiaryAccountName,
                        beneficiaryBankName = e.BeneficiaryBankName,
                        uetr = e.Uetr,
                        initiatedAt = e.InitiatedAt,
                        treasurySigned = !string.IsNullOrEmpty(e.TreasurySignature),
                        treasurySignerName = e.TreasurySignerName,
                        legalSigned = !string.IsNullOrEmpty(e.LegalSignature),
                        legalSignerName = e.LegalSignerName
                    })
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error querying escrow sign-off queue");
                return StatusCode(500, new { error = "An error occurred while retrieving the sign-off queue", code = "QUEUE_ERROR" });
            }
        }
        [HttpGet("settlement/status")]
        [AllowAnonymous]
        public async Task<IActionResult> GetSettlementStatus(
            [FromQuery] string escrowId,
            CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(escrowId))
                return BadRequest(new { error = "escrowId is required" });

            try
            {
                var entity = await _dbContext.EscrowSettlements
                    .AsNoTracking()
                    .FirstOrDefaultAsync(e => e.EscrowId == escrowId, ct);

                if (entity == null)
                    return NotFound(new { error = "Escrow settlement not found", escrowId });

                return Ok(new
                {
                    success = entity.FinalStatus != "FAILED" && entity.FinalStatus != "VALIDATION_FAILED",
                    escrowAddress = entity.EscrowId,
                    escrowContractHash = entity.EscrowContractHash,
                    treasuryHoldId = entity.TreasuryHoldId,
                    uetr = entity.Uetr,
                    bankInstructionReference = entity.BankInstructionReference,
                    clientPortalRef = entity.ClientPortalRef,
                    finalStatus = entity.FinalStatus,
                    errorMessage = entity.ErrorMessage,
                    initiatedAt = entity.InitiatedAt,
                    completedAt = entity.CompletedAt,
                    amount = entity.Amount,
                    currency = entity.Currency,
                    beneficiaryAccountName = entity.BeneficiaryAccountName,
                    beneficiaryBankName = entity.BeneficiaryBankName,
                    vaultDebitSucceeded = entity.VaultDebitSucceeded,
                    swiftDispatchSucceeded = entity.SwiftDispatchSucceeded,
                    bankCreditConfirmed = entity.BankCreditConfirmed,
                    treasurySignerName = entity.TreasurySignerName,
                    legalSignerName = entity.LegalSignerName,
                    comprehensivePdfPath = entity.ComprehensivePdfPath
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error querying escrow settlement status for {EscrowId}", LogSanitizer.Safe(escrowId, 100));
                return StatusCode(500, new { error = "An error occurred while retrieving settlement status", code = "STATUS_ERROR" });
            }
        }
        [HttpGet("settlement/status/all")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAllSettlementStatuses(
            [FromQuery] int page = 0,
            [FromQuery] int pageSize = 50,
            CancellationToken ct = default)
        {
            try
            {
                if (pageSize > 200) pageSize = 200;
                if (pageSize < 1) pageSize = 50;
                if (page < 0) page = 0;
                var entities = await _dbContext.EscrowSettlements
                    .AsNoTracking()
                    .OrderBy(e => e.CreatedAt)
                    .Skip(page * pageSize)
                    .Take(pageSize)
                    .ToListAsync(ct);

                return Ok(new
                {
                    count = entities.Count,
                    settlements = entities.Select(e => new
                    {
                        escrowId = e.EscrowId,
                        finalStatus = e.FinalStatus,
                        uetr = e.Uetr,
                        amount = e.Amount,
                        currency = e.Currency,
                        beneficiaryAccountName = e.BeneficiaryAccountName,
                        beneficiaryBankName = e.BeneficiaryBankName,
                        bankInstructionReference = e.BankInstructionReference,
                        vaultDebitSucceeded = e.VaultDebitSucceeded,
                        swiftDispatchSucceeded = e.SwiftDispatchSucceeded,
                        bankCreditConfirmed = e.BankCreditConfirmed,
                        initiatedAt = e.InitiatedAt,
                        completedAt = e.CompletedAt
                    })
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error querying all escrow settlement statuses");
                return StatusCode(500, new { error = "An error occurred while retrieving settlement statuses", code = "STATUS_ERROR" });
            }
        }
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(CancellationToken ct)
        {
            try
            {
                var count = await _dbContext.EscrowSettlements.CountAsync(ct);
                return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Escrow readiness check failed");
                return StatusCode(500, new
                {
                    ready = false,
                    service = "EscrowSettlement",
                    error = "Database connectivity check failed",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new
        {
            service = "EscrowSettlement",
            version = "7.7.7",
            uptime = Environment.TickCount64 / 1000,
            requests = 0,
            errors = 0,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }
}
