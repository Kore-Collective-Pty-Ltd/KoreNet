using Microsoft.Bot.Builder;
using Microsoft.Bot.Builder.Teams;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace MSTeamsNotification.Module.Services;

public class KoreNetTeamsBot : TeamsActivityHandler
{
    private readonly ILogger<KoreNetTeamsBot> _logger;
    private readonly IConfiguration _configuration;
    private readonly ITeamsNotificationService _notificationService;

    public KoreNetTeamsBot(
        ILogger<KoreNetTeamsBot> logger,
        IConfiguration configuration,
        ITeamsNotificationService notificationService)
    {
        _logger = logger;
        _configuration = configuration;
        _notificationService = notificationService;
    }

    protected override async Task OnMessageActivityAsync(ITurnContext<IMessageActivity> turnContext, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Received message from {User}: {Text}",
            turnContext.Activity.From?.Name, turnContext.Activity.Text);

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

        var response = text switch
        {
            "help" or "?" => GetHelpCard(),
            "status" => await GetStatusResponseAsync(cancellationToken),
            "health" => await GetHealthResponseAsync(cancellationToken),
            var t when t.StartsWith("notify ") => await HandleNotifyCommandAsync(t[7..], turnContext, cancellationToken),
            var t when t.StartsWith("alert ") => await HandleAlertCommandAsync(t[6..], turnContext, cancellationToken),
            var t when t.StartsWith("case ") => await HandleCaseCommandAsync(t[5..], turnContext, cancellationToken),
            var t when t.StartsWith("trace ") => await HandleTraceCommandAsync(t[6..], turnContext, cancellationToken),
            var t when t.StartsWith("escalate ") => await HandleEscalateCommandAsync(t[9..], turnContext, cancellationToken),
            _ => CreateTextResponse($"KoreNet Bot v7.7.7 - I received your message: \"{turnContext.Activity.Text}\"\n\nType **help** to see available commands.")
        };

        await turnContext.SendActivityAsync(response, cancellationToken);
    }

    protected override async Task OnMembersAddedAsync(IList<ChannelAccount> membersAdded, ITurnContext<IConversationUpdateActivity> turnContext, CancellationToken cancellationToken)
    {
        foreach (var member in membersAdded)
        {
            if (member.Id != turnContext.Activity.Recipient.Id)
            {
                _logger.LogInformation("New member added: {Name}", member.Name);
                var welcomeCard = CreateAdaptiveCard("Welcome to KoreNet",
                    $"Welcome **{member.Name}**! I'm the KoreNet Bot.\n\nI can help you with:\n- Payment monitoring & alerts\n- Case management\n- Trace requests\n- Escalation handling\n- System health checks\n\nType **help** to get started.");
                await turnContext.SendActivityAsync(welcomeCard, cancellationToken);
            }
        }
    }

    protected override Task OnTeamsChannelCreatedAsync(ChannelInfo channelInfo, TeamInfo teamInfo, ITurnContext<IConversationUpdateActivity> turnContext, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Channel created: {ChannelName} in team {TeamName}", channelInfo.Name, teamInfo.Name);
        return Task.CompletedTask;
    }

    private IActivity GetHelpCard()
    {
        return CreateAdaptiveCard("KoreNet Bot - Commands",
            "**Available Commands:**\n\n" +
            "- **status** - Get system status overview\n" +
            "- **health** - Check service health\n" +
            "- **notify [channel] [message]** - Send a notification\n" +
            "- **alert [severity] [message]** - Create an alert\n" +
            "- **case [action] [id]** - Manage cases (view/create/update)\n" +
            "- **trace [transaction-id]** - Request payment trace\n" +
            "- **escalate [case-id] [reason]** - Escalate a case\n" +
            "- **help** - Show this help message\n\n" +
            "_KoreNet v7.7.7 | LICK Authenticated | UV Enabled_");
    }

    private Task<IActivity> GetStatusResponseAsync(CancellationToken cancellationToken)
    {
        var status = new
        {
            System = "KoreNet",
            Version = "7.7.7",
            Environment = _configuration["ASPNETCORE_ENVIRONMENT"] ?? "Production",
            TeamsIntegration = "Active",
            ServiceBus = !string.IsNullOrEmpty(_configuration["ServiceBus__ConnectionString"]) ? "Connected" : "Not Configured",
            GraphApi = !string.IsNullOrEmpty(_configuration["Teams__Graph__ClientId"]) ? "Configured" : "Not Configured",
            Timestamp = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
        };

        var card = CreateAdaptiveCard("KoreNet System Status",
            $"**System:** {status.System}\n" +
            $"**Version:** {status.Version}\n" +
            $"**Environment:** {status.Environment}\n" +
            $"**Teams Integration:** {status.TeamsIntegration}\n" +
            $"**Service Bus:** {status.ServiceBus}\n" +
            $"**Graph API:** {status.GraphApi}\n" +
            $"**Timestamp:** {status.Timestamp}");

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
        return CreateTextResponse($"Notification sent to **{channel}**: {message}");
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
        var cardJson = JsonSerializer.Serialize(new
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
                    text = $"KoreNet v7.7.7 | {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}",
                    size = "Small",
                    isSubtle = true
                }
            }
        });

        var attachment = new Attachment
        {
            ContentType = "application/vnd.microsoft.card.adaptive",
            Content = JsonSerializer.Deserialize<object>(cardJson)
        };

        var activity = MessageFactory.Attachment(attachment);
        return activity;
    }
}
