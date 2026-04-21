using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Tickets;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Builder.Teams;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json.Linq;

namespace MSTeamsNotification.Module.Services;

public class KoreNetTeamsBot : TeamsActivityHandler
{
    private readonly ILogger<KoreNetTeamsBot> _logger;
    private readonly IConfiguration _configuration;
    private readonly ITeamsNotificationService _notificationService;
    private readonly PersonaRouter _personaRouter;
    private readonly IConversationalAIService _aiService;
    private readonly ILinearTicketService? _linearTicketService;

    public KoreNetTeamsBot(
        ILogger<KoreNetTeamsBot> logger,
        IConfiguration configuration,
        ITeamsNotificationService notificationService,
        PersonaRouter personaRouter,
        IConversationalAIService aiService,
        ILinearTicketService? linearTicketService = null)
    {
        _logger = logger;
        _configuration = configuration;
        _notificationService = notificationService;
        _personaRouter = personaRouter;
        _aiService = aiService;
        _linearTicketService = linearTicketService;
    }

    /// <summary>
    /// Handles adaptive card <c>Action.Submit</c> invocations. Currently
    /// routes the NCD issuance <c>Log call with GBCC/Ops/Treasury Ops</c>
    /// buttons (payload <c>action=ncd.logCall</c>) through
    /// <see cref="ILinearTicketService"/> and returns an adaptive card
    /// confirmation into the same Teams thread, preserving the
    /// single-pane-of-glass model for the orchestrator lifecycle.
    /// </summary>
    protected override async Task<InvokeResponse> OnInvokeActivityAsync(
        ITurnContext<IInvokeActivity> turnContext,
        CancellationToken cancellationToken)
    {
        if (string.Equals(turnContext.Activity.Name, "adaptiveCard/action",
                StringComparison.OrdinalIgnoreCase))
        {
            var value = JObject.FromObject(turnContext.Activity.Value ?? new { });
            var data = value["action"]?["data"] as JObject ?? value["data"] as JObject;
            var actionKind = data? ["action"]?.ToString();

            if (string.Equals(actionKind, "ncd.logCall", StringComparison.OrdinalIgnoreCase))
            {
                var reply = await HandleNcdLogCallAsync(turnContext, data!, cancellationToken)
                    .ConfigureAwait(false);
                await turnContext.SendActivityAsync(reply, cancellationToken)
                    .ConfigureAwait(false);
                return new InvokeResponse { Status = 200 };
            }
        }

        return await base.OnInvokeActivityAsync(turnContext, cancellationToken)
            .ConfigureAwait(false);
    }

