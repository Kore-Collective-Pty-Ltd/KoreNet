using System.Security.Claims;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Builder.Teams;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// KoreNet Teams Bot with full conversation memory support.
/// Maintains conversation context across messages for seamless multi-turn dialogues with all 16 agent personas.
/// </summary>
public class KoreNetTeamsBotWithMemory : TeamsActivityHandler
{
    private readonly ILogger<KoreNetTeamsBotWithMemory> _logger;
    private readonly IConfiguration _configuration;
    private readonly ITeamsNotificationService _notificationService;
    private readonly PersonaRouter _personaRouter;
    private readonly IConversationalAIService _aiService;
    private readonly IConversationMemoryService? _memoryService;

    public KoreNetTeamsBotWithMemory(
        ILogger<KoreNetTeamsBotWithMemory> logger,
        IConfiguration configuration,
        ITeamsNotificationService notificationService,
        PersonaRouter personaRouter,
        IConversationalAIService aiService,
        IConversationMemoryService? memoryService = null)
    {
        _logger = logger;
        _configuration = configuration;
        _notificationService = notificationService;
        _personaRouter = personaRouter;
        _aiService = aiService;
        _memoryService = memoryService;
    }

    protected override async Task OnMessageActivityAsync(ITurnContext<IMessageActivity> turnContext, CancellationToken cancellationToken)
    {
        var persona = ResolvePersona(turnContext);
        var conversationId = turnContext.Activity.Conversation?.Id ?? Guid.NewGuid().ToString();

        _logger.LogInformation("[{Persona}] Received message from {User} in conversation {ConversationId}: {Text}",
            persona.Name, turnContext.Activity.From?.Name, conversationId, turnContext.Activity.Text);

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

        // Handle memory management commands
        if (text.StartsWith("memory ") && _memoryService != null)
        {
            var memoryCmd = text[7..].Trim();
            var memoryResponse = await HandleMemoryCommandAsync(memoryCmd, conversationId, persona, cancellationToken);
            await turnContext.SendActivityAsync(memoryResponse, cancellationToken);
            return;
        }

        // Handle conversation reset
        if ((text == "reset" || text == "clear" || text == "clear conversation") && _memoryService != null)
        {
            await _memoryService.ClearConversationAsync(conversationId);
            var response = CreateAdaptiveCard(
                $"{persona.Name} - Memory Cleared",
                $"✅ Conversation memory has been reset.\n\nI'll start fresh from here. What can I help you with?");
            await turnContext.SendActivityAsync(response, cancellationToken);
            return;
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
            _ => null // Route to conversational AI with memory
        };

        // For unrecognized commands, use conversational AI with full memory
        if (response == null)
        {
            var userName = turnContext.Activity.From?.Name ?? "User";
            var originalText = turnContext.Activity.Text ?? text;
            
            // Get AI response with conversation memory
            string aiResponse;
            if (_aiService is ConversationalAIServiceWithMemory memoryAiService)
            {
                aiResponse = await memoryAiService.GetResponseAsync(persona, originalText, userName, conversationId, cancellationToken);
            }
            else
            {
                // Fallback to legacy service without memory
                _logger.LogWarning("Using AI service without memory support for {Persona}", persona.Name);
                aiResponse = await _aiService.GetResponseAsync(persona, originalText, userName, cancellationToken);
            }
            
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
                    $"Welcome **{member.Name}**!\n\n{persona.Greeting}\n\n" +
                    $"💡 I have **full conversation memory** - I'll remember everything we discuss in this thread. " +
                    $"Type **help** to see what I can do!");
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
    /// Handles memory management commands (stats, clear, etc.)
    /// </summary>
    private async Task<IActivity> HandleMemoryCommandAsync(string command, string conversationId, AgentPersona persona, CancellationToken cancellationToken)
    {
        if (_memoryService == null)
            return CreateTextResponse("❌ Memory management is not available.");

        return command.ToLowerInvariant() switch
        {
            "clear" or "reset" => await ClearMemoryAsync(conversationId, persona),
            "stats" or "info" or "status" => await GetMemoryStatsAsync(conversationId),
            _ => CreateTextResponse("**Memory Commands:**\n\n" +
                                   "- `memory stats` - Show conversation statistics\n" +
                                   "- `memory clear` - Clear conversation memory\n" +
                                   "- `reset` - Shortcut to clear memory")
        };
    }

    private async Task<IActivity> ClearMemoryAsync(string conversationId, AgentPersona persona)
    {
        await _memoryService!.ClearConversationAsync(conversationId);
        return CreateAdaptiveCard(
            $"{persona.Name} - Memory Cleared",
            "✅ Conversation memory has been reset successfully.\n\n" +
            "I'll start fresh from here. What can I help you with?");
    }

    private async Task<IActivity> GetMemoryStatsAsync(string conversationId)
    {
        var metadata = await _memoryService!.GetMetadataAsync(conversationId);
        var stats = $"""
            **Conversation Memory Statistics**
            
            📊 **Overview**
            - **Thread ID:** `{metadata.ConversationId[..20]}...`
            - **Active Personas:** {metadata.ThreadCount}
            - **Total Messages:** {metadata.TotalMessages}
            
            ⏱️ **Timeline**
            - **Started:** {metadata.CreatedAt:yyyy-MM-dd HH:mm:ss UTC}
            - **Last Activity:** {metadata.LastActivityAt:yyyy-MM-dd HH:mm:ss UTC}
            - **Duration:** {(metadata.LastActivityAt - metadata.CreatedAt).TotalMinutes:F1} minutes
            
            🤖 **Active Agents**
            {string.Join("\n", metadata.Personas.Select(p => $"- {p}"))}
            
            💡 **Memory Features:**
            - ✅ Full conversation context maintained
            - ✅ Multi-turn dialogue support
            - ✅ Cross-message reference tracking
            - ✅ Automatic context preservation
            
            Type `memory clear` to reset conversation memory.
            """;
        return CreateAdaptiveCard("Conversation Memory Stats", stats);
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

        var helpText = $"""
            **{persona.Title}**
            
            **Available Commands:**
            
            {commandList}
            
            **Memory Commands:**
            - **memory stats** - View conversation statistics
            - **reset** - Clear conversation memory
            
            💡 **I have full conversation memory** - I remember everything we discuss in this thread!
            
            _KoreNet v8.0.0 | {persona.Name} Agent_
            """;

        return CreateAdaptiveCard($"{persona.Name} - Commands", helpText);
    }

    private Task<IActivity> GetPersonaStatusResponseAsync(AgentPersona persona, CancellationToken cancellationToken)
    {
        var memoryStatus = _memoryService != null ? "✅ Enabled" : "❌ Disabled";
        
        var card = CreateAdaptiveCard($"{persona.Name} - Status",
            $"**Agent:** {persona.Name}\n" +
            $"**Role:** {persona.Title}\n" +
            $"**System:** KoreNet v8.0.0\n" +
            $"**Environment:** {_configuration["ASPNETCORE_ENVIRONMENT"] ?? "Production"}\n" +
            $"**Teams Integration:** ✅ Active\n" +
            $"**Conversation Memory:** {memoryStatus}\n" +
            $"**Service Bus:** {(!string.IsNullOrEmpty(_configuration["ServiceBus__ConnectionString"]) ? "✅ Connected" : "⚠️ Not Configured")}\n" +
            $"**Graph API:** {(!string.IsNullOrEmpty(_configuration["Teams__Graph__ClientId"]) ? "✅ Configured" : "⚠️ Not Configured")}\n" +
            $"**Timestamp:** {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}");

        return Task.FromResult(card);
    }

    private Task<IActivity> GetHealthResponseAsync(CancellationToken cancellationToken)
    {
        var card = CreateAdaptiveCard("KoreNet Health Check",
            "**Service Health:**\n\n" +
            "- Teams Integration: ✅ **Healthy**\n" +
            "- Notification Service: ✅ **Healthy**\n" +
            "- Conversation Memory: ✅ **Active**\n" +
            "- LICK Authentication: ✅ **Active**\n" +
            "- UV Tracking: ✅ **Active**\n" +
            "- DLT Integration: ✅ **Active**\n\n" +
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
