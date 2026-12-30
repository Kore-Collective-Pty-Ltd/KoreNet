using System.Text.Json;
using System.Security.Claims;
using Common.Fabric.Configuration;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Services.Admin;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/approvals")]
[Authorize]
public sealed class ApprovalsV1Controller : ControllerBase
{
    private readonly IApprovalWorkflowService _approvalWorkflow;
    private readonly IVisibilityMetricsDataService _metrics;
    private readonly IAdminConsoleService _adminConsole;
    private readonly ILogger<ApprovalsV1Controller> _logger;

    private static readonly JsonSerializerOptions JsonOptions = new() { PropertyNameCaseInsensitive = true };

    public ApprovalsV1Controller(
        IApprovalWorkflowService approvalWorkflow,
        IVisibilityMetricsDataService metrics,
        IAdminConsoleService adminConsole,
        ILogger<ApprovalsV1Controller> logger)
    {
        _approvalWorkflow = approvalWorkflow;
        _metrics = metrics;
        _adminConsole = adminConsole;
        _logger = logger;
    }

    [HttpGet("console")]
    [AllowAnonymous]
    public IActionResult GetConsoleProfile() =>
        Ok(new
        {
            host = "approvals.korenet.cloud",
            tier = SovereignTierProfile.TierId,
            displayName = SovereignTierProfile.DisplayName,
            edition = SovereignTierProfile.Edition,
            passportTier = SovereignTierProfile.PassportTier,
            m365IntegrationEnabled = true,
            modes = SovereignTierProfile.Modes,
            auditTiers = SovereignTierProfile.AuditTiers,
            primeInfinityPlusPlusPlusMode = true,
            timestamp = DateTime.UtcNow
        });