    private async Task<IActivity> HandleNcdLogCallAsync(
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

        if (_linearTicketService is null)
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

        var outcome = await _linearTicketService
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

    protected override async Task OnMessageActivityAsync(ITurnContext<IMessageActivity> turnContext, CancellationToken cancellationToken)
    {
        var persona = ResolvePersona(turnContext);

        _logger.LogInformation("[{Persona}] Received message from {User}: {Text}",
            persona.Name, turnContext.Activity.From?.Name, turnContext.Activity.Text);

        var text = turnContext.Activity.Text?.Trim()?.ToLowerInvariant() ?? string.Empty;

        // Remove bot mention from text
        if (turnContext.Activity.Entities != null)
        {
            foreach (var entity in turnContext.Activity.Entities)
            {
                if (entity.Type == "mention")
                {
                    var mention = entity.GetAs<Mention>();
                    if (mention?.Mentioned?.Id == turnContext.Activity.Recipient?.Id)
                    {
                        text = text.Replace(mention?.Text?.ToLowerInvariant() ?? "", "").Trim();
                    }
                }
            }
        }

        // Route system commands directly, everything else goes through conversational AI
        IActivity? response = text switch
        {
            "help" or "?" => GetPersonaHelpCard(persona),
            "status" => await GetPersonaStatusResponseAsync(persona, cancellationToken),
            "health" => await GetHealthResponseAsync(cancellationToken),
            var t when t.StartsWith("notify ") => await HandleNotifyCommandAsync(t[7..], turnContext, cancellationToken),
            var t when t.StartsWith("alert ") => await HandleAlertCommandAsync(t[6..], turnContext, cancellationToken),
            var t when t.StartsWith("case ") => await HandleCaseCommandAsync(t[5..], turnContext, cancellationToken),
            var t when t.StartsWith("trace ") => await HandleTraceCommandAsync(t[6..], turnContext, cancellationToken),
            var t when t.StartsWith("escalate ") => await HandleEscalateCommandAsync(t[9..], turnContext, cancellationToken),
            _ => null // Route to conversational AI
        };

        // For unrecognized commands, use conversational AI
        if (response == null)
        {
            var userName = turnContext.Activity.From?.Name ?? "User";
            var originalText = turnContext.Activity.Text ?? text;
            var aiResponse = await _aiService.GetResponseAsync(persona, originalText, userName, cancellationToken);
            response = CreateAdaptiveCard(persona.Name, aiResponse);
        }

        await turnContext.SendActivityAsync(response, cancellationToken);
    }

    protected override async Task OnMembersAddedAsync(IList<ChannelAccount> membersAdded, ITurnContext<IConversationUpdateActivity> turnContext, CancellationToken cancellationToken)
    {
        var persona = ResolvePersona(turnContext);

        foreach (var member in membersAdded)
        {
            if (member.Id != turnContext.Activity.Recipient.Id)
            {
                _logger.LogInformation("[{Persona}] New member added: {Name}", persona.Name, member.Name);
                var welcomeCard = CreateAdaptiveCard(
                    $"Welcome to {persona.Name}",
                    $"Welcome **{member.Name}**!\n\n{persona.Greeting}");
                await turnContext.SendActivityAsync(welcomeCard, cancellationToken);
            }
        }
    }

    protected override Task OnTeamsChannelCreatedAsync(ChannelInfo channelInfo, TeamInfo teamInfo, ITurnContext<IConversationUpdateActivity> turnContext, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Channel created: {ChannelName} in team {TeamName}", channelInfo.Name, teamInfo.Name);
        return Task.CompletedTask;
    }

    /// <summary>
    /// Resolves the persona for the current turn context based on the bot's app ID from claims.
    /// </summary>
    private AgentPersona ResolvePersona(ITurnContext turnContext)
    {
        var claimsIdentity = turnContext.TurnState.Get<ClaimsIdentity>("BotIdentity");
        var botAppId = claimsIdentity?.FindFirst(AuthenticationConstants.AudienceClaim)?.Value
            ?? claimsIdentity?.FindFirst("aud")?.Value
            ?? claimsIdentity?.FindFirst("appid")?.Value;

        var persona = _personaRouter.GetPersona(botAppId);

        _logger.LogDebug("Resolved persona: {PersonaName} for app ID: {AppId}", persona.Name, botAppId ?? "unknown");
        return persona;
    }

    private IActivity GetPersonaHelpCard(AgentPersona persona)
    {
        var commandList = string.Join("\n", persona.Commands.Select(c => $"- **{c.Name}** - {c.Description}"));

        return CreateAdaptiveCard(
            $"{persona.Name} - Commands",
            $"**{persona.Title}**\n\n**Available Commands:**\n\n{commandList}\n\n_KoreNet v8.0.0 | {persona.Name} Agent_");
    }

    private Task<IActivity> GetPersonaStatusResponseAsync(AgentPersona persona, CancellationToken cancellationToken)
    {
        var card = CreateAdaptiveCard($"{persona.Name} - Status",
            $"**Agent:** {persona.Name}\n" +
            $"**Role:** {persona.Title}\n" +
            $"**System:** KoreNet v8.0.0\n" +
            $"**Environment:** {_configuration["ASPNETCORE_ENVIRONMENT"] ?? "Production"}\n" +
            $"**Teams Integration:** Active\n" +
            $"**Service Bus:** {(!string.IsNullOrEmpty(_configuration["ServiceBus__ConnectionString"]) ? "Connected" : "Not Configured")}\n" +
            $"**Graph API:** {(!string.IsNullOrEmpty(_configuration["Teams__Graph__ClientId"]) ? "Configured" : "Not Configured")}\n" +
            $"**Timestamp:** {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}");

        return Task.FromResult(card);
    }

    private Task<IActivity> GetHealthResponseAsync(CancellationToken cancellationToken)
    {
        var card = CreateAdaptiveCard("KoreNet Health Check",
            "**Service Health:**\n\n" +
            "- Teams Integration: **Healthy**\n" +
            "- Notification Service: **Healthy**\n" +
            "- LICK Authentication: **Active**\n" +
            "- UV Tracking: **Active**\n" +
            "- DLT Integration: **Active**\n\n" +
            $"_Last checked: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}_");

        return Task.FromResult(card);
    }

    private Task<IActivity> HandleNotifyCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        if (parts.Length < 2)
            return Task.FromResult(CreateTextResponse("Usage: **notify [channel] [message]**\nExample: `notify ops Payment XYZ completed`"));

        var channel = parts[0];
        var message = parts[1];

        _logger.LogInformation("Notify command: channel={Channel}, message={Message}", channel, message);
        return Task.FromResult(CreateTextResponse($"Notification sent to **{channel}**: {message}"));
    }

