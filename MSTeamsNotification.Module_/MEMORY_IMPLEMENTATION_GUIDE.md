# KoreNet Agent Memory Implementation Guide

## Problem Statement

Current Teams bots struggle to remember more than 1-2 statements. Users need **full conversation memory** within threads for seamless interactions with all 16 agent personas.

## Solution Options

### ✅ Option 1: Enhanced Bot Framework (Quick - 2 hours)
Add conversation memory to your existing bot with minimal code changes.

### ✅ Option 2: Migrate to Copilot Studio (Recommended - 1 week for full migration)
Use Microsoft Copilot Studio's built-in memory management and low-code deployment.

---

## Option 1: Add Memory to Current Bot Framework

### Files Created

1. **ConversationMemoryService.cs** - In-memory conversation history tracking
2. **ConversationalAIServiceWithMemory.cs** - AI service with full context support

### Implementation Steps

#### Step 1: Register Services

Update your DI registration (probably in `Startup.cs` or `Program.cs`):

```csharp
// Add conversation memory service
services.AddSingleton<IConversationMemoryService, ConversationMemoryService>();

// Replace existing AI service with memory-enabled version
services.AddSingleton<IConversationalAIService, ConversationalAIServiceWithMemory>();
```

#### Step 2: Update Bot to Use Conversation ID

Modify `KoreNetTeamsBot.OnMessageActivityAsync`:

```csharp
protected override async Task OnMessageActivityAsync(ITurnContext<IMessageActivity> turnContext, CancellationToken cancellationToken)
{
    var persona = ResolvePersona(turnContext);
    
    // Extract conversation ID from Teams context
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

    // Handle clear conversation command
    if (text == "reset" || text == "clear" || text == "clear conversation")
    {
        if (_aiService is ConversationalAIServiceWithMemory memoryService)
        {
            await memoryService.ClearConversationAsync(conversationId);
            await turnContext.SendActivityAsync(
                CreateTextResponse($"✅ **{persona.Name}**: Conversation memory cleared successfully."),
                cancellationToken);
            return;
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
        _ => null // Route to conversational AI with memory
    };

    // For unrecognized commands, use conversational AI with full memory
    if (response == null)
    {
        var userName = turnContext.Activity.From?.Name ?? "User";
        var originalText = turnContext.Activity.Text ?? text;
        
        // Cast to memory-enabled service and call with conversation ID
        if (_aiService is ConversationalAIServiceWithMemory memoryService)
        {
            var aiResponse = await memoryService.GetResponseAsync(
                persona, originalText, userName, conversationId, cancellationToken);
            response = CreateAdaptiveCard(persona.Name, aiResponse);
        }
        else
        {
            // Fallback to legacy service
            var aiResponse = await _aiService.GetResponseAsync(persona, originalText, userName, cancellationToken);
            response = CreateAdaptiveCard(persona.Name, aiResponse);
        }
    }

    await turnContext.SendActivityAsync(response, cancellationToken);
}
```

#### Step 3: Add Memory Management Commands

Add these helper commands for users:

```csharp
private async Task<IActivity> HandleMemoryCommandAsync(string command, string conversationId, CancellationToken cancellationToken)
{
    if (_aiService is not ConversationalAIServiceWithMemory memoryService)
        return CreateTextResponse("Memory management not available.");

    return command.ToLowerInvariant() switch
    {
        "clear" or "reset" => await ClearMemoryAsync(conversationId, memoryService),
        "stats" or "info" => await GetMemoryStatsAsync(conversationId, memoryService),
        _ => CreateTextResponse("Unknown memory command. Try: **memory clear**, **memory stats**")
    };
}

private async Task<IActivity> ClearMemoryAsync(string conversationId, ConversationalAIServiceWithMemory memoryService)
{
    await memoryService.ClearConversationAsync(conversationId);
    return CreateTextResponse("✅ Conversation memory cleared successfully.");
}

private async Task<IActivity> GetMemoryStatsAsync(string conversationId, ConversationalAIServiceWithMemory memoryService)
{
    var metadata = await memoryService.GetConversationMetadataAsync(conversationId);
    var stats = $"""
        **Conversation Memory Stats**
        
        - **Thread ID:** {metadata.ConversationId}
        - **Active Personas:** {metadata.ThreadCount}
        - **Total Messages:** {metadata.TotalMessages}
        - **Started:** {metadata.CreatedAt:yyyy-MM-dd HH:mm:ss UTC}
        - **Last Activity:** {metadata.LastActivityAt:yyyy-MM-dd HH:mm:ss UTC}
        
        **Active Personas:** {string.Join(", ", metadata.Personas)}
        """;
    return CreateTextResponse(stats);
}
```

