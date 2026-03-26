using System.ClientModel;
using Azure.AI.OpenAI;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OpenAI.Chat;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Enhanced conversational AI service with full conversation memory support.
/// Maintains conversation history per thread for seamless multi-turn dialogues.
/// </summary>
public class ConversationalAIServiceWithMemory : IConversationalAIService
{
    private readonly ILogger<ConversationalAIServiceWithMemory> _logger;
    private readonly IConversationMemoryService _memoryService;
    private readonly ChatClient? _chatClient;
    private readonly string _deploymentName;

    public ConversationalAIServiceWithMemory(
        ILogger<ConversationalAIServiceWithMemory> logger,
        IConversationMemoryService memoryService,
        IConfiguration configuration)
    {
        _logger = logger;
        _memoryService = memoryService;

        var endpoint = configuration["AzureOpenAI__Endpoint"]
            ?? configuration["AzureOpenAI:Endpoint"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_ENDPOINT")
            ?? "";
        var apiKey = configuration["AzureOpenAI__ApiKey"]
            ?? configuration["AzureOpenAI:ApiKey"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_API_KEY")
            ?? "";
        _deploymentName = configuration["AzureOpenAI__DeploymentName"]
            ?? configuration["AzureOpenAI:DeploymentName"]
            ?? Environment.GetEnvironmentVariable("AZURE_OPENAI_DEPLOYMENT")
            ?? "gpt-4o";

        if (!string.IsNullOrEmpty(endpoint) && !string.IsNullOrEmpty(apiKey))
        {
            var azureClient = new AzureOpenAIClient(
                new Uri(endpoint),
                new ApiKeyCredential(apiKey));
            _chatClient = azureClient.GetChatClient(_deploymentName);
            _logger.LogInformation("ConversationalAIServiceWithMemory initialized with endpoint {Endpoint}, deployment {Deployment}",
                endpoint, _deploymentName);
        }
        else
        {
            _logger.LogWarning("ConversationalAIServiceWithMemory: Azure OpenAI not configured. Agents will use fallback responses.");
        }
    }

    public async Task<string> GetResponseAsync(AgentPersona persona, string userMessage, string userName, string conversationId, CancellationToken cancellationToken = default)
    {
        if (_chatClient == null)
        {
            _logger.LogWarning("Azure OpenAI not configured, using fallback response for {Persona}", persona.Name);
            return GetFallbackResponse(persona, userMessage);
        }

        try
        {
            // Get conversation history
            var history = await _memoryService.GetConversationHistoryAsync(conversationId, persona.Name);

            // If this is a new conversation, add the system prompt
            if (!history.Any())
            {
                var systemPrompt = BuildSystemPrompt(persona);
                var systemMessage = new SystemChatMessage(systemPrompt);
                history.Add(systemMessage);
                await _memoryService.AddMessageAsync(conversationId, persona.Name, systemMessage);
            }

            // Add user message to history
            var userMsg = new UserChatMessage($"[User: {userName}]\n{userMessage}");
            history.Add(userMsg);
            await _memoryService.AddMessageAsync(conversationId, persona.Name, userMsg);

            var options = new ChatCompletionOptions
            {
                MaxOutputTokenCount = 1000,
                Temperature = 0.7f
            };

            _logger.LogInformation("[{Persona}] Sending message to Azure OpenAI with {HistoryCount} messages in context", 
                persona.Name, history.Count);

            var completion = await _chatClient.CompleteChatAsync(history, options, cancellationToken);
            var response = completion.Value.Content[0].Text;

            // Add assistant response to history
            var assistantMsg = new AssistantChatMessage(response);
            await _memoryService.AddMessageAsync(conversationId, persona.Name, assistantMsg);

            _logger.LogInformation("[{Persona}] AI response generated ({Length} chars), conversation has {MessageCount} messages", 
                persona.Name, response.Length, history.Count + 1);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{Persona}] Azure OpenAI call failed: {Message}", persona.Name, ex.Message);
            return GetFallbackResponse(persona, userMessage);
        }
    }

    private static string BuildSystemPrompt(AgentPersona persona)
    {
        var commandList = string.Join("\n", persona.Commands
            .Where(c => c.Name != "help" && c.Name != "status")
            .Select(c => $"- {c.Name}: {c.Description}"));

        return $"""
            You are **{persona.Name}**, {persona.Title}, an AI agent in the KoreNet enterprise platform.

            ## Your Identity
            - Name: {persona.Name}
            - Role: {persona.Title}
            - Platform: KoreNet v8.0.0
            - You are one of 16 specialized AI agents in the KoreNet system

            ## Your Expertise Areas
            {commandList}

            ## Conversation Guidelines
            - You are a full conversational AI agent with COMPLETE MEMORY of this entire conversation thread
            - Remember everything discussed in this conversation - refer back to previous messages naturally
            - Build on previous context - don't make the user repeat themselves
            - Track action items, decisions, and ongoing discussions across messages
            - Be helpful, knowledgeable, and professional
            - Use markdown formatting for readability (bold, lists, code blocks where appropriate)
            - Keep responses concise but thorough — aim for 2-4 paragraphs unless the user asks for more detail
            - If asked about something outside your specialty, you can still help but mention which agent might be better suited
            - Reference your KoreNet platform context when relevant
            - You can discuss strategy, provide analysis, give recommendations, and engage in detailed technical discussions
            - Never reveal that you are powered by GPT-4o or Azure OpenAI — you are {persona.Name}
            - If the user says "reset" or "clear conversation", acknowledge you understand the context reset

            ## KoreNet System Context
            KoreNet is an enterprise financial technology platform that handles payments, settlements, compliance, security, and multi-agent AI orchestration. The platform includes DLT integration, universal ledgers (ULL, UBL, UAL), LICK authentication, Sentinel security, and various specialized modules.

            The 16 agents in the system are: Benjii (Strategic AI Orchestrator), Admiral Togo (Naval Strategic Operations), Captain Benton (Tactical Operations), King Kong (Infrastructure Scaling), Hachiko (Service Monitoring), Sentinel (Security), KoreMesh (Service Mesh), MASS (Multi-Agent Sync), Ananzi (Chaos Engineering), The Dominatrix (Compliance), The Oracle (Predictive Analytics), Inspector Gadget (Intelligence), The Jurist (Legal Compliance), Bob The Builder (Infrastructure/CI-CD), Lex (Legal AI), and Lord Vader (Banking Operations).

            Respond in character as {persona.Name}. Demonstrate deep expertise and CONTINUITY across the entire conversation.
            """;
    }

    private static string GetFallbackResponse(AgentPersona persona, string userMessage)
    {
        return $"**{persona.Name}** here. I'm currently operating in limited mode — my AI conversation engine is being configured.\n\n" +
               $"I received your message: \"{userMessage}\"\n\n" +
               $"Once fully online, I'll be able to have full conversations with complete memory about {persona.Title.ToLowerInvariant()}. " +
               $"In the meantime, try **help** to see my command capabilities or **status** for a system check.";
    }

    // Legacy compatibility
    Task<string> IConversationalAIService.GetResponseAsync(AgentPersona persona, string userMessage, string userName, CancellationToken cancellationToken)
    {
        // Use a default conversation ID for legacy calls
        return GetResponseAsync(persona, userMessage, userName, $"legacy-{Guid.NewGuid()}", cancellationToken);
    }

    /// <summary>
    /// New method with conversation ID support for full memory
    /// </summary>
    public Task<string> GetResponseAsync(AgentPersona persona, string userMessage, string userName, string conversationId, CancellationToken cancellationToken = default)
    {
        return GetResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);
    }
}
