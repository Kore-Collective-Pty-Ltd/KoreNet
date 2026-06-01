using System.Text.Json;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using SovereignEnvelope.Models;
using SovereignEnvelope.Validation;

namespace SovereignEnvelope.Middleware;

/// <summary>
/// ASP.NET Core middleware that enforces SovereignEnvelope presence and validity on all
/// financially material routes. Fail-closed: invalid or missing envelope returns 400/403.
/// The parsed envelope is stored in <see cref="HttpContext.Items"/> under
/// <see cref="EnvelopeHttpContextKeys.Envelope"/> for downstream handlers.
/// </summary>
public sealed class SovereignEnvelopeMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<SovereignEnvelopeMiddleware> _logger;
    private readonly SovereignEnvelopeOptions _options;

    public SovereignEnvelopeMiddleware(
        RequestDelegate next,
        ILogger<SovereignEnvelopeMiddleware> logger,
        SovereignEnvelopeOptions options)
    {
        _next = next;
        _logger = logger;
        _options = options;
    }

    public async Task InvokeAsync(HttpContext context)
    {
        var path = context.Request.Path.Value ?? string.Empty;

        // Skip health and metrics endpoints — they are not financially material.
        if (IsExempt(path))
        {
            await _next(context);
            return;
        }

        SovereignEnvelopeModel? envelope = null;
        var headerValue = context.Request.Headers["X-Sovereign-Envelope"].FirstOrDefault();

        if (!string.IsNullOrWhiteSpace(headerValue))
        {
            try
            {
                envelope = JsonSerializer.Deserialize<SovereignEnvelopeModel>(headerValue);
            }
            catch (JsonException ex)
            {
                _logger.LogWarning(ex, "Failed to deserialise X-Sovereign-Envelope header.");
            }
        }

        var requireSig = _options.RequireSignaturesOnPaths.Any(p => path.StartsWith(p, StringComparison.OrdinalIgnoreCase));
        var result = EnvelopeValidator.Validate(envelope, requireSignatures: requireSig);

        if (!result.IsValid)
        {
            _logger.LogWarning(
                "SovereignEnvelope validation failed: {Code} — {Message} — Path={Path}",
                result.ErrorCode, result.ErrorMessage, path);

            context.Response.StatusCode = result.ErrorCode == "ENVELOPE_MISSING" ? 400 : 403;
            context.Response.ContentType = "application/json";
            await context.Response.WriteAsync(JsonSerializer.Serialize(new
            {
                error = result.ErrorCode,
                message = result.ErrorMessage,
                path
            }));
            return;
        }

        // Idempotency key stored for downstream duplicate detection.
        context.Items[EnvelopeHttpContextKeys.Envelope] = envelope;
        context.Items[EnvelopeHttpContextKeys.CorrelationId] = envelope!.CorrelationId;

        await _next(context);
    }

    private bool IsExempt(string path) =>
        path.StartsWith("/health", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/metrics", StringComparison.OrdinalIgnoreCase)
        || path.StartsWith("/swagger", StringComparison.OrdinalIgnoreCase)
        || _options.ExemptPaths.Any(e => path.StartsWith(e, StringComparison.OrdinalIgnoreCase));
}

public static class EnvelopeHttpContextKeys
{
    public const string Envelope = "SovereignEnvelope";
    public const string CorrelationId = "SovereignCorrelationId";
}

public sealed class SovereignEnvelopeOptions
{
    /// <summary>Paths on which LICK signatures are required (financially material routes).</summary>
    public IList<string> RequireSignaturesOnPaths { get; set; } =
    [
        "/praetor/authority",
        "/aegis/approve",
        "/diplomat/decision",
        "/veritas/proof",
        "/api/v1/payments",
        "/api/v1/settlement",
        "/api/v1/beneficiaries"
    ];

    /// <summary>Paths fully exempt from envelope enforcement.</summary>
    public IList<string> ExemptPaths { get; set; } = [];
}
