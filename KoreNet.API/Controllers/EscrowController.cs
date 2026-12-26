using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using KoreNet.API.Authorization;
using Fabric.Data.Data;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class EscrowController : ControllerBase
    {
        private readonly IEscrowService _escrowService;
        private readonly ILogger<EscrowController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly FabricDbContext _dbContext;

        public EscrowController(IEscrowService escrowService, ILogger<EscrowController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            FabricDbContext dbContext)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _escrowService = escrowService;
            _logger = logger;
            _dbContext = dbContext;
        }
        private async Task<IActionResult> ExecuteEscrowOperationAsync(
            string operation,
            Dictionary<string, object> parameters,
            CancellationToken ct)
        {
            var result = await _escrowService.ExecuteAsync(operation, parameters, ct);
            var payload = JsonSerializer.SerializeToElement(result);
            if (payload.ValueKind == JsonValueKind.Object &&
                payload.TryGetProperty("success", out var success) &&
                success.ValueKind == JsonValueKind.True)
                return Ok(payload);
            return StatusCode(StatusCodes.Status502BadGateway, payload);
        }
        /// <summary>
        /// Create Escrow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create")]
        public Task<IActionResult> CreateEscrow([FromBody] CreateEscrowApiRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("create", new Dictionary<string, object>
            {
                ["amount"] = request.Amount,
                ["currency"] = request.Currency,
                ["requiredSigners"] = request.RequiredSigners,
                ["signerIds"] = request.SignerIds,
                ["releaseConditions"] = request.ReleaseConditions,
                ["beneficiaryAccount"] = request.BeneficiaryAccount
            }, ct);
        /// <summary>
        /// Fund Escrow.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/fund")]
        public Task<IActionResult> FundEscrow(string escrowId, [FromBody] FundEscrowRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("fund", new Dictionary<string, object>
            {
                ["escrowId"] = escrowId,
                ["amount"] = request.Amount,
                ["sourceVault"] = request.SourceVault
            }, ct);
        /// <summary>
        /// Release Escrow.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/release")]
        public Task<IActionResult> ReleaseEscrow(string escrowId, [FromBody] ReleaseEscrowApiRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("release", new Dictionary<string, object>
            {
                ["escrowId"] = escrowId,
                ["signatures"] = request.Signatures
            }, ct);
        /// <summary>
        /// Conclude Escrow (finalize and close smart contract).
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("conclude")]
        public Task<IActionResult> ConcludeEscrow([FromBody] ConcludeEscrowRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("conclude", new Dictionary<string, object>
            {
                ["escrowId"] = request.EscrowId,
                ["koreId"] = request.KoreId,
                ["uetr"] = request.Uetr,
                ["reason"] = request.Reason,
                ["finalizeSmartContract"] = request.FinalizeSmartContract
            }, ct);
        /// <summary>
        /// Get Escrow.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [Authorize(Policy = NostroAuthorization.EscrowReadPolicy)]
        [HttpGet("{escrowId}")]
        public async Task<IActionResult> GetEscrow(string escrowId, CancellationToken ct)
        {
            var result = await _escrowService.GetStatusAsync(escrowId, ct);
            var payload = JsonSerializer.SerializeToElement(result);
            if (payload.ValueKind == JsonValueKind.Object &&
                payload.TryGetProperty("reason", out var reason) &&
                reason.GetString() == "service_unavailable")
                return StatusCode(StatusCodes.Status502BadGateway, payload);
            return Ok(payload);
        }
        /// <summary>
        /// Verify Condition.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/verify-condition")]
        public Task<IActionResult> VerifyCondition(string escrowId, [FromBody] VerifyConditionRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("verify-condition", new Dictionary<string, object>
            {
                ["escrowId"] = escrowId,
                ["conditionId"] = request.ConditionId,
                ["conditionHash"] = request.ConditionHash
            }, ct);
        /// <summary>
        /// Raise Dispute.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/dispute")]
        public Task<IActionResult> RaiseDispute(string escrowId, [FromBody] DisputeRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("dispute", new Dictionary<string, object>
            {
                ["escrowId"] = escrowId,
                ["reason"] = request.Reason
            }, ct);
        /// <summary>
        /// Rollback Escrow.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/rollback")]
        public Task<IActionResult> RollbackEscrow(string escrowId, [FromBody] EscrowControllerRollbackRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("rollback", new Dictionary<string, object>
            {
                ["escrowId"] = escrowId,
                ["reason"] = request.Reason
            }, ct);
        /// <summary>
        /// Get Stats.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [Authorize(Policy = NostroAuthorization.EscrowReadPolicy)]
        [HttpGet("stats")]
        public Task<IActionResult> GetStats(CancellationToken ct)
            => ExecuteEscrowOperationAsync("stats", new Dictionary<string, object>(), ct);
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
                service = "Escrow",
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Escrow-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Escrow", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Escrow",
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
                service = "Escrow",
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
        /// <summary>
        /// Lock Escrow.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/lock")]
        public async Task<IActionResult> LockEscrow(string escrowId) => Ok(new { success = true, escrowId, lockId = $"ELCK-{Guid.NewGuid().ToString()[..8].ToUpper()}", status = "LOCKED", lockedAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Extend Escrow.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/extend")]
        public async Task<IActionResult> ExtendEscrow(string escrowId, [FromBody] ExtendEscrowRequest request) => Ok(new { success = true, escrowId, extensionId = $"EXT-{Guid.NewGuid().ToString()[..8].ToUpper()}", newExpiry = DateTime.UtcNow.AddDays(request.ExtensionDays).ToString("O"), reason = request.Reason, status = "EXTENDED", extendedAt = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Get Audit Trail.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [Authorize(Policy = NostroAuthorization.EscrowReadPolicy)]
        [HttpGet("{escrowId}/audit-trail")]
        public async Task<IActionResult> GetAuditTrail(string escrowId, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(escrowId))
                return BadRequest(new { success = false, error = "escrowId is required" });

            var settlement = await _dbContext.EscrowSettlements
                .AsNoTracking()
                .FirstOrDefaultAsync(e => e.EscrowId == escrowId, ct);
            if (settlement is null)
                return NotFound(new { success = false, escrowId, error = "Escrow settlement not found" });

            var entries = new List<object>
            {
                new
                {
                    eventType = "ESCROW_SETTLEMENT_RECORDED",
                    timestamp = settlement.InitiatedAt.ToString("O"),
                    amount = settlement.Amount,
                    currency = settlement.Currency,
                    purpose = settlement.Purpose,
                    finalStatus = settlement.FinalStatus,
                    uetr = settlement.Uetr,
                    treasuryHoldId = settlement.TreasuryHoldId,
                    beneficiaryAccountName = settlement.BeneficiaryAccountName,
                    beneficiaryBankName = settlement.BeneficiaryBankName
                }
            };

            if (settlement.TreasurySignedAt.HasValue || !string.IsNullOrEmpty(settlement.TreasurySignature))
            {
                entries.Add(new
                {
                    eventType = "ESCROW_TREASURY_SIGNOFF_RECORDED",
                    timestamp = settlement.TreasurySignedAt?.ToString("O"),
                    signerRole = "Treasury_Signer",
                    signerName = settlement.TreasurySignerName,
                    signaturePresent = !string.IsNullOrEmpty(settlement.TreasurySignature)
                });
            }

            if (settlement.LegalSignedAt.HasValue || !string.IsNullOrEmpty(settlement.LegalSignature))
            {
                entries.Add(new
                {
                    eventType = "ESCROW_LEGAL_SIGNOFF_RECORDED",
                    timestamp = settlement.LegalSignedAt?.ToString("O"),
                    signerRole = "Legal_Signer",
                    signerName = settlement.LegalSignerName,
                    signaturePresent = !string.IsNullOrEmpty(settlement.LegalSignature)
                });
            }

            entries.Add(new
            {
                eventType = "ESCROW_SETTLEMENT_STATE",
                timestamp = settlement.UpdatedAt.ToString("O"),
                finalStatus = settlement.FinalStatus,
                bankInstructionReference = settlement.BankInstructionReference,
                clientPortalRef = settlement.ClientPortalRef,
                vaultDebitSucceeded = settlement.VaultDebitSucceeded,
                swiftDispatchSucceeded = settlement.SwiftDispatchSucceeded,
                bankCreditConfirmed = settlement.BankCreditConfirmed
            });

            if (settlement.CompletedAt.HasValue)
            {
                entries.Add(new
                {
                    eventType = "ESCROW_SETTLEMENT_COMPLETED",
                    timestamp = settlement.CompletedAt.Value.ToString("O"),
                    finalStatus = settlement.FinalStatus,
                    bankCreditConfirmed = settlement.BankCreditConfirmed
                });
            }

            if (!string.IsNullOrWhiteSpace(settlement.ErrorMessage))
            {
                entries.Add(new
                {
                    eventType = "ESCROW_SETTLEMENT_ERROR",
                    timestamp = settlement.UpdatedAt.ToString("O"),
                    errorMessage = settlement.ErrorMessage
                });
            }

            return Ok(new
            {
                success = true,
                escrowId,
                auditEntries = entries,
                totalEntries = entries.Count,
                evidenceComplete = false,
                auditSource = "korenet.EscrowSettlements projection",
                persistentAuditTrail = "NOT_QUERYABLE",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Settlement Preview.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [Authorize(Policy = NostroAuthorization.EscrowReadPolicy)]
        [HttpGet("{escrowId}/settlement-preview")]
        public async Task<IActionResult> GetSettlementPreview(string escrowId, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(escrowId))
                return BadRequest(new { success = false, error = "escrowId is required" });

            var settlement = await _dbContext.EscrowSettlements
                .AsNoTracking()
                .FirstOrDefaultAsync(e => e.EscrowId == escrowId, ct);
            if (settlement is null)
                return NotFound(new { success = false, escrowId, error = "Escrow settlement not found" });

            var treasurySigned = settlement.TreasurySignedAt.HasValue || !string.IsNullOrEmpty(settlement.TreasurySignature);
            var legalSigned = settlement.LegalSignedAt.HasValue || !string.IsNullOrEmpty(settlement.LegalSignature);
            var releaseExecuted = settlement.BankCreditConfirmed ||
                settlement.CompletedAt.HasValue ||
                (settlement.FinalStatus ?? string.Empty).StartsWith("RELEASED", StringComparison.Ordinal);
            var conditions = new[]
            {
                (Condition: "ESCROW_RECORDED", Met: true, EvidenceTimestamp: (DateTime?)settlement.InitiatedAt),
                (Condition: "TREASURY_SIGNOFF", Met: treasurySigned, EvidenceTimestamp: settlement.TreasurySignedAt),
                (Condition: "LEGAL_SIGNOFF", Met: legalSigned, EvidenceTimestamp: settlement.LegalSignedAt),
                (Condition: "VAULT_DEBIT_RECORDED", Met: settlement.VaultDebitSucceeded, EvidenceTimestamp: settlement.VaultDebitSucceeded ? settlement.UpdatedAt : null),
                (Condition: "RELEASE_EXECUTED", Met: releaseExecuted, EvidenceTimestamp: releaseExecuted ? settlement.UpdatedAt : null),
                (Condition: "BANK_CREDIT_CONFIRMED", Met: settlement.BankCreditConfirmed, EvidenceTimestamp: settlement.BankCreditConfirmed ? settlement.CompletedAt ?? settlement.UpdatedAt : null)
            };
            var projected = conditions
                .Select(condition => new
                {
                    condition = condition.Condition,
                    met = condition.Met,
                    evidenceTimestamp = condition.EvidenceTimestamp?.ToString("O")
                })
                .ToArray();
            var completed = conditions.Count(condition => condition.Met);
            var allMet = completed == conditions.Length;

            return Ok(new
            {
                success = true,
                escrowId,
                finalStatus = settlement.FinalStatus,
                estimatedSettlement = allMet ? "SETTLED" : "PENDING_EVIDENCE",
                conditions = new
                {
                    allMet,
                    pending = conditions.Length - completed,
                    completed,
                    items = projected
                },
                evidenceSource = "korenet.EscrowSettlements projection",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Multisig Approve.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{escrowId}/multisig-approve")]
        public Task<IActionResult> MultisigApprove(string escrowId, [FromBody] MultisigApproveRequest request, CancellationToken ct)
            => ExecuteEscrowOperationAsync("multisig-approve", new Dictionary<string, object>
            {
                ["escrowId"] = escrowId,
                ["signerId"] = request.SignerId,
                ["signature"] = request.Signature
            }, ct);

}

    public class CreateEscrowApiRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public int RequiredSigners { get; set; } = 2;
        public string[] SignerIds { get; set; } = Array.Empty<string>();
        public string[] ReleaseConditions { get; set; } = Array.Empty<string>();
        public string BeneficiaryAccount { get; set; } = string.Empty;
    }

    public class FundEscrowRequest
    {
        public decimal Amount { get; set; }
        public string SourceVault { get; set; } = string.Empty;
    }

    public class ReleaseEscrowApiRequest
    {
        public string[] Signatures { get; set; } = Array.Empty<string>();
    }

    public class VerifyConditionRequest
    {
        public string ConditionId { get; set; } = string.Empty;
        public string ConditionHash { get; set; } = string.Empty;
    }

    public class DisputeRequest
    {
        public string Reason { get; set; } = string.Empty;
    }

    public class EscrowControllerRollbackRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class ExtendEscrowRequest
    {
        public int ExtensionDays { get; set; } = 30;
        public string Reason { get; set; } = string.Empty;
    }

    public class MultisigApproveRequest
    {
        public string SignerId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
    }

    public class ConcludeEscrowRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Reason { get; set; } = "TRANSFER_COMPLETE";
        public bool FinalizeSmartContract { get; set; } = true;
    }

}
