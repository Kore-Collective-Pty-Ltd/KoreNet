using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using KoreNet.API.Utilities;
using KoreNet.API.Services;
using KoreNet.API.Authorization;
using Microsoft.AspNetCore.Http;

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
        private readonly FabricDbContext _dbContext;
        private readonly IConfiguration _configuration;
        private readonly IHttpContextAccessor _httpContextAccessor;

        public EscrowStatusController(
            ILogger<EscrowStatusController> logger,
            FabricDbContext dbContext,
            IConfiguration configuration,
            IHttpContextAccessor httpContextAccessor)
        {
            _logger = logger;
            _dbContext = dbContext;
            _configuration = configuration;
            _httpContextAccessor = httpContextAccessor;
        }
        // Legacy rows inferred debit success from the absence of a failure status.
        // A hold is a reservation. It is not an independently evidenced debit.
        [NonAction]
        public static bool? DebitEvidence(string? status) =>
            status == "VAULT_DEBIT_FAILED" ? false : null;

        [HttpGet("settlement/status")]
        [Authorize(Policy = NostroAuthorization.EscrowReadPolicy)]
        public async Task<IActionResult> GetSettlementStatus(
            [FromQuery] string escrowId,
            CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(escrowId))
                return BadRequest(new { error = "escrowId is required" });

            try
            {
                var evidence = await EscrowSettlementEvidenceReadStore.FindByEscrowIdAsync(_dbContext, escrowId, ct);

                if (evidence == null)
                    return NotFound(new { error = "Escrow settlement not found", escrowId });
                var entity = evidence.Settlement;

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
                    treasuryHoldRecorded = !string.IsNullOrWhiteSpace(entity.TreasuryHoldId),
                    vaultDebitSucceeded = DebitEvidence(entity.FinalStatus),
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
        [Authorize(Policy = NostroAuthorization.EscrowReadPolicy)]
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
                        treasuryHoldRecorded = !string.IsNullOrWhiteSpace(e.TreasuryHoldId),
                        vaultDebitSucceeded = DebitEvidence(e.FinalStatus),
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
        /// <summary>
        /// Sign-off queue for the escrow dual sign-off console: every escrow still
        /// awaiting Treasury/Legal signatures, plus the caller's roster designation.
        /// Read-only; authorization for signing itself stays in EscrowSettlementService.
        /// </summary>
        [HttpGet("settlement/signoff-queue")]
        [Authorize(Policy = NostroAuthorization.EscrowReadPolicy)]
        public async Task<IActionResult> GetSignOffQueue(CancellationToken ct = default)
        {
            try
            {
                // Universal capture (owner instruction 2026-12-25): nothing pending
                // disappears into limbo. The queue is every non-terminal settlement —
                // unsigned, half-signed, fully-signed-but-undispatched, internal-only —
                // each with honest status detail so the signing surface can render what
                // it is, what it is for, and what it is waiting on. Terminal items the
                // caller signed are returned in outbox so their own signed work is visible.
                var terminal = new[] { "SETTLED", "ROLLED_BACK", "ROLLBACK_COMPLETE", "FAILED_ROLLED_BACK" };
                var all = await _dbContext.EscrowSettlements
                    .AsNoTracking()
                    .OrderBy(e => e.InitiatedAt)
                    .ToListAsync(ct);

                var caller = EscrowSignerRoster.ResolveSigner(
                    _configuration, _httpContextAccessor.HttpContext?.User, _logger);
                var mappedRole = caller is null
                    ? null
                    : EscrowSignerRoster.MapRosterRoleToSignOffRole(caller.Role);

                bool SignedByCaller(string? recordedName) =>
                    caller is not null && !string.IsNullOrWhiteSpace(recordedName)
                    && recordedName.Contains("<" + caller.SignerId + ">", StringComparison.OrdinalIgnoreCase);

                var active = all.Where(e => !terminal.Contains(e.FinalStatus ?? string.Empty)).ToList();
                var duplicateCandidates = EscrowDuplicateReview.FindCandidates(all);

                object Shape( global::Fabric.Data.Data.Models.EscrowSettlementEntity e ) => new
                {
                    escrowId = e.EscrowId,
                    possibleDuplicate = !terminal.Contains(e.FinalStatus ?? string.Empty)
                        && duplicateCandidates.Contains(e.EscrowId),
                    revision = SigningApprovalPolicy.EscrowRevision(e),
                    canOverride = SigningApprovalPolicy.Open(e) &&
                        (string.IsNullOrEmpty(e.TreasurySignature) || string.IsNullOrEmpty(e.LegalSignature)),
                    signoffPolicy = SigningApprovalPolicy.Authority(e) ??
                        (SigningApprovalPolicy.Open(e) && SigningApprovalPolicy.InBand(e.Amount, e.Currency)
                            ? "Awaiting verified posting evidence or approval" : null),
                    purpose = e.Purpose,
                    amount = e.Amount,
                    currency = e.Currency,
                    beneficiaryAccountName = e.BeneficiaryAccountName,
                    beneficiaryBankName = e.BeneficiaryBankName,
                    uetr = e.Uetr,
                    finalStatus = e.FinalStatus,
                    initiatedAt = e.InitiatedAt,
                    treasurySigned = !string.IsNullOrEmpty(e.TreasurySignature),
                    treasurySignerName = e.TreasurySignerName,
                    legalSigned = !string.IsNullOrEmpty(e.LegalSignature),
                    legalSignerName = e.LegalSignerName,
                    fullySigned = !string.IsNullOrEmpty(e.TreasurySignature) && !string.IsNullOrEmpty(e.LegalSignature),
                    signedByCaller = SignedByCaller(e.TreasurySignerName) || SignedByCaller(e.LegalSignerName),
                };

                var pending = active
                    .Select(e => Shape(e))
                    .ToList();
                var outbox = all
                    .Where(e => terminal.Contains(e.FinalStatus ?? string.Empty)
                        || !string.IsNullOrEmpty(e.TreasurySignature) || !string.IsNullOrEmpty(e.LegalSignature))
                    .Where(e => SignedByCaller(e.TreasurySignerName) || SignedByCaller(e.LegalSignerName))
                    .Select(e => Shape(e))
                    .ToList();

                return Ok(new
                {
                    count = pending.Count,
                    callerSignerId = caller?.SignerId,
                    callerRole = mappedRole,
                    callerIsOwner = caller is not null && EscrowSignerRoster.IsOwnerRole(caller.Role),
                    settlements = pending,
                    pending,
                    outbox,
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error querying escrow sign-off queue");
                return StatusCode(500, new { error = "An error occurred while retrieving the sign-off queue", code = "QUEUE_ERROR" });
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
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "EscrowSettlement");
    }
}
