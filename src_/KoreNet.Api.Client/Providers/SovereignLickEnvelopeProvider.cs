using System.Text.Json;
using KoreNet.Api.Client.Abstractions;
using KoreNet.Api.Client.Configuration;
using KoreNet.Api.Client.Internal;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Api.Client.Providers;

/// <summary>
/// Builds LICK-SOVEREIGN envelopes for X-LICK using HSM/Key Vault injected key material.
/// Does not embed secrets; key is read from environment at runtime.
/// </summary>
public sealed class SovereignLickEnvelopeProvider : ILickEnvelopeProvider
{
    private static readonly JsonSerializerOptions Compact = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false
    };

    private readonly LickExtractionProviderOptions _options;
    private readonly ILogger<SovereignLickEnvelopeProvider> _logger;

    public SovereignLickEnvelopeProvider(
        IOptions<LickExtractionProviderOptions> options,
        ILogger<SovereignLickEnvelopeProvider> logger)
    {
        _options = options.Value;
        _logger = logger;
    }

    public Task<LickSovereignEnvelope> GetSovereignEnvelopeAsync(
        LickEnvelopeBindingContext bindingContext,
        CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        ArgumentNullException.ThrowIfNull(bindingContext);

        var keyMaterial = Environment.GetEnvironmentVariable(_options.LickHmacKeyEnvironmentVariable);
        if (string.IsNullOrWhiteSpace(keyMaterial))
        {
            throw new InvalidOperationException(
                $"{_options.LickHmacKeyEnvironmentVariable} is not configured.");
        }

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var canonical = LickCanonicalizer.CanonicalizeJson(bindingContext.PayloadCanonicalJson);
        var keyBytes = LickCanonicalizer.DecodeKeyMaterial(keyMaterial);
        var signature = LickCanonicalizer.ComputeHexHmac(canonical, timestamp, keyBytes);

        var envelopeBody = new
        {
            variant = "LICK-SOVEREIGN",
            uetrSubject = bindingContext.UetrSubject,
            payloadHashSha256 = bindingContext.PayloadHashSha256Hex,
            correlationId = bindingContext.CorrelationId,
            quorumSignatoryCount = _options.QuorumSignatoryCount,
            payLockXState = "PAYLOCK_X",
            koreChainAnchoring = true,
            escrowLayerExecution = true,
            timestamp,
            signature
        };

        var headerValue = JsonSerializer.Serialize(envelopeBody, Compact);

        _logger.LogDebug(
            "LICK-SOVEREIGN envelope bound. CorrelationId={CorrelationId} UetrSubject={UetrSubject}",
            bindingContext.CorrelationId,
            bindingContext.UetrSubject);

        return Task.FromResult(new LickSovereignEnvelope
        {
            HeaderValue = headerValue,
            Variant = "LICK-SOVEREIGN",
            UetrSubject = bindingContext.UetrSubject,
            PayloadHashSha256Hex = bindingContext.PayloadHashSha256Hex
        });
    }
}
