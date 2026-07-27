using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Primary/fallback composite: tries Claude Opus 5 via <see cref="AnthropicConversationalService"/>
/// first; on any failure (unconfigured, transient error, non-2xx, empty content) transparently
/// retries the same turn through <see cref="GptResponsesFallbackService"/> (gpt-5.4-pro, Responses API).
/// The fallback is per-message — callers never see the failure, only which model ultimately answered
/// (logged, never surfaced to the user).
/// </summary>
public sealed class PrimaryOpusWithGptFallbackConversationalService : IConversationalAIService
{
    private readonly ILogger<PrimaryOpusWithGptFallbackConversationalService> _logger;
    private readonly AnthropicConversationalService _opus;
    private readonly GptResponsesFallbackService _fallback;

    public PrimaryOpusWithGptFallbackConversationalService(
        ILogger<PrimaryOpusWithGptFallbackConversationalService> logger,
        AnthropicConversationalService opus,
        GptResponsesFallbackService fallback)
    {
        _logger = logger;
        _opus = opus;
        _fallback = fallback;
    }

    public Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        CancellationToken cancellationToken = default)
        => GetResponseAsync(persona, userMessage, userName, $"ephemeral:{Guid.NewGuid():N}", cancellationToken);

    public async Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken = default)
    {
        var (success, text) = await _opus.TryGetOpusResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);
        if (success) return text;

        _logger.LogWarning("[{Persona}] Opus 5 unavailable — falling back to gpt-5.4-pro for this turn", persona.Name);
        return await _fallback.GetResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);
    }

    public async Task ResetConversationAsync(
        string conversationId, AgentPersona persona, CancellationToken cancellationToken = default)
    {
        await _opus.ResetConversationAsync(conversationId, persona, cancellationToken);
    }
}
