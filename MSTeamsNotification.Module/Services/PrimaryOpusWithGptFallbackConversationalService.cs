using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Primary/fallback composite: tries Claude Opus 5 via <see cref="AnthropicConversationalService"/>
/// first; on any failure (unconfigured, auth, transient, non-2xx, empty content) transparently
/// retries the same turn through <see cref="GptResponsesFallbackService"/> (gpt-5.4-pro, Responses API).
/// The fallback is per-message — the user never sees the primary failure, only the answer.
///
/// Every primary failure is published to the KoreNet EventBus via
/// <see cref="IConversationalModelErrorPublisher"/> (doctrine: no silent errors). A turn where BOTH
/// models fail is published as CRITICAL. Each turn carries a UUID v4 correlationId, with the
/// conversationId-derived causationId, so a Teams thread can be traced end to end.
/// </summary>
public sealed class PrimaryOpusWithGptFallbackConversationalService : IConversationalAIService
{
    private readonly ILogger<PrimaryOpusWithGptFallbackConversationalService> _logger;
    private readonly AnthropicConversationalService _opus;
    private readonly GptResponsesFallbackService _fallback;
    private readonly IConversationalModelErrorPublisher _errorPublisher;

    public PrimaryOpusWithGptFallbackConversationalService(
        ILogger<PrimaryOpusWithGptFallbackConversationalService> logger,
        AnthropicConversationalService opus,
        GptResponsesFallbackService fallback,
        IConversationalModelErrorPublisher errorPublisher)
    {
        _logger = logger;
        _opus = opus;
        _fallback = fallback;
        _errorPublisher = errorPublisher;
    }

    public Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        CancellationToken cancellationToken = default)
        => GetResponseAsync(persona, userMessage, userName, $"ephemeral:{Guid.NewGuid():N}", cancellationToken);

    public async Task<string> GetResponseAsync(
        AgentPersona persona, string userMessage, string userName,
        string conversationId, CancellationToken cancellationToken = default)
    {
        var correlationId = Guid.NewGuid().ToString();

        var (opusOk, opusText, opusFailure) =
            await _opus.TryGetOpusResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);

        if (opusOk)
        {
            _logger.LogInformation(
                "[{Persona}] answered by primary (Opus 5) | correlationId={CorrelationId}",
                persona.Name, correlationId);
            return opusText;
        }

        _logger.LogWarning(
            "[{Persona}] Opus 5 unavailable ({Category}) — falling back to gpt-5.4-pro | correlationId={CorrelationId}",
            persona.Name, opusFailure?.Category, correlationId);

        var (fallbackOk, fallbackText, fallbackFailure) =
            await _fallback.TryGetFallbackResponseAsync(persona, userMessage, userName, conversationId, cancellationToken);

        // Primary failed: always an EventBus event. Severity depends on whether the fallback covered it.
        if (opusFailure is not null)
        {
            await _errorPublisher.PublishModelFailureAsync(
                persona.Name, opusFailure, correlationId, CausationId(conversationId),
                fallbackSucceeded: fallbackOk, cancellationToken);
        }

        if (fallbackOk)
        {
            _logger.LogInformation(
                "[{Persona}] answered by fallback (gpt-5.4-pro) | correlationId={CorrelationId}",
                persona.Name, correlationId);
            return fallbackText;
        }

        // Both models failed — the user gets no model answer. Publish CRITICAL for the fallback too.
        if (fallbackFailure is not null)
        {
            await _errorPublisher.PublishModelFailureAsync(
                persona.Name, fallbackFailure, correlationId, CausationId(conversationId),
                fallbackSucceeded: false, cancellationToken);
        }

        _logger.LogError(
            "[{Persona}] BOTH models failed (primary={PrimaryCategory}, fallback={FallbackCategory}) | correlationId={CorrelationId}",
            persona.Name, opusFailure?.Category, fallbackFailure?.Category, correlationId);

        return BuildAllModelsUnavailableMessage(persona);
    }

    /// <summary>
    /// Clears the shared Redis-backed history. Both underlying services use the same
    /// <see cref="IConversationMemoryService"/> and conversation key, so one reset covers both;
    /// each is invoked explicitly so neither can drift to its own store unnoticed.
    /// </summary>
    public async Task ResetConversationAsync(
        string conversationId, AgentPersona persona, CancellationToken cancellationToken = default)
    {
        await _opus.ResetConversationAsync(conversationId, persona, cancellationToken);
        await _fallback.ResetConversationAsync(conversationId, persona, cancellationToken);
    }

    // Stable per-thread causation id so every turn in one Teams conversation correlates.
    private static string CausationId(string conversationId) => $"teams-conversation:{conversationId}";

    private static string BuildAllModelsUnavailableMessage(AgentPersona persona) =>
        $"**{persona.Name}** could not reach either the primary or fallback model. " +
        "The failure has been logged and routed to KoreNet Ops. Please try again shortly.";
}
