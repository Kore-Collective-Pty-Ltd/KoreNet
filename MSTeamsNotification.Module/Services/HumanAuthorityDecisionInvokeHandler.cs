using System.Security.Claims;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Records Bryan Maiden's decisions from the Human Authority Decision card
/// (docs/governance/human-authority-ai-cooperation.md). The decision-maker is
/// the authenticated, tenant-bound Teams actor matched against
/// <c>Teams:HumanAuthority:OwnerAadObjectId</c>; card-supplied identity is
/// ignored. Recording is idempotent per <c>decisionId</c>, audited to
/// <c>sentinel-events</c>, and executes nothing downstream.
/// </summary>
public sealed class HumanAuthorityDecisionInvokeHandler(IConfiguration configuration, IHumanAuthorityDecisionStore store,
    SentinelCardAuditPublisher audit, IHumanAuthorityErrorPublisher errors, ILogger<HumanAuthorityDecisionInvokeHandler> logger)
{
    private const string Source = "msteams-human-authority";

    public async Task<InvokeResponse?> TryHandleAsync(ITurnContext<IInvokeActivity> turn, CancellationToken cancellationToken)
    {
        if (turn.Activity.Name != "adaptiveCard/action") return null;
        var value = turn.Activity.Value is null ? new JObject() : JObject.FromObject(turn.Activity.Value);
        var action = value["action"] as JObject;
        var verb = Text(action?["verb"]);
        if (Text(action?["type"]) != "Action.Execute"
            || (verb != HumanAuthorityDecisionCardBuilder.AcceptAdviceVerb && verb != HumanAuthorityDecisionCardBuilder.DirectionVerb))
            return null;

        var data = action?["data"] as JObject ?? new JObject();
        var correlationId = Guid.TryParse(Text(data["correlationId"]), out var parsedCorrelation) && parsedCorrelation != Guid.Empty
            ? parsedCorrelation : Guid.NewGuid();
        var correlation = correlationId.ToString("D");

        var identity = turn.TurnState.Get<ClaimsIdentity>(BotAdapter.BotIdentityKey);
        var tenantConfig = configuration["Teams:HumanAuthority:TenantId"] ?? configuration["MicrosoftAppTenantId"];
        var ownerConfig = configuration["Teams:HumanAuthority:OwnerAadObjectId"];
        if (!Guid.TryParse(tenantConfig, out var tenant) || tenant == Guid.Empty
            || !Guid.TryParse(ownerConfig, out var owner) || owner == Guid.Empty)
        {
            logger.LogError("Human authority card is not configured; correlationId={CorrelationId} source={Source} severity=HIGH timestampUtc={TimestampUtc}",
                correlation, Source, DateTime.UtcNow);
            await Reject("not-configured", correlation, verb!, null, cancellationToken);
            await errors.PublishAsync(ServiceBusHumanAuthorityErrorPublisher.InfrastructureTopic, "HIGH", "HUMAN_AUTHORITY_NOT_CONFIGURED",
                "Teams:HumanAuthority:TenantId or OwnerAadObjectId is missing or invalid", correlation,
                new Dictionary<string, string?> { ["verb"] = verb }, cancellationToken);
            return Error(503, "Human authority owner or tenant is not configured; no decision was recorded");
        }

        var activityTenant = turn.Activity.GetChannelData<TeamsChannelData>()?.Tenant?.Id;
        if (identity?.IsAuthenticated != true || !Guid.TryParse(activityTenant, out var actualTenant) || actualTenant != tenant
            || !Guid.TryParse(turn.Activity.From?.AadObjectId, out var actor) || actor == Guid.Empty)
        {
            await Reject("unauthenticated-or-wrong-tenant", correlation, verb!, null, cancellationToken);
            await errors.PublishAsync(ServiceBusHumanAuthorityErrorPublisher.VaultTopic, "MEDIUM", "HUMAN_AUTHORITY_UNAUTHENTICATED",
                "Card action was not an authenticated activity from the configured tenant", correlation,
                new Dictionary<string, string?> { ["verb"] = verb, ["activityTenant"] = activityTenant }, cancellationToken);
            return Error(403, "Authenticated tenant-bound Teams activity required");
        }
        if (actor != owner)
        {
            await Reject("actor-not-human-authority", correlation, verb!, actor, cancellationToken);
            await errors.PublishAsync(ServiceBusHumanAuthorityErrorPublisher.VaultTopic, "HIGH", "HUMAN_AUTHORITY_ACTOR_REJECTED",
                "A Teams user other than the configured human authority attempted to record a decision", correlation,
                new Dictionary<string, string?> { ["verb"] = verb, ["actorAadId"] = actor.ToString("D") }, cancellationToken);
            return Error(403, "Only the configured human authority can record this decision");
        }

        if (!Guid.TryParse(Text(data["decisionId"]), out var decisionId) || decisionId == Guid.Empty)
            return Error(400, "Card is missing a valid decisionId; request a fresh card");

        var isDirection = verb == HumanAuthorityDecisionCardBuilder.DirectionVerb;
        var adviceId = Trimmed(data["adviceId"]);
        var order = Trimmed(data["humanOverrideOrder"]);
        var reason = Trimmed(data["overrideReason"]);
        var affected = Trimmed(data["affectedAction"]);
        var invalid = Validate(isDirection, adviceId, order, reason, affected);
        if (invalid is not null) return Error(400, invalid);

        var record = new JObject
        {
            ["decisionId"] = decisionId.ToString("D"),
            ["correlationId"] = correlation,
            ["decision"] = isDirection ? "HUMAN_DIRECTION_OR_OVERRIDE" : "ACCEPT_AI_ADVICE",
            ["decisionMaker"] = configuration["Teams:HumanAuthority:OwnerDisplayName"] ?? "Bryan Maiden",
            ["actorAadId"] = actor.ToString("D"),
            ["tenantId"] = tenant.ToString("D"),
            ["adviceId"] = adviceId,
            ["humanOverrideOrder"] = isDirection ? order : null,
            ["overrideReason"] = isDirection ? reason : null,
            ["affectedAction"] = isDirection ? affected : null,
            ["aiApprovalAuthority"] = "NONE",
            ["aiVetoAuthority"] = "NONE",
            ["aiGateAuthority"] = "NONE",
            ["executionStatus"] = "NOT_EXECUTED",
            ["cardVersion"] = HumanAuthorityDecisionCardBuilder.CardVersion,
            ["recordedAtUtc"] = DateTime.UtcNow.ToString("o")
        };

        try
        {
            var (recorded, stored) = await store.TryRecordAsync(decisionId, record.ToString(Formatting.None), cancellationToken);
            if (!recorded) return RecordedCard(JObject.Parse(stored), duplicate: true);

            await audit.PublishCardActionAsync("humanAuthority.decision.recorded", correlation,
                record.Properties().ToDictionary(p => p.Name, p => p.Value.Type == JTokenType.Null ? null : p.Value.ToString()),
                cancellationToken);
            logger.LogInformation("Human authority decision recorded; correlationId={CorrelationId} decisionId={DecisionId} decision={Decision} source={Source} severity=INFO",
                correlation, decisionId, record["decision"], Source);
            return RecordedCard(record, duplicate: false);
        }
        catch (Exception exception) when (exception is not OperationCanceledException || !cancellationToken.IsCancellationRequested)
        {
            logger.LogError("Human authority decision recording failed; correlationId={CorrelationId} decisionId={DecisionId} source={Source} severity=HIGH timestampUtc={TimestampUtc} errorType={ErrorType}",
                correlation, decisionId, Source, DateTime.UtcNow, exception.GetType().Name);
            await audit.PublishCardActionAsync("humanAuthority.decision.failed", correlation,
                new Dictionary<string, string?> { ["decisionId"] = decisionId.ToString("D"), ["errorType"] = exception.GetType().Name },
                cancellationToken);
            await errors.PublishAsync(ServiceBusHumanAuthorityErrorPublisher.InfrastructureTopic, "HIGH", "HUMAN_AUTHORITY_RECORD_FAILED",
                "Decision record write failed; outcome unknown", correlation,
                new Dictionary<string, string?> { ["decisionId"] = decisionId.ToString("D"), ["errorType"] = exception.GetType().Name },
                cancellationToken);
            return Error(500, "Decision outcome unknown; inspect the audit event for this correlationId before retrying");
        }
    }

    private static string? Validate(bool isDirection, string? adviceId, string? order, string? reason, string? affected)
    {
        if (adviceId is { Length: > HumanAuthorityDecisionCardBuilder.MaxAdviceIdLength }) return "adviceId is too long";
        if (!isDirection) return null;
        if (order is null) return "A written human direction is required";
        if (affected is null) return "The affected action is required";
        if (order.Length > HumanAuthorityDecisionCardBuilder.MaxOrderLength) return "Written direction exceeds the maximum length";
        if (reason is { Length: > HumanAuthorityDecisionCardBuilder.MaxReasonLength }) return "Reason exceeds the maximum length";
        if (affected.Length > HumanAuthorityDecisionCardBuilder.MaxAffectedActionLength) return "Affected action exceeds the maximum length";
        return null;
    }

    private Task Reject(string reason, string correlation, string verb, Guid? actor, CancellationToken cancellationToken) =>
        audit.PublishCardActionAsync("humanAuthority.decision.rejected", correlation,
            new Dictionary<string, string?> { ["reason"] = reason, ["verb"] = verb, ["actorAadId"] = actor?.ToString("D") },
            cancellationToken);

    private static InvokeResponse RecordedCard(JObject record, bool duplicate)
    {
        var facts = new JArray
        {
            Fact("Decision", record.Value<string>("decision")),
            Fact("Decision maker", record.Value<string>("decisionMaker")),
            Fact("Recorded (UTC)", record.Value<string>("recordedAtUtc")),
            Fact("Decision ID", record.Value<string>("decisionId")),
            Fact("Correlation ID", record.Value<string>("correlationId")),
            Fact("Advice reference", record.Value<string>("adviceId") ?? "Not bound to specific advice"),
            Fact("Execution status", record.Value<string>("executionStatus"))
        };
        if (record.Value<string>("affectedAction") is { } affected) facts.Add(Fact("Affected action", affected));

        var body = new JArray
        {
            new JObject { ["type"] = "TextBlock", ["text"] = duplicate ? "Human authority decision — already recorded" : "Human authority decision recorded",
                ["weight"] = "Bolder", ["size"] = "Medium", ["wrap"] = true },
            new JObject { ["type"] = "FactSet", ["facts"] = facts }
        };
        if (record.Value<string>("humanOverrideOrder") is { } order)
            body.Add(new JObject { ["type"] = "TextBlock", ["text"] = order, ["wrap"] = true, ["spacing"] = "Medium" });
        body.Add(new JObject
        {
            ["type"] = "TextBlock", ["wrap"] = true, ["isSubtle"] = true, ["spacing"] = "Medium",
            ["text"] = "Recording this decision executes nothing. Downstream work proceeds through its own runbook path; its status is reported only from system evidence."
        });

        return new InvokeResponse
        {
            Status = 200,
            Body = new JObject
            {
                ["statusCode"] = 200,
                ["type"] = "application/vnd.microsoft.card.adaptive",
                ["value"] = new JObject { ["type"] = "AdaptiveCard", ["version"] = HumanAuthorityDecisionCardBuilder.CardVersion, ["body"] = body }
            }
        };
    }

    private static JObject Fact(string title, string? value) => new() { ["title"] = title, ["value"] = value ?? "-" };

    private static string? Text(JToken? token) => token?.Type == JTokenType.String ? token.Value<string>() : null;

    private static string? Trimmed(JToken? token) => Text(token)?.Trim() is { Length: > 0 } s ? s : null;

    private static InvokeResponse Error(int status, string message) => new()
    {
        Status = 200,
        Body = new { statusCode = status, type = "application/vnd.microsoft.error", value = new { code = "HumanAuthorityDecision", message } }
    };
}