#### Step 4: Update Interface (if needed)

If `IConversationalAIService` doesn't have the method signature with `conversationId`, add it:

```csharp
public interface IConversationalAIService
{
    Task<string> GetResponseAsync(AgentPersona persona, string userMessage, string userName, CancellationToken cancellationToken = default);
    
    // New method for memory-enabled service
    Task<string> GetResponseAsync(AgentPersona persona, string userMessage, string userName, string conversationId, CancellationToken cancellationToken = default);
}
```

### Testing

1. **Start a conversation with any agent:**
   ```
   User: "Hi Benjii, I need to deploy a quantum payment gateway"
   Benjii: "I'll help you deploy a quantum-secured payment gateway..."
   ```

2. **Continue the conversation (agent remembers context):**
   ```
   User: "What encryption should we use?"
   Benjii: "For the quantum payment gateway we're deploying, I recommend..."
   
   User: "How long will it take?"
   Benjii: "The quantum gateway deployment we discussed will take approximately..."
   ```

3. **Test memory commands:**
   ```
   User: "memory stats"
   Bot: Shows conversation statistics
   
   User: "reset"
   Bot: "Conversation memory cleared"
   ```

### Upgrade to Persistent Storage (Optional)

The current implementation uses in-memory storage. For production with multiple bot instances, upgrade to Azure Cosmos DB or Azure Blob Storage:

```csharp
// Install: Microsoft.Bot.Builder.Azure.Blobs
services.AddSingleton<IStorage>(sp =>
{
    var config = sp.GetRequiredService<IConfiguration>();
    var connectionString = config["Storage:ConnectionString"];
    var containerName = config["Storage:ContainerName"] ?? "bot-state";
    return new BlobsStorage(connectionString, containerName);
});

// Then update ConversationMemoryService to use IStorage
public class PersistentConversationMemoryService : IConversationMemoryService
{
    private readonly IStorage _storage;
    
    // Implement using _storage.ReadAsync() and _storage.WriteAsync()
}
```

---

## Option 2: Migrate to Copilot Studio

See **[COPILOT_STUDIO_MIGRATION.md](./COPILOT_STUDIO_MIGRATION.md)** for full guide.

**Quick Summary:**
1. Create agents in Copilot Studio (one per persona)
2. Configure system prompts with your persona definitions
3. Connect to Azure OpenAI
4. Deploy to Teams
5. ✅ Memory works automatically

**Advantages:**
- ✅ Zero custom code for memory management
- ✅ Built-in conversation persistence
- ✅ Visual designer for agent workflows
- ✅ Enterprise-ready security and compliance
- ✅ Cross-conversation memory (user profiles)

**Considerations:**
- ❌ Cost: $200/agent/month or pay-per-use
- ❌ Learning curve for Copilot Studio
- ❌ May need to refactor some custom logic

---

## Comparison Matrix

| Feature | Bot Framework + Memory Service | Copilot Studio |
|---------|--------------------------------|----------------|
| **Conversation Memory** | ✅ Custom implementation | ✅ Built-in |
| **Deployment Time** | 2-4 hours | 1-2 weeks (16 agents) |
| **Cost (16 agents)** | ~$100/month | ~$1600-3200/month |
| **Customization** | ✅✅✅ Full control | ⚠️ Limited to Copilot Studio capabilities |
| **Maintenance** | Custom code updates | Microsoft-managed |
| **Multi-turn dialogues** | ✅ With memory service | ✅ Native |
| **Agent orchestration** | Custom routing | ✅ Built-in |
| **Enterprise features** | Via Azure services | ✅ Built-in |

---

## Recommended Approach

### Short Term (This Week)
✅ **Implement Option 1** - Add memory service to existing bot
- Quick wins with minimal code changes
- Validate that memory solves the problem
- Low cost and risk

### Long Term (Next Quarter)
🔄 **Evaluate Option 2** - Pilot Copilot Studio with 2-3 agents
- Create POC with Benjii, Sentinel, and King Kong
- Test user experience and adoption
- Compare costs and capabilities
- Make data-driven migration decision

### Hybrid Approach (Best of Both Worlds)
🎯 **Use Copilot Studio as orchestrator** + Keep custom logic
- Copilot Studio manages conversation memory and Teams integration
- Your KoreNet APIs power the actual capabilities
- Custom actions call your existing services
- Gradual migration path

---

## Need Help?

**Implementation Support:**
- Option 1: Ready to deploy - just update DI registration and bot code
- Option 2: See full migration guide in COPILOT_STUDIO_MIGRATION.md

**Architecture Questions:**
- In-memory vs persistent storage
- Single master agent vs 16 separate agents
- Hybrid deployment strategies

Let me know which path you want to take! 🚀
