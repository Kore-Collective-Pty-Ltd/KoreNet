# Quick Start: Deploy Memory-Enhanced Bot

## What You're Getting

✅ **Full conversation memory** - Agents remember the entire thread  
✅ **No custom state management code** - In-memory solution ready to go  
✅ **Memory management commands** - Users can view stats and reset conversations  
✅ **Backward compatible** - Works with existing setup  

## Deploy in 5 Minutes

### Step 1: Update DI Registration

Find your service registration file (usually `Startup.cs`, `Program.cs`, or a DI extension method) and update:

```csharp
// Add these two lines
services.AddSingleton<IConversationMemoryService, ConversationMemoryService>();
services.AddSingleton<IConversationalAIService, ConversationalAIServiceWithMemory>();

// Replace your existing bot registration with:
services.AddTransient<IBot, KoreNetTeamsBotWithMemory>();
```

**Full example:**

```csharp
public class Startup
{
    public void ConfigureServices(IServiceCollection services)
    {
        // ... existing services ...

        // Teams Bot Registration
        services.AddSingleton<IBotFrameworkHttpAdapter, AdapterWithErrorHandler>();
        services.AddSingleton<PersonaRouter>();
        services.AddSingleton<ITeamsNotificationService, TeamsNotificationService>();
        
        // NEW: Add conversation memory service
        services.AddSingleton<IConversationMemoryService, ConversationMemoryService>();
        
        // NEW: Use memory-enabled AI service
        services.AddSingleton<IConversationalAIService, ConversationalAIServiceWithMemory>();
        
        // NEW: Use memory-enabled bot
        services.AddTransient<IBot, KoreNetTeamsBotWithMemory>();

        // ... rest of configuration ...
    }
}
```

### Step 2: Deploy & Test

#### Restart your bot service

```bash
dotnet run
# or if deployed to Azure
az webapp restart --name your-bot-app --resource-group your-rg
```

#### Test conversation memory

**Test 1: Basic Context Retention**
```
You: "Hi Benjii, I need to deploy a quantum payment gateway to production"
Benjii: "I'll help you deploy a quantum-secured payment gateway to production..."

You: "What encryption should we use?"
Benjii: "For the quantum payment gateway we're deploying, I recommend..."

You: "How long will the deployment take?"
Benjii: "The quantum gateway deployment to production we discussed typically takes..."
```

✅ Notice Benjii remembers "quantum payment gateway" and "production" context!

**Test 2: Memory Commands**
```
You: "memory stats"
Bot: Shows full conversation statistics

You: "reset"
Bot: "Conversation memory cleared"
```

### Step 3: Validate Memory Across Messages

```
You: "Hello King Kong, we need to scale our infrastructure for Black Friday"
King Kong: "I'll help you scale for Black Friday. What's your current capacity?"

You: "We're running 50 nodes"
King Kong: "With your current 50 nodes for the Black Friday event, I recommend..."

You: "What about database connections?"
King Kong: "For the Black Friday scaling with 50 nodes, database connections should be..."
```

✅ King Kong maintains full context throughout!

## Configuration Options

### Adjust Memory Limits (Optional)

In `ConversationMemoryService.cs`:

```csharp
private readonly int _maxMessagesPerThread = 50; // Increase if needed
private readonly TimeSpan _conversationTimeout = TimeSpan.FromHours(24); // Adjust timeout
```

### Enable Logging (Recommended)

In `appsettings.json`:

```json
{
  "Logging": {
    "LogLevel": {
      "MSTeamsNotification.Module.Services.ConversationMemoryService": "Information",
      "MSTeamsNotification.Module.Services.ConversationalAIServiceWithMemory": "Information",
      "MSTeamsNotification.Module.Services.KoreNetTeamsBotWithMemory": "Information"
    }
  }
}
```

## User Guide

Share this with your team:

### New Commands Available

**Memory Management:**
- `memory stats` - View conversation statistics
- `memory clear` or `reset` - Clear conversation memory
- `help` - See all available commands (updated to show memory info)

### How Memory Works

1. **Automatic Context Retention**  
   Every message and response is remembered throughout the conversation thread

2. **Per-Persona Memory**  
   Each agent persona maintains its own conversation history with you

3. **24-Hour Timeout**  
   Conversations automatically reset after 24 hours of inactivity

4. **Manual Reset**  
   Type `reset` anytime to clear memory and start fresh

### Example Workflows

**Complex Multi-Step Tasks:**
```
User: "Benjii, I need to deploy a new quantum-secured ledger"
Benjii: [Discusses requirements]

User: "What about high availability?"
Benjii: [References the quantum ledger deployment we're planning]

User: "And disaster recovery?"
Benjii: [References both previous topics in context]
```

**Technical Troubleshooting:**
```
User: "Sentinel, we have a security alert on node 47"
Sentinel: [Analyzes the alert]

User: "What's the impact?"
Sentinel: [References node 47 and the specific alert]

User: "Should we escalate?"
Sentinel: [Makes decision based on full conversation context]
```

## Troubleshooting

### Memory Not Working?

**Check 1: Service Registration**
```csharp
// Verify both services are registered
services.AddSingleton<IConversationMemoryService, ConversationMemoryService>();
services.AddSingleton<IConversationalAIService, ConversationalAIServiceWithMemory>();
```

**Check 2: Bot Type**
```csharp
// Ensure you're using the memory-enabled bot
services.AddTransient<IBot, KoreNetTeamsBotWithMemory>();
```

**Check 3: Logs**
Look for these log entries:
```
[Benjii] Sending message to Azure OpenAI with 5 messages in context
```
If you see `1 message` instead, memory isn't working.

### High Memory Usage?

The in-memory service stores conversation history in RAM. For production with many concurrent users:

1. **Reduce message limit:**
   ```csharp
   private readonly int _maxMessagesPerThread = 25; // Instead of 50
   ```

2. **Upgrade to persistent storage** (see MEMORY_IMPLEMENTATION_GUIDE.md)

3. **Or migrate to Copilot Studio** (see COPILOT_STUDIO_MIGRATION.md)

## Next Steps

### Production Deployment

**Option A: Keep In-Memory (Simple)**
- ✅ Works great for single-instance deployments
- ✅ No additional infrastructure needed
- ⚠️ Memory resets on app restart
- ⚠️ Doesn't scale across multiple instances

**Option B: Upgrade to Persistent Storage**
- ✅ Survives restarts
- ✅ Scales across multiple bot instances
- 📚 See [MEMORY_IMPLEMENTATION_GUIDE.md](./MEMORY_IMPLEMENTATION_GUIDE.md) - "Upgrade to Persistent Storage" section

**Option C: Migrate to Copilot Studio**
- ✅ Zero custom memory code
- ✅ Enterprise-grade persistence
- ✅ Built-in conversation management
- 📚 See [COPILOT_STUDIO_MIGRATION.md](./COPILOT_STUDIO_MIGRATION.md)

### Monitor Performance

Add Application Insights tracking:

```csharp
_logger.LogMetric("ConversationMemory.MessageCount", history.Count);
_logger.LogMetric("ConversationMemory.ThreadCount", _conversations.Count);
```

---

**That's it!** Your agents now have full conversation memory. 🎉

Questions? Check the full guides:
- [MEMORY_IMPLEMENTATION_GUIDE.md](./MEMORY_IMPLEMENTATION_GUIDE.md)
- [COPILOT_STUDIO_MIGRATION.md](./COPILOT_STUDIO_MIGRATION.md)
