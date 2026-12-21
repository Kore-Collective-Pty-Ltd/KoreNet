using System.Net.Http.Json;
using System.Text.Json;
using KoreNet.API.Authorization;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Backend for the Teams adaptive-card approval bridge. The msteams bot's
/// TeamsApprovalInvokeHandler validates the invoke contract, binds the actor
/// to the Teams tenant, and forwards the invoke here carrying a delegated
/// Entra token (audience <c>Teams:ApprovalBridge:Audience</c>, scope
/// <c>Teams:ApprovalBridge:Scope</c>).
///
/// Decisions for approvals minted by <see cref="IApprovalService"/> are
/// recorded in the durable dual-control store. Approvals minted by the Apex
/// Elite control plane (identified by a <c>request_id</c> payload field) are
/// forwarded to its decision endpoint when
/// <c>Teams:ApprovalBridge:ApexDecisionEndpoint</c> is configured; without a
/// configured backend the request fails closed.
/// </summary>
[ApiController]
[Route("api/teams/approval-bridge")]
public sealed class TeamsApprovalBridgeController : ControllerBase
{
    private readonly IApprovalService _approvals;
    private readonly ICardTokenSigner _cardTokens;
    private readonly IHttpClientFactory _clients;
    private readonly IConfiguration _configuration;
    private readonly ILogger<TeamsApprovalBridgeController> _logger;

    public TeamsApprovalBridgeController(
        IApprovalService approvals,
        ICardTokenSigner cardTokens,
        IHttpClientFactory clients,
        IConfiguration configuration,
        ILogger<TeamsApprovalBridgeController> logger)
    {
        _approvals = approvals;
        _cardTokens = cardTokens;
        _clients = clients;
        _configuration = configuration;
        _logger = logger;
    }

    [HttpPost("invoke")]
    [Authorize(AuthenticationSchemes = NostroAuthorization.EntraScheme)]
    public async Task<IActionResult> InvokeAsync([FromBody] JsonElement payload, CancellationToken cancellationToken)
    {
        // Delegated-token contract: audience + scope. The Entra scheme validates
        // issuer/signature/expiry; the bridge-specific aud and scp are checked
        // here so a token minted for another KoreNet API cannot replay.
        var requiredAudience = _configuration["Teams:ApprovalBridge:Audience"];
        if (!string.IsNullOrWhiteSpace(requiredAudience)
            && !User.FindAll("aud").Any(claim => string.Equals(claim.Value, requiredAudience, StringComparison.Ordinal)))
        {
            return BridgeError(403, "Approval bridge audience mismatch");
        }

        var requiredScope = _configuration["Teams:ApprovalBridge:Scope"] ?? "ApprovalDecision.Execute";
        var scopes = User.FindAll("scp")
            .SelectMany(claim => claim.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries));
        if (!scopes.Contains(requiredScope, StringComparer.Ordinal))
        {
            return BridgeError(403, "Approval bridge scope is required");
        }

        // Re-validate the invoke contract — the bot handler is the first gate,
        // the bridge does not inherit trust.
        if (!payload.TryGetProperty("value", out var value)
            || !value.TryGetProperty("action", out var action)
            || !action.TryGetProperty("data", out var data)
            || Text(action, "type") != "Action.Execute"
            || Text(action, "verb") is not ("approve" or "reject")
            || Text(data, "action") != Text(action, "verb")
            || !Guid.TryParse(Text(data, "approvalId"), out var approvalId)
            || !Guid.TryParse(Text(data, "correlationId"), out var correlationId)
            || correlationId == Guid.Empty)
        {
            return BridgeError(400, "Malformed approval invoke payload");
        }

        var verb = Text(action, "verb")!;

        // The bot handler injects actorAadId from the Teams activity's AAD
        // object id; it must match the delegated token's oid or the payload
        // was tampered with between hop one and hop two.
        var tokenOid = User.FindFirst("oid")?.Value ?? User.FindFirst("http://schemas.microsoft.com/identity/claims/objectidentifier")?.Value;
        var actorAadId = Text(data, "actorAadId");
        if (string.IsNullOrWhiteSpace(tokenOid) || !Guid.TryParse(tokenOid, out var actorOid)
            || actorOid == Guid.Empty
            || !string.Equals(actorAadId, tokenOid, StringComparison.OrdinalIgnoreCase))
        {
            return BridgeError(403, "Actor identity does not match the delegated token");
        }

        var displayName = User.FindFirst("name")?.Value
            ?? User.FindFirst("preferred_username")?.Value
            ?? tokenOid;
        var reason = Text(data, "reason");
        var approval = await _approvals.GetApprovalAsync(approvalId, cancellationToken);

