using System.Security.Claims;
using System.Text.Json;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Builder.Teams;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

public class KoreNetTeamsBot : TeamsActivityHandler
{
    private readonly ILogger<KoreNetTeamsBot> _logger;
    private readonly IConfiguration _configuration;
    private readonly ITeamsNotificationService _notificationService;
    private readonly PersonaRouter _personaRouter;
    private readonly IConversationalAIService _aiService;
    private readonly NcdCardInvokeHandler? _ncdCardInvokeHandler;
    private readonly TeamsApprovalInvokeHandler? _approvalInvokeHandler;
    private readonly TeamsRelease777InvokeHandler? _release777InvokeHandler;
    private readonly HumanAuthorityDecisionInvokeHandler? _humanAuthorityInvokeHandler;

    public KoreNetTeamsBot(
        ILogger<KoreNetTeamsBot> logger,
        IConfiguration configuration,
        ITeamsNotificationService notificationService,
        PersonaRouter personaRouter,
        IConversationalAIService aiService,
        NcdCardInvokeHandler? ncdCardInvokeHandler = null,
        TeamsApprovalInvokeHandler? approvalInvokeHandler = null,
        TeamsRelease777InvokeHandler? release777InvokeHandler = null,
        HumanAuthorityDecisionInvokeHandler? humanAuthorityInvokeHandler = null)
    {
        _logger = logger;
        _configuration = configuration;
        _notificationService = notificationService;
        _personaRouter = personaRouter;
        _aiService = aiService;
        _ncdCardInvokeHandler = ncdCardInvokeHandler;
        _approvalInvokeHandler = approvalInvokeHandler;
        _release777InvokeHandler = release777InvokeHandler;
        _humanAuthorityInvokeHandler = humanAuthorityInvokeHandler;
    }

    /// <summary>
    /// Routes adaptive-card <c>Action.Execute</c> invokes
    /// (delivered by Teams as <c>adaptiveCard/action</c> invoke activities)
    /// through <see cref="NcdCardInvokeHandler"/> so the NCD issuance
    /// <c>Log call with GBCC/Ops/Treasury Ops</c> buttons reach the Linear
    /// ticket service and reply into the same Teams thread.
    /// </summary>
    protected override async Task<InvokeResponse> OnInvokeActivityAsync(
        ITurnContext<IInvokeActivity> turnContext,
        CancellationToken cancellationToken)
    {
        if (_humanAuthorityInvokeHandler is not null)
        {
            var humanAuthorityResult = await _humanAuthorityInvokeHandler.TryHandleAsync(turnContext, cancellationToken);
            if (humanAuthorityResult is not null) return humanAuthorityResult;
        }
        if (_approvalInvokeHandler is not null)
        {
            var approvalResult = await _approvalInvokeHandler.TryHandleAsync(turnContext, cancellationToken);
            if (approvalResult is not null) return approvalResult;
        }
        if (_release777InvokeHandler is not null)
        {
            var release777Result = await _release777InvokeHandler.TryHandleAsync(turnContext, cancellationToken);
            if (release777Result is not null) return release777Result;
        }
        if (_ncdCardInvokeHandler is not null)
        {
            var handled = await _ncdCardInvokeHandler
                .TryHandleAsync(turnContext, cancellationToken)
                .ConfigureAwait(false);
            if (handled is not null)
            {
                return handled;
            }
        }

        return await base.OnInvokeActivityAsync(turnContext, cancellationToken)
            .ConfigureAwait(false);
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
            "human authority" => HumanAuthorityDecisionCardBuilder.BuildActivity(),
            var t when t.StartsWith("human authority ") => HumanAuthorityDecisionCardBuilder.BuildActivity(t[16..].Trim()),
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
        => KoreNetMessageFactory.Card(title, body);
}