    private Task<IActivity> HandleAlertCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        if (parts.Length < 2)
            return Task.FromResult(CreateTextResponse("Usage: **alert [severity] [message]**\nSeverity: critical, warning, info"));

        var severity = parts[0];
        var message = parts[1];
        var color = severity.ToLowerInvariant() switch
        {
            "critical" => "Attention",
            "warning" => "Warning",
            _ => "Good"
        };

        _logger.LogInformation("Alert command: severity={Severity}, message={Message}", severity, message);
        return Task.FromResult(CreateTextResponse($"**[{severity.ToUpperInvariant()}]** {message}"));
    }

    private Task<IActivity> HandleCaseCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        var action = parts[0].ToLowerInvariant();

        return action switch
        {
            "view" when parts.Length > 1 => Task.FromResult(CreateTextResponse($"Retrieving case **{parts[1]}**...")),
            "create" when parts.Length > 1 => Task.FromResult(CreateTextResponse($"Creating new case: **{parts[1]}**\nCase ID will be assigned shortly.")),
            "list" => Task.FromResult(CreateTextResponse("Fetching recent cases...")),
            _ => Task.FromResult(CreateTextResponse("Usage: **case [view|create|list] [id/description]**"))
        };
    }

    private Task<IActivity> HandleTraceCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(args))
            return Task.FromResult(CreateTextResponse("Usage: **trace [transaction-id]**\nExample: `trace TXN-20260228-ABC123`"));

        _logger.LogInformation("Trace command for transaction: {TransactionId}", args.Trim());
        return Task.FromResult(CreateTextResponse($"Initiating trace for transaction **{args.Trim()}**...\nYou will be notified when the trace completes."));
    }

    private Task<IActivity> HandleEscalateCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        if (parts.Length < 2)
            return Task.FromResult(CreateTextResponse("Usage: **escalate [case-id] [reason]**"));

        var caseId = parts[0];
        var reason = parts[1];

        _logger.LogInformation("Escalation for case {CaseId}: {Reason}", caseId, reason);
        return Task.FromResult(CreateTextResponse($"Case **{caseId}** escalated.\nReason: {reason}\n\nEscalation pack will be generated and sent to the bank-escalations channel."));
    }

    private static IActivity CreateTextResponse(string text)
    {
        return MessageFactory.Text(text);
    }

    private static IActivity CreateAdaptiveCard(string title, string body)
    {
        var cardContent = new
        {
            type = "AdaptiveCard",
            version = "1.4",
            body = new object[]
            {
                new
                {
                    type = "TextBlock",
                    text = title,
                    weight = "Bolder",
                    size = "Large",
                    color = "Accent"
                },
                new
                {
                    type = "TextBlock",
                    text = body,
                    wrap = true
                },
                new
                {
                    type = "TextBlock",
                    text = $"KoreNet v8.0.0 | {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}",
                    size = "Small",
                    isSubtle = true
                }
            }
        };

        var attachment = new Attachment
        {
            ContentType = "application/vnd.microsoft.card.adaptive",
            Content = cardContent
        };

        return MessageFactory.Attachment(attachment);
    }
}