        if (approval is null)
        {
            return await ForwardToApexDecisionEndpoint(data, verb, cancellationToken);
        }

        // The bridge's correlation binding: the card's correlationId must be the
        // one persisted with the approval, or this invoke belongs to another flow.
        if (approval.CorrelationId != Guid.Empty && approval.CorrelationId != correlationId)
        {
            return BridgeError(400, "Approval correlation does not match the stored request");
        }

        // Card-token binding proves the invoke came from the issued card, not a
        // replayed or hand-crafted payload carrying a valid approvalId.
        var cardToken = Text(data, "cardToken");
        if (string.IsNullOrWhiteSpace(cardToken))
        {
            return BridgeError(400, "Card token is required");
        }
        var verification = _cardTokens.VerifyApprovalToken(cardToken, approval, actorOid);
        if (!verification.IsValid)
        {
            _logger.LogWarning("Approval bridge card token rejected; approvalId={ApprovalId}; correlationId={CorrelationId}; reason={Reason}",
                approvalId, correlationId, verification.Error);
            return BridgeError(403, "Card token verification failed");
        }

        // Resolve the approver group from trusted token claims. The `groups`
        // claim carries Entra object ids; GroupObjectIds maps those ids onto
        // the required-group names. Some tenants emit display names in
        // `groups`, so both shapes are matched against RequiredGroups.
        var tokenGroups = User.FindAll("groups").Select(claim => claim.Value).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var groupObjectIds = ResolveGroupObjectIds(_configuration, out var rejectedGroupKeys);
        if (rejectedGroupKeys > 0)
        {
            _logger.LogWarning("Approval bridge GroupObjectIds rejected: {Count} key(s) are not Entra object ids; object-id group mapping disabled; approvalId={ApprovalId}; correlationId={CorrelationId}",
                rejectedGroupKeys, approvalId, correlationId);
        }
        var actorGroup = approval.RequiredGroups.FirstOrDefault(group => tokenGroups.Contains(group))
            ?? groupObjectIds.Where(entry => tokenGroups.Contains(entry.Key))
                .Select(entry => entry.Value)
                .FirstOrDefault(name => approval.RequiredGroups.Contains(name));
        if (actorGroup is null)
        {
            _logger.LogWarning("Approval bridge actor not in a required approver group; approvalId={ApprovalId}; correlationId={CorrelationId}",
                approvalId, correlationId);
            return BridgeError(403, "Actor is not a member of a required approver group");
        }

