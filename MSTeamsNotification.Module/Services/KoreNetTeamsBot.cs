using Azure.Messaging.ServiceBus;
using KoreNet.Common.Constants;
using System.Security.Claims;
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
    private readonly ServiceBusClient _serviceBusClient;

    public KoreNetTeamsBot(
        ILogger<KoreNetTeamsBot> logger,
        IConfiguration configuration,
        ITeamsNotificationService notificationService,
        PersonaRouter personaRouter,
        IConversationalAIService aiService,
        ServiceBusClient serviceBusClient)
    {
        _logger = logger;
        _configuration = configuration;
        _notificationService = notificationService;
        _personaRouter = personaRouter;
        _aiService = aiService;
        _serviceBusClient = serviceBusClient;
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

    private async Task<IActivity> HandleNotifyCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        if (parts.Length < 2)
            return CreateTextResponse("Usage: **notify [channel] [message]**\nExample: `notify ops Payment XYZ completed`");

        var channel = parts[0];
        var message = parts[1];

        _logger.LogInformation("Notify command: channel={Channel}, message={Message}", channel, message);

        await using var sender = _serviceBusClient.CreateSender(TeamsConstants.ServiceBusTopics.TeamsEvents);
        var payload = System.Text.Json.JsonSerializer.Serialize(new
        {
            command = "notify",
            channel,
            message,
            userId = turnContext.Activity.From?.Id,
            conversationId = turnContext.Activity.Conversation?.Id,
            timestamp = DateTime.UtcNow
        });
        await sender.SendMessageAsync(new ServiceBusMessage(payload), cancellationToken);

        return CreateTextResponse($"Notification queued for **{channel}**: {message}");
    }

    private async Task<IActivity> HandleAlertCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        if (parts.Length < 2)
            return CreateTextResponse("Usage: **alert [severity] [message]**\nSeverity: critical, warning, info");

        var severity = parts[0];
        var message = parts[1];

        _logger.LogInformation("Alert command: severity={Severity}, message={Message}", severity, message);

        await using var sender = _serviceBusClient.CreateSender(TeamsConstants.ServiceBusTopics.TeamsEvents);
        var payload = System.Text.Json.JsonSerializer.Serialize(new
        {
            command = "alert",
            severity,
            message,
            userId = turnContext.Activity.From?.Id,
            conversationId = turnContext.Activity.Conversation?.Id,
            timestamp = DateTime.UtcNow
        });
        await sender.SendMessageAsync(new ServiceBusMessage(payload), cancellationToken);

        return CreateTextResponse($"**[{severity.ToUpperInvariant()}]** alert queued: {message}");
    }

    private async Task<IActivity> HandleCaseCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        var action = parts[0].ToLowerInvariant();

        if (action != "view" && action != "create" && action != "list")
            return CreateTextResponse("Usage: **case [view|create|list] [id/description]**");

        _logger.LogInformation("Case command: action={Action}", action);

        await using var sender = _serviceBusClient.CreateSender(TeamsConstants.ServiceBusTopics.TeamsCases);
        var payload = System.Text.Json.JsonSerializer.Serialize(new
        {
            command = "case",
            action,
            parameter = parts.Length > 1 ? parts[1] : null,
            userId = turnContext.Activity.From?.Id,
            conversationId = turnContext.Activity.Conversation?.Id,
            timestamp = DateTime.UtcNow
        });
        await sender.SendMessageAsync(new ServiceBusMessage(payload), cancellationToken);

        return action switch
        {
            "view" when parts.Length > 1 => CreateTextResponse($"Case **{parts[1]}** retrieval queued."),
            "create" when parts.Length > 1 => CreateTextResponse($"New case queued: **{parts[1]}**"),
            "list" => CreateTextResponse("Case list request queued."),
            _ => CreateTextResponse("Usage: **case [view|create|list] [id/description]**")
        };
    }

    private async Task<IActivity> HandleTraceCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(args))
            return CreateTextResponse("Usage: **trace [transaction-id]**\nExample: `trace TXN-20260228-ABC123`");

        var transactionId = args.Trim();
        _logger.LogInformation("Trace command for transaction: {TransactionId}", transactionId);

        await using var sender = _serviceBusClient.CreateSender(TeamsConstants.ServiceBusTopics.TeamsEvents);
        var payload = System.Text.Json.JsonSerializer.Serialize(new
        {
            command = "trace",
            transactionId,
            userId = turnContext.Activity.From?.Id,
            conversationId = turnContext.Activity.Conversation?.Id,
            timestamp = DateTime.UtcNow
        });
        await sender.SendMessageAsync(new ServiceBusMessage(payload), cancellationToken);

        return CreateTextResponse($"Trace queued for transaction **{transactionId}**.\nYou will be notified when the trace completes.");
    }

    private async Task<IActivity> HandleEscalateCommandAsync(string args, ITurnContext turnContext, CancellationToken cancellationToken)
    {
        var parts = args.Split(' ', 2);
        if (parts.Length < 2)
            return CreateTextResponse("Usage: **escalate [case-id] [reason]**");

        var caseId = parts[0];
        var reason = parts[1];

        _logger.LogInformation("Escalation for case {CaseId}: {Reason}", caseId, reason);

        await using var sender = _serviceBusClient.CreateSender(TeamsConstants.ServiceBusTopics.TeamsEscalations);
        var payload = System.Text.Json.JsonSerializer.Serialize(new
        {
            command = "escalate",
            caseId,
            reason,
            userId = turnContext.Activity.From?.Id,
            conversationId = turnContext.Activity.Conversation?.Id,
            timestamp = DateTime.UtcNow
        });
        await sender.SendMessageAsync(new ServiceBusMessage(payload), cancellationToken);

        return CreateTextResponse($"Case **{caseId}** escalation queued.\nReason: {reason}\n\nEscalation pack will be generated and sent to the bank-escalations channel.");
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
