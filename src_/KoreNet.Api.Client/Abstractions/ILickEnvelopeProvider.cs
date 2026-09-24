namespace KoreNet.Api.Client.Abstractions;

/// <summary>
/// Supplies a LICK-SOVEREIGN envelope bound to the canonical request payload hash and UETR subject.
/// Implementations must construct envelopes using HSM/Key Vault material; this client never embeds secrets.
/// </summary>
public interface ILickEnvelopeProvider
{
    Task<LickSovereignEnvelope> GetSovereignEnvelopeAsync(
        LickEnvelopeBindingContext bindingContext,
        CancellationToken cancellationToken = default);
}

/// <summary>Inputs required to bind a LICK-SOVEREIGN envelope to an extraction request.</summary>
public sealed record LickEnvelopeBindingContext
{
    public required string PayloadCanonicalJson { get; init; }
    public required string PayloadHashSha256Hex { get; init; }
    public required string UetrSubject { get; init; }
    public required string CorrelationId { get; init; }
}

/// <summary>Opaque LICK-SOVEREIGN envelope suitable for the X-LICK request header.</summary>
public sealed record LickSovereignEnvelope
{
    public required string HeaderValue { get; init; }
    public string Variant { get; init; } = "LICK-SOVEREIGN";
    public string? UetrSubject { get; init; }
    public string PayloadHashSha256Hex { get; init; } = string.Empty;
}