        try
        {
            var decision = await _approvals.RecordDecisionAsync(
                approvalId,
                actorOid.ToString("D"),
                displayName,
                actorGroup,
                verb == "approve" ? 1 : 2,
                reason,
                cancellationToken);
            var updated = await _approvals.GetApprovalAsync(approvalId, cancellationToken);
            _logger.LogInformation("Approval bridge decision recorded; approvalId={ApprovalId}; decision={Decision}; correlationId={CorrelationId}",
                approvalId, decision.DecisionString, correlationId);
            return DecisionCard(approvalId, correlationId, decision.DecisionString,
                updated?.StatusString ?? "RECORDED", displayName, actorGroup, reason);
        }
        catch (InvalidOperationException exception)
        {
            _logger.LogWarning(exception, "Approval bridge decision rejected; approvalId={ApprovalId}; correlationId={CorrelationId}",
                approvalId, correlationId);
            return BridgeError(409, exception.Message);
        }
    }

    /// <summary>
    /// Reads <c>Teams:ApprovalBridge:GroupObjectIds</c> (Entra group object id ->
    /// approver group name). Every key must be a non-empty GUID; any other key
    /// (for example an unreplaced <c>REPLACE_WITH_*</c> placeholder) disables the
    /// whole mapping so a misconfigured map can never authorise an approver.
    /// </summary>
    public static IReadOnlyDictionary<string, string> ResolveGroupObjectIds(IConfiguration configuration, out int rejectedKeys)
    {
        var configured = configuration.GetSection("Teams:ApprovalBridge:GroupObjectIds").Get<Dictionary<string, string>>()
            ?? new Dictionary<string, string>();
        rejectedKeys = configured.Count(entry =>
            !Guid.TryParse(entry.Key, out var objectId) || objectId == Guid.Empty || string.IsNullOrWhiteSpace(entry.Value));
        return rejectedKeys > 0
            ? new Dictionary<string, string>()
            : new Dictionary<string, string>(configured, StringComparer.OrdinalIgnoreCase);
    }

    private async Task<IActionResult> ForwardToApexDecisionEndpoint(
        JsonElement data, string verb, CancellationToken cancellationToken)
    {
        var endpoint = _configuration["Teams:ApprovalBridge:ApexDecisionEndpoint"];
        var requestId = Text(data, "request_id");
        var decidedBy = User.FindFirst("preferred_username")?.Value
            ?? User.FindFirst("upn")?.Value
            ?? User.FindFirst("email")?.Value;
        if (string.IsNullOrWhiteSpace(endpoint) || string.IsNullOrWhiteSpace(requestId))
        {
            return BridgeError(404, "Approval not found");
        }
        if (string.IsNullOrWhiteSpace(decidedBy))
        {
            return BridgeError(403, "Delegated token carries no approver identity");
        }

        var serviceKey = _configuration["Teams:ApprovalBridge:ApexServiceKey"];
        if (string.IsNullOrWhiteSpace(serviceKey))
        {
            serviceKey = _configuration["KORENET_SERVICE_SECRET"];
        }
        if (string.IsNullOrWhiteSpace(serviceKey))
        {
            _logger.LogError("Apex decision endpoint authentication is not configured; requestId={RequestId}", requestId);
            return BridgeError(502, "Approval decision backend authentication is not configured");
        }

        try
        {
            var client = _clients.CreateClient("TeamsApprovalBridge");
            using var request = new HttpRequestMessage(HttpMethod.Post, endpoint)
            {
                Content = JsonContent.Create(new { request_id = requestId, action = verb, decided_by = decidedBy }),
            };
            request.Headers.TryAddWithoutValidation("X-KoreNet-Service-Key", serviceKey);
            request.Headers.TryAddWithoutValidation("X-Kore-Service-Key", serviceKey);
            using var response = await client.SendAsync(request, cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Apex decision endpoint rejected; status={Status}; requestId={RequestId}",
                    (int)response.StatusCode, requestId);
                return BridgeError(502, "Approval decision backend rejected the request");
            }
            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken);
            if (!body.TryGetProperty("processed", out var processed) || processed.ValueKind != JsonValueKind.True)
            {
                var reasonText = body.TryGetProperty("reason", out var r) && r.ValueKind == JsonValueKind.String
                    ? r.GetString() : "decision not processed";
                return BridgeError(409, reasonText ?? "decision not processed");
            }
            var status = body.TryGetProperty("status", out var s) && s.ValueKind == JsonValueKind.String
                ? s.GetString() ?? "RECORDED" : "RECORDED";
            _logger.LogInformation("Apex approval decision forwarded; requestId={RequestId}; status={Status}", requestId, status);
            return DecisionCard(null, null, verb == "approve" ? "APPROVE" : "REJECT", status, decidedBy, "Apex Elite", null);
        }
        catch (HttpRequestException exception)
        {
            _logger.LogError(exception, "Apex decision endpoint unreachable; requestId={RequestId}", requestId);
            return BridgeError(502, "Approval decision backend unreachable");
        }
    }

    /// <summary>
    /// Invoke-response body the bot handler wraps for Teams: a refreshed card
    /// replacing the approve/reject buttons with the recorded outcome.
    /// </summary>
    private OkObjectResult DecisionCard(Guid? approvalId, Guid? correlationId, string decision,
        string status, string actor, string group, string? reason)
    {
        var facts = new List<object>
        {
            new { title = "Decision", value = decision },
            new { title = "Status", value = status },
            new { title = "Decided by", value = actor },
            new { title = "Approver group", value = group },
        };
        if (approvalId is not null) facts.Insert(0, new { title = "Approval", value = approvalId.Value.ToString("D") });
        if (correlationId is not null) facts.Add(new { title = "Correlation", value = correlationId.Value.ToString("D") });
        if (!string.IsNullOrWhiteSpace(reason)) facts.Add(new { title = "Reason", value = reason });

        return Ok(new
        {
            statusCode = 200,
            type = "application/vnd.microsoft.card.adaptive",
            value = new
            {
                type = "AdaptiveCard",
                version = "1.4",
                body = new object[]
                {
                    new { type = "TextBlock", text = "KoreNet Approval — decision recorded", weight = "Bolder", size = "Medium" },
                    new { type = "FactSet", facts = facts.ToArray() },
                },
            },
        });
    }

    /// <summary>
    /// Invoke-response error body in the same shape the bot handler emits, so
    /// Teams renders a readable card-level error instead of a dead tap.
    /// </summary>
    private OkObjectResult BridgeError(int statusCode, string message) => Ok(new
    {
        statusCode,
        type = "application/vnd.microsoft.error",
        value = new { code = "ApprovalBridge", message },
    });

    private static string? Text(JsonElement element, string property)
        => element.TryGetProperty(property, out var value) && value.ValueKind == JsonValueKind.String
            ? value.GetString()
            : null;
}
