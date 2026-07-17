using Fabric.Data.Data;
using Common.Fabric.Security;
using KoreNet.API.Handlers;
using KoreNet.API.Messaging;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using System.Text;

namespace KoreNet.API.Controllers;

[ApiController]
[AllowAnonymous]
public sealed class VectorZuluFlowCompatibilityController : ControllerBase
{
    private readonly FabricDbContext _db;
    private readonly IVaultHandler _vaultHandler;
    private readonly ILickKeyService _lickKeys;
    private readonly IEventPublisher _eventPublisher;

    public VectorZuluFlowCompatibilityController(
        FabricDbContext db,
        IVaultHandler vaultHandler,
        ILickKeyService lickKeys,
        IEventPublisher eventPublisher)
    {
        _db = db;
        _vaultHandler = vaultHandler;
        _lickKeys = lickKeys;
        _eventPublisher = eventPublisher;
    }

    [HttpGet("/api/v1/vaults/{vaultId}/balance")]
    [HttpGet("/api/v1/vault/{vaultId}/balance")]
    [HttpGet("/v1/vaults/{vaultId}/balance")]
    public async Task<IActionResult> GetVaultBalance(string vaultId)
    {
        try
        {
            var balance = await _vaultHandler.GetBalanceAsync(vaultId);
            return Ok(new
            {
                success = true,
                vaultId,
                balance,
                source = "fabric-vault",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }
        catch (KeyNotFoundException)
        {
            return NotFound(new
            {
                success = false,
                vaultId,
                status = "NOT_FOUND",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }
    }

    [HttpGet("/api/ull/status/{uetr}")]
    [HttpGet("/api/v1/ull/status/{uetr}")]
    [HttpGet("/api/ull/transaction/{uetr}")]
    public Task<IActionResult> GetUllStatus(string uetr, CancellationToken cancellationToken) =>
        GetProposalStatus(uetr, "ULL", cancellationToken);

    [HttpGet("/api/swift/pacs002/status/{uetr}")]
    [HttpGet("/api/v1/swift/pacs002/status/{uetr}")]
    public Task<IActionResult> GetPacs002Status(string uetr, CancellationToken cancellationToken) =>
        GetProposalStatus(uetr, "PACS002", cancellationToken);

    [HttpGet("/api/v1/payment-mirror/{uetr}")]
    public Task<IActionResult> GetPaymentMirrorStatus(string uetr, CancellationToken cancellationToken) =>
        GetProposalStatus(uetr, "PAYMENT_MIRROR", cancellationToken);

    [HttpGet("/api/v1/vector-zulu/proposals/{transferId}/approval", Order = -100)]
    public async Task<IActionResult> GetProposalApprovalInstructions(
        string transferId,
        CancellationToken cancellationToken)
    {
        var transfer = await _db.TreasuryTransfers
            .AsNoTracking()
            .FirstOrDefaultAsync(
                candidate => candidate.TransferId == transferId
                    && candidate.InitiatedBy == "vector-zulu",
                cancellationToken);

        if (transfer is null)
        {
            return NotFound(new
            {
                success = false,
                transferId,
                status = "NOT_FOUND",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }

        return Ok(new
        {
            success = true,
            transferId,
            transfer.Uetr,
            status = transfer.Status,
            movementStatus = transfer.MovementStatus,
            proposalOnly = true,
            executionEnabled = false,
            approvalProcess = BuildApprovalProcess(transfer.TransferId),
            timestampUtc = DateTimeOffset.UtcNow
        });
    }

    [HttpPost("/api/v1/vector-zulu/proposals/{transferId}/authorize", Order = -100)]
    public async Task<IActionResult> AuthorizeProposal(
        string transferId,
        CancellationToken cancellationToken)
    {
        var authentication = await HttpContext.AuthenticateAsync("VectorZulu");
        var tenantClaim = authentication.Principal?.FindFirst("tenant")?.Value;
        var tenantHeader = Request.Headers["X-Tenant-Id"].FirstOrDefault();
        if (!authentication.Succeeded
            || !string.Equals(tenantClaim, "vector-zulu", StringComparison.OrdinalIgnoreCase)
            || !string.Equals(tenantHeader, "vector-zulu", StringComparison.OrdinalIgnoreCase))
        {
            return Unauthorized(new
            {
                success = false,
                eventType = "vector-zulu.proposal.authorization.rejected",
                transferId,
                reason = "JWT_OR_TENANT_INVALID",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }

        Request.EnableBuffering();
        Request.Body.Position = 0;
        using var reader = new StreamReader(Request.Body, Encoding.UTF8, leaveOpen: true);
        var body = await reader.ReadToEndAsync(cancellationToken);
        Request.Body.Position = 0;
        var timestamp = Request.Headers["x-lick-ts"].FirstOrDefault();
        var signature = Request.Headers["x-lick-sig"].FirstOrDefault()
            ?? Request.Headers["x-lick-signature"].FirstOrDefault();
        var signer = Request.Headers["x-lick-signer"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(timestamp)
            || string.IsNullOrWhiteSpace(signature)
            || !string.Equals(signer, "vector-zulu", StringComparison.OrdinalIgnoreCase)
            || !long.TryParse(timestamp, out var seconds)
            || Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - seconds) > 300
            || !await _lickKeys.ValidateLickSignatureAsync(
                body,
                signature,
                timestamp,
                signer,
                cancellationToken))
        {
            return Unauthorized(new
            {
                success = false,
                eventType = "vector-zulu.proposal.authorization.rejected",
                transferId,
                reason = "LICK_INVALID",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }

        var transfer = await _db.TreasuryTransfers
            .AsNoTracking()
            .FirstOrDefaultAsync(
                candidate => candidate.TransferId == transferId
                    && candidate.InitiatedBy == "vector-zulu",
                cancellationToken);
        if (transfer is null)
            return NotFound(new { success = false, transferId, status = "NOT_FOUND" });

        if (!string.Equals(transfer.Status, "PENDING_APPROVAL", StringComparison.OrdinalIgnoreCase))
        {
            return Conflict(new
            {
                success = false,
                transferId,
                status = transfer.Status,
                error = "Only PENDING_APPROVAL proposals can be authorized."
            });
        }

        var correlationId = Request.Headers["X-Correlation-ID"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();
        const string runbookId = "RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1";
        await _eventPublisher.PublishAsync("sentinel-events", new
        {
            eventType = "vector-zulu.proposal.programmatically-authorized",
            correlationId,
            causationId = $"http:{correlationId}",
            timestampUtc = DateTimeOffset.UtcNow,
            tenantId = "vector-zulu",
            transferId,
            transfer.Uetr,
            authorizationStatus = "AUTHORIZED_PENDING_RUNBOOK",
            executionEnabled = false,
            runbookId,
            runbookRegistered = true,
            runbookMode = "VERIFICATION_ONLY",
            directExecutionSupported = false
        }, cancellationToken);

        return Accepted(new
        {
            success = true,
            transferId,
            transfer.Uetr,
            authorizationStatus = "AUTHORIZED_PENDING_RUNBOOK",
            authorizedBy = new[] { "VectorZulu JWT", "tenant claim", "canonical LICK" },
            executionEnabled = false,
            runbookId,
            runbookRegistered = true,
            runbookMode = "VERIFICATION_ONLY",
            directExecutionSupported = false,
            confirmationPhrase = $"CONFIRM RUNBOOK EXECUTION: {runbookId}",
            runbookParameters = new
            {
                transferId,
                transfer.Uetr,
                amount = transfer.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                transfer.Currency,
                expectedStatus = "PENDING_APPROVAL",
                expectedMovementStatus = "PENDING_APPROVAL",
                executionIntentObject = new
                {
                    runbookId,
                    transferId,
                    requestedAction = "VERIFY_PROPOSAL_AND_INSTRUCTIONS",
                    verificationOnly = true
                }
            },
            requiredExecutionGates = new[]
            {
                "registered verification-only proposal preflight",
                "context-bound verification-only execution intent",
                "RS256 approval envelope",
                "exact confirmation phrase",
                "PNR state Armed",
                "kill-switch clear",
                "complete beneficiary and rail instruction",
                "separately registered rail-specific execution adapter"
            },
            missingExecutionParameters = new[] { "beneficiaryInstruction", "railInstruction" },
            nextAction = "Submit a fresh RS256 approval envelope bound to complete beneficiary and rail instructions. This registered runbook verifies only; movement remains blocked pending a separate rail-specific adapter.",
            timestampUtc = DateTimeOffset.UtcNow
        });
    }

    [HttpGet("/api/v1/insurance/health")]
    public IActionResult GetInsuranceHealth() => Ok(new
    {
        success = true,
        service = "insurance-compatibility",
        status = "available",
        executionEnabled = false,
        timestampUtc = DateTimeOffset.UtcNow
    });

    [HttpGet("/api/v1/claims/health")]
    public IActionResult GetClaimsHealth() => Ok(new
    {
        success = true,
        service = "claims-compatibility",
        status = "available",
        executionEnabled = false,
        timestampUtc = DateTimeOffset.UtcNow
    });

    private async Task<IActionResult> GetProposalStatus(
        string uetr,
        string responseType,
        CancellationToken cancellationToken)
    {
        if (!Guid.TryParse(uetr, out _))
            return BadRequest(new { success = false, uetr, error = "uetr must be an RFC4122 UUID" });

        var transfer = await _db.TreasuryTransfers
            .AsNoTracking()
            .Where(candidate => candidate.Uetr == uetr)
            .OrderByDescending(candidate => candidate.CreatedAt)
            .FirstOrDefaultAsync(cancellationToken);

        if (transfer is null)
        {
            var settlement = await _db.SettlementTransactions
                .AsNoTracking()
                .Where(candidate => candidate.Uetr == uetr)
                .OrderByDescending(candidate => candidate.CreatedAt)
                .FirstOrDefaultAsync(cancellationToken);

            if (settlement is not null)
            {
                return Ok(new
                {
                    success = true,
                    type = responseType,
                    transactionId = settlement.Id,
                    koreId = settlement.PaymentId,
                    uetr,
                    status = settlement.Status,
                    groupStatus = MapPacsStatus(settlement.Status),
                    glPosted = settlement.GlPosted,
                    settledAt = settlement.SettledAt,
                    postedAt = settlement.PostedAt,
                    reconciledAt = settlement.ReconciledAt,
                    source = "settlement-transactions",
                    createdAt = settlement.CreatedAt,
                    timestampUtc = DateTimeOffset.UtcNow
                });
            }

            return NotFound(new
            {
                success = false,
                type = responseType,
                uetr,
                status = "NOT_FOUND",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }

        return Ok(new
        {
            success = true,
            type = responseType,
            transferId = transfer.TransferId,
            uetr,
            status = transfer.Status,
            movementStatus = transfer.MovementStatus,
            provider = transfer.Provider,
            method = transfer.Method,
            groupStatus = MapPacsStatus(transfer.Status),
            requiresApproval = string.Equals(transfer.Status, "PENDING_APPROVAL", StringComparison.OrdinalIgnoreCase),
            proposalOnly = string.Equals(transfer.InitiatedBy, "vector-zulu", StringComparison.OrdinalIgnoreCase),
            executionEnabled = false,
            approvalProcess = string.Equals(transfer.InitiatedBy, "vector-zulu", StringComparison.OrdinalIgnoreCase)
                ? BuildApprovalProcess(transfer.TransferId)
                : null,
            createdAt = transfer.CreatedAt,
            timestampUtc = DateTimeOffset.UtcNow
        });
    }

    private static object BuildApprovalProcess(string transferId) => new
    {
        mode = "PROGRAMMATIC_AUTH_THEN_RUNBOOK",
        authorizationEndpoint = $"/api/v1/vector-zulu/proposals/{transferId}/authorize",
        authorizationMethod = "VectorZulu JWT + tenant claim + canonical LICK",
        humanApprovalRequired = false,
        directExecutionSupported = false,
        runbookRegistered = true,
        runbookMode = "VERIFICATION_ONLY",
        requiredControls = new[]
        {
            "RS256 approval envelope",
            "exact runbook confirmation phrase",
            "PNR preflight with kill-switch clear",
            "separately registered rail-specific execution adapter",
            "complete executable beneficiary and rail instruction"
        },
        nextAction = "Call the authorization endpoint with valid JWT and canonical LICK. The registered runbook verifies the proposal and complete instructions; direct financial execution remains blocked."
    };

    private static string MapPacsStatus(string status) => status.ToUpperInvariant() switch
    {
        "COMPLETED" or "SETTLED" or "POSTED" => "ACCC",
        "DISPATCHED" => "ACSP",
        "FAILED" or "DLQ" => "RJCT",
        _ => "PDNG"
    };
}