    [HttpGet("queue")]
    public async Task<IActionResult> GetQueue([FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var queue = await _approvalWorkflow.GetApprovalQueueAsync(limit, ct);
        return Ok(queue.Select(MapQueueItem).ToList());
    }

    // Exact handoff from the read-only signing portal. This endpoint never
    // substitutes the global queue or imports email-roster roles as entitlement.
    [HttpGet("assigned")]
    public async Task<IActionResult> GetAssigned([FromQuery] string requestId)
    {
        if (string.IsNullOrWhiteSpace(requestId) || requestId.Length > 200 || requestId != requestId.Trim())
            return BadRequest();
        if (User.Identity?.IsAuthenticated != true)
            return Unauthorized();

        // Use the same actor and signed role claims as Approve/Reject. If that
        // actor cannot be bound to an authenticated subject/email alias, deny.
        var actor = User.Identity?.Name ?? User.FindFirst(ClaimTypes.NameIdentifier)?.Value ?? User.FindFirst("sub")?.Value;
        var (identities, _) = ApprovalController.ResolvePendingApprovalReader(User);
        if (string.IsNullOrWhiteSpace(actor) ||
            !identities.Contains(actor, StringComparer.OrdinalIgnoreCase))
            return NotFound();

        var scoped = await _approvalWorkflow.GetPendingApprovalsForUserAsync(actor, GetActorRoles());
        var matches = ApprovalController.FilterPendingApprovalInbox(scoped, identities)
            .Where(item => string.Equals(item.RequestId, requestId, StringComparison.Ordinal))
            .Take(2).ToArray();
        if (matches.Length != 1)
            return NotFound();
        // Eligibility is not approval. SubmitVoteAsync still rechecks policy.
        return Ok(new[] { MapQueueItem(matches[0]) });
    }

    [HttpGet("errors")]
    public async Task<IActionResult> GetErrors([FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var alerts = await _metrics.GetActiveAlertsAsync(null, ct);
        var errors = alerts
            .Where(a => !a.IsResolved)
            .OrderByDescending(a => a.CreatedAt)
            .Take(limit)
            .Select(a => new
            {
                id = a.AlertId,
                severity = a.Severity.ToString().ToLowerInvariant(),
                module = a.Component,
                message = string.IsNullOrWhiteSpace(a.Message) ? a.Title : a.Message,
                source = a.Component,
                timestamp = a.CreatedAt,
                status = "open",
                category = "platform"
            });

        return Ok(new { count = errors.Count(), errors });
    }

    [HttpGet("m365")]
    public async Task<IActionResult> GetM365Integration(CancellationToken ct = default)
    {
        var certification = await _adminConsole.GetM365CertificationAsync(ct);
        return Ok(new
        {
            integrationEnabled = true,
            teamsApprovalRouting = true,
            graphApiConfigured = certification.GraphApiConfigured,
            entraDeclared = certification.EntraDeclared,
            copilotEnabled = certification.CopilotEnabled,
            agents365Enabled = certification.Agents365Enabled,
            certifiedAgents = certification.CertifiedAgents,
            totalAgents = certification.TotalAgents,
            certificationScore = certification.CertificationScore,
            status = certification.Status,
            agents = certification.Agents,
            timestamp = certification.Timestamp
        });
    }

    [HttpPost("{requestId}/approve")]
    public async Task<IActionResult> Approve(string requestId, [FromBody] ApprovalV1ActionDto? body, CancellationToken ct = default)
    {
        var actor = User.Identity?.Name ?? User.FindFirst(ClaimTypes.NameIdentifier)?.Value ?? User.FindFirst("sub")?.Value;
        if (string.IsNullOrWhiteSpace(actor)) return Unauthorized();
        try
        {
            var updated = await _approvalWorkflow.SubmitVoteAsync(
                requestId,
                new ApprovalVoteRequest { Decision = VoteDecision.Approve, Reason = body?.Reason ?? "Approved for release" },
                actor,
                GetActorRoles());
            return Ok(MapQueueItem(updated));
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Approval failed for {RequestId}", requestId);
            return BadRequest(new { success = false, error = ex.Message });
        }
    }

    [HttpPost("{requestId}/reject")]
    public async Task<IActionResult> Reject(string requestId, [FromBody] ApprovalV1ActionDto? body, CancellationToken ct = default)
    {
        var actor = User.Identity?.Name ?? User.FindFirst(ClaimTypes.NameIdentifier)?.Value ?? User.FindFirst("sub")?.Value;
        if (string.IsNullOrWhiteSpace(actor)) return Unauthorized();
        try
        {
            var updated = await _approvalWorkflow.SubmitVoteAsync(
                requestId,
                new ApprovalVoteRequest { Decision = VoteDecision.Reject, Reason = body?.Reason ?? "Rejected by checker" },
                actor,
                GetActorRoles());
            return Ok(MapQueueItem(updated));
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Rejection failed for {RequestId}", requestId);
            return BadRequest(new { success = false, error = ex.Message });
        }
    }

    [HttpPost("for-payment")]
    public async Task<IActionResult> CreateForPayment([FromBody] PaymentApprovalCreateRequest body, CancellationToken ct = default)
    {
        var actor = User.Identity?.Name ?? User.FindFirst("sub")?.Value ?? "maker";
        try
        {
            var created = await _approvalWorkflow.CreatePaymentApprovalAsync(body, actor, ct);
            return Ok(MapQueueItem(created));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { success = false, error = ex.Message });
        }
    }

    private static object MapQueueItem(ApprovalRequest request)
    {
        var metadata = ParseMetadata(request.Metadata);
        var blockers = new List<string>();
        if (request.Status == ApprovalStatus.Pending && request.ExpiresAt.HasValue && DateTime.UtcNow > request.ExpiresAt.Value)
            blockers.Add("Approval request expired");
        if (string.IsNullOrWhiteSpace(request.ToAddress))
            blockers.Add("Beneficiary account missing");

        var auditTrail = new List<string>
        {
            $"{request.CreatedAt:u} - Request submitted by {request.InitiatedBy}"
        };
        foreach (var vote in request.Votes)
        {
            auditTrail.Add($"{vote.VotedAt:u} - {vote.VoterUsername} voted {vote.Decision}");
        }

        return new
        {
            id = request.RequestId,
            requestId = request.RequestId,
            status = MapStatus(request.Status),
            requestedBy = request.InitiatedBy,
            approvedBy = request.Votes.FirstOrDefault(v => v.Decision == VoteDecision.Approve)?.VoterUsername,
            createdAt = request.CreatedAt,
            expiresAt = request.ExpiresAt,
            requestMode = request.PaymentType switch
            {
                "fiat_conversion" => "SWIFT Payment Request",
                "crypto_withdrawal" => "Treasury Crypto Withdrawal",
                _ => "Treasury to Nostro"
            },
            source = request.FromVaultId,
            destinationBic = metadata.TryGetValue("destinationBic", out var bic) ? bic : "KORENETZA",
            beneficiary = metadata.TryGetValue("beneficiary", out var beneficiary) ? beneficiary : request.ToAddress,
            beneficiaryAccount = request.ToAddress,
            amount = request.Amount.ToString("F2"),
            currency = request.Currency,
            complianceSummary = $"Four-eyes policy: {request.RequiredApprovalCount} of {request.RequiredApprovers.Length} approvals required.",
            approvalBand = request.ApprovalBand,
            approvalAmountZar = request.ApprovalAmountZar,
            requiredApproverRoles = request.RequiredApprovers,
            blockers,
            auditTrail
        };
    }

    private IReadOnlyCollection<string> GetActorRoles()
    {
        var roles = new HashSet<string>(
            User.FindAll(ClaimTypes.Role).Select(claim => claim.Value),
            StringComparer.OrdinalIgnoreCase);
        foreach (var claim in User.FindAll("roles"))
        {
            foreach (var role in claim.Value.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
                roles.Add(role);
        }
        return roles;
    }

    private static string MapStatus(ApprovalStatus status) => status switch
    {
        ApprovalStatus.Pending => "PENDING_CHECKER",
        ApprovalStatus.Approved => "APPROVED_FOR_RELEASE",
        ApprovalStatus.Rejected => "REJECTED",
        ApprovalStatus.Expired => "EXPIRED",
        ApprovalStatus.Executed => "APPROVED_FOR_RELEASE",
        _ => "PENDING_CHECKER"
    };

    private static Dictionary<string, string> ParseMetadata(string metadata)
    {
        if (string.IsNullOrWhiteSpace(metadata))
            return new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        try
        {
            return JsonSerializer.Deserialize<Dictionary<string, string>>(metadata, JsonOptions)
                ?? new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        }
        catch
        {
            return new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        }
    }
}

public sealed class ApprovalV1ActionDto
{
    public string? Reason { get; set; }
}
