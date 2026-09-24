using Common.Fabric.Tickets;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json.Linq;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Shared handler for the <c>ncd.logCall</c> adaptive-card invoke raised
/// by the cards built by <see cref="NcdIssuanceCardBuilder"/>.
///
/// Extracted into its own class so every IBot implementation the module
/// ships (<see cref="KoreNetTeamsBot"/>, <see cref="KoreNetTeamsBotWithMemory"/>,
/// etc.) routes the same way — the card's <c>Action.Execute</c> verb must
/// reach <see cref="CreateTicketAsync"/> whichever bot is registered as
/// the active <see cref="IBot"/> at runtime.
/// </summary>
public sealed class NcdCardInvokeHandler
{
    public const string InvokeName = "adaptiveCard/action";
    public const string ActionKind = "ncd.logCall";

    private readonly ILogger<NcdCardInvokeHandler> _logger;
    // Scope factory, not a direct ILinearTicketService reference, so we
    // don't capture a transient (HttpClient-backed) service inside this
    // singleton. Each TryHandleAsync call opens its own scope, resolves a
    // fresh ticket service, and disposes it — keeping HttpMessageHandler
    // rotation via IHttpClientFactory intact.
    private readonly IServiceScopeFactory _scopeFactory;

    // Best-effort Sentinel wiring: every recognised adaptive-card action is
    // mirrored to the sentinel-events Service Bus topic for audit. Nullable so
    // the handler still works in deployments/tests where it is not registered.
    private readonly SentinelCardAuditPublisher? _sentinelAudit;

    public NcdCardInvokeHandler(
        ILogger<NcdCardInvokeHandler> logger,
        IServiceScopeFactory scopeFactory,
        SentinelCardAuditPublisher? sentinelAudit = null)
    {
        _logger = logger;
        _scopeFactory = scopeFactory;
        _sentinelAudit = sentinelAudit;
    }

    /// <summary>
    /// Try to handle the current turn as an <c>ncd.logCall</c> adaptive card
    /// invoke. Returns <c>null</c> if the activity is not one we recognise,
    /// in which case the caller should delegate to the base handler.
    /// </summary>
    public async Task<InvokeResponse?> TryHandleAsync(
        ITurnContext<IInvokeActivity> turnContext,
        CancellationToken cancellationToken)
    {
        if (!string.Equals(turnContext.Activity.Name, InvokeName,
                StringComparison.OrdinalIgnoreCase))
        {
            return null;
        }

        var value = JObject.FromObject(turnContext.Activity.Value ?? new { });
        var data = value["action"]?["data"] as JObject ?? value["data"] as JObject;
        var actionKind = data?["action"]?.ToString();
        if (!string.Equals(actionKind, ActionKind, StringComparison.OrdinalIgnoreCase))
        {
            return null;
        }

        // Sentinel wiring: mirror the card action to sentinel-events before we
        // act on it. Best-effort — never blocks or fails the invoke.
        if (_sentinelAudit is not null)
        {
            var auditContext = new Dictionary<string, string?>
            {
                ["team"] = data!["team"]?.ToString(),
                ["recordId"] = data["recordId"]?.ToString(),
                ["mode"] = data["mode"]?.ToString(),
                ["evidencePath"] = data["evidencePath"]?.ToString(),
                ["conversationId"] = turnContext.Activity.Conversation?.Id,
                ["actorId"] = turnContext.Activity.From?.AadObjectId
                    ?? turnContext.Activity.From?.Id,
            };
            await _sentinelAudit.PublishCardActionAsync(
                ActionKind,
                data["correlationId"]?.ToString(),
                auditContext,
                cancellationToken).ConfigureAwait(false);
        }

        var reply = await CreateTicketAsync(turnContext, data!, cancellationToken)
            .ConfigureAwait(false);
        await turnContext.SendActivityAsync(reply, cancellationToken)
            .ConfigureAwait(false);
        return new InvokeResponse { Status = 200 };
    }

    private async Task<IActivity> CreateTicketAsync(
        ITurnContext<IInvokeActivity> turnContext,
        JObject data,
        CancellationToken cancellationToken)
    {
        var team = data["team"]?.ToString() ?? NcdIssuanceTeams.Ops;
        var correlationId = data["correlationId"]?.ToString() ?? "unknown";
        var recordId = data["recordId"]?.ToString() ?? "unknown";
        var mode = data["mode"]?.ToString() ?? "DRY_RUN";
        var evidencePath = data["evidencePath"]?.ToString() ?? string.Empty;
        var teamLabel = NcdIssuanceTeams.Label(team);

        await using var scope = _scopeFactory.CreateAsyncScope();
        var linearTicketService = scope.ServiceProvider
            .GetService<ILinearTicketService>();

        if (linearTicketService is null)
        {
            _logger.LogWarning(
                "ncd.logCall received for {Team} but ILinearTicketService is not registered",
                team);
            return CreateAdaptiveCard(
                $"Log call with {teamLabel} — skipped",
                "Linear ticket service is not configured in this deployment. "
                + $"Record `{recordId}` / correlation `{correlationId}` captured locally.");
        }

        var thread = ExtractTeamsThread(turnContext);
        var request = new LinearTicketRequest(
            Team: team,
            Title: $"NCD Issuance Call ({teamLabel}): {recordId} / {correlationId}",
            Description:
                $"**Record:** {recordId}\n**Correlation:** {correlationId}\n"
                + $"**Mode:** {mode}\n**Audience:** {teamLabel}\n"
                + $"**Evidence pack:** {evidencePath}\n\n"
                + "Logged from Teams via the korenet NCD adaptive card.",
            CorrelationId: correlationId,
            RecordId: recordId,
            EvidencePath: evidencePath,
            TeamsThread: thread,
            Labels: null);

        var outcome = await linearTicketService
            .CreateNcdIssuanceTicketAsync(request, cancellationToken)
            .ConfigureAwait(false);

        return outcome.Succeeded
            ? CreateAdaptiveCard(
                $"Log call with {teamLabel} — opened {outcome.IssueIdentifier}",
                $"[{outcome.IssueIdentifier}]({outcome.IssueUrl}) created for "
                + $"record `{recordId}`, correlation `{correlationId}`. "
                + "Updates from Linear will appear in this thread.")
            : CreateAdaptiveCard(
                $"Log call with {teamLabel} — failed",
                outcome.FailureReason ?? "Linear ticket creation failed.");
    }

    private static TeamsThreadReference? ExtractTeamsThread(ITurnContext turnContext)
    {
        var conversation = turnContext.Activity.Conversation;
        if (conversation is null || string.IsNullOrWhiteSpace(conversation.Id))
        {
            return null;
        }
        var channelData = turnContext.Activity.GetChannelData<TeamsChannelData>();
        var teamId = channelData?.Team?.Id ?? string.Empty;
        var channelId = channelData?.Channel?.Id ?? conversation.Id;
        var rootMessageId = turnContext.Activity.ReplyToId ?? conversation.Id;
        return new TeamsThreadReference(teamId, channelId, rootMessageId);
    }

    private static IMessageActivity CreateAdaptiveCard(string title, string body)
    {
        var card = new
        {
            type = "AdaptiveCard",
            version = "1.5",
            body = new object[]
            {
                new { type = "TextBlock", size = "Medium", weight = "Bolder", text = title },
                new { type = "TextBlock", text = body, wrap = true },
            },
        };
        var attachment = new Attachment
        {
            ContentType = "application/vnd.microsoft.card.adaptive",
            Content = card,
        };
        var message = MessageFactory.Attachment(attachment);
        return message;
    }
}
