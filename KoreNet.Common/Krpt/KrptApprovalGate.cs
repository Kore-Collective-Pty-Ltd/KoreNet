using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Common.Krpt;

/// <summary>
/// Mirrors the runbook-executor approval contract in Tools/runbook-executor/src/approvalEnvelope.ts.
/// Deliberately the same shape rather than a second scheme: two divergent approval formats is how
/// one of them ends up weaker than the other and nobody notices which.
/// </summary>
public sealed record KrptApprovalEnvelope
{
    public const int CurrentVersion = 1;
    public static readonly TimeSpan MaxLifetime = TimeSpan.FromMinutes(5);
    public static readonly TimeSpan MaxClockSkew = TimeSpan.FromSeconds(30);

    public required int Version { get; init; }
    public required string Algorithm { get; init; }
    public required string AuthorityId { get; init; }
    public required string AuthorityRole { get; init; }
    public required string SourceChannel { get; init; }
    public required string TriggerId { get; init; }
    public required string CorrelationId { get; init; }
    public required string ParametersSha256 { get; init; }
    public required string Nonce { get; init; }
    public required DateTimeOffset IssuedAt { get; init; }
    public required DateTimeOffset ExpiresAt { get; init; }
    public required string Signature { get; init; }
}

public sealed record KrptTrustedAuthority
{
    public required string AuthorityId { get; init; }
    public required bool Enabled { get; init; }
    public IReadOnlyList<string> Roles { get; init; } = [];
    public IReadOnlyList<string> SourceChannels { get; init; } = [];
    public IReadOnlyList<string> Algorithms { get; init; } = [];
    public required string PublicKeyPem { get; init; }
}

/// <summary>
/// Verifies the envelope signature against the authority's public key. There is no default
/// implementation on purpose: a stub that returns true is a forged approval that always passes,
/// so the absence of a verifier must refuse rather than fall back to trusting the caller.
/// </summary>
public interface IKrptApprovalVerifier
{
    bool Verify(KrptApprovalEnvelope envelope, KrptTrustedAuthority authority);
}

/// <summary>Single-use nonce tracking. An approval that can be replayed is not a single approval.</summary>
public interface IKrptNonceStore
{
    bool TryConsume(string nonce);
}

public sealed class InMemoryKrptNonceStore : IKrptNonceStore
{
    private readonly HashSet<string> _seen = new(StringComparer.Ordinal);
    private readonly Lock _gate = new();

    public bool TryConsume(string nonce)
    {
        lock (_gate)
        {
            return _seen.Add(nonce);
        }
    }
}

/// <summary>
/// Validates an approval envelope end to end. Every check returns a reason rather than a bool so
/// a refusal can say which property failed - "not authorized" with no detail is what makes a gate
/// impossible to operate.
/// </summary>
public sealed class KrptApprovalGate(
    IReadOnlyList<KrptTrustedAuthority> trustedAuthorities,
    IKrptApprovalVerifier? verifier = null,
    IKrptNonceStore? nonceStore = null,
    TimeProvider? timeProvider = null)
{
    private readonly IKrptNonceStore _nonces = nonceStore ?? new InMemoryKrptNonceStore();
    private readonly TimeProvider _time = timeProvider ?? TimeProvider.System;

    public static string HashParameters(string parametersJson) =>
        Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(parametersJson)));

    /// <summary>Returns null when the approval is valid, otherwise the reason it is not.</summary>
    public string? Validate(KrptApprovalEnvelope? envelope, KrptTriggerSpec spec, string parametersJson)
        => ValidateCore(envelope, spec, parametersJson, consumeNonce: true);

    internal string? Inspect(KrptApprovalEnvelope? envelope, KrptTriggerSpec spec, string parametersJson)
        => ValidateCore(envelope, spec, parametersJson, consumeNonce: false);

    private string? ValidateCore(KrptApprovalEnvelope? envelope, KrptTriggerSpec spec, string parametersJson, bool consumeNonce)
    {
        if (envelope is null)
        {
            return $"Trigger requires {spec.Authorization} authorization and no approval envelope was supplied.";
        }

        if (verifier is null)
        {
            return "No approval verifier is configured; refusing rather than accepting an unverified approval.";
        }

        if (envelope.Version != KrptApprovalEnvelope.CurrentVersion)
        {
            return $"Approval envelope version {envelope.Version} is not supported.";
        }

        if (!string.Equals(envelope.Algorithm, "RS256", StringComparison.Ordinal))
        {
            return $"Approval algorithm '{envelope.Algorithm}' is not accepted.";
        }

        if (!string.Equals(envelope.TriggerId, spec.Id, StringComparison.Ordinal))
        {
            return $"Approval was issued for '{envelope.TriggerId}' and cannot authorize '{spec.Id}'.";
        }

        var expected = HashParameters(parametersJson);
        if (!CryptographicOperations.FixedTimeEquals(
                Encoding.ASCII.GetBytes(expected),
                Encoding.ASCII.GetBytes(envelope.ParametersSha256.ToLowerInvariant())))
        {
            return "Approval does not match these parameters; it was signed for a different payload.";
        }

        var now = _time.GetUtcNow();

        if (envelope.IssuedAt - KrptApprovalEnvelope.MaxClockSkew > now)
        {
            return "Approval is issued in the future beyond allowed clock skew.";
        }

        if (envelope.ExpiresAt <= now)
        {
            return $"Approval expired at {envelope.ExpiresAt:O}.";
        }

        if (envelope.ExpiresAt <= envelope.IssuedAt)
        {
            return "Approval lifetime must be positive.";
        }

        if (envelope.ExpiresAt - envelope.IssuedAt > KrptApprovalEnvelope.MaxLifetime)
        {
            return $"Approval lifetime exceeds the {KrptApprovalEnvelope.MaxLifetime.TotalMinutes:0} minute maximum.";
        }

        var authority = trustedAuthorities.FirstOrDefault(a =>
            string.Equals(a.AuthorityId, envelope.AuthorityId, StringComparison.Ordinal));

        if (authority is null)
        {
            return $"'{envelope.AuthorityId}' is not in the trusted authority register.";
        }

        if (!authority.Enabled)
        {
            return $"Authority '{authority.AuthorityId}' is disabled.";
        }

        if (!authority.Algorithms.Contains(envelope.Algorithm, StringComparer.Ordinal))
        {
            return $"Authority '{authority.AuthorityId}' may not sign with {envelope.Algorithm}.";
        }

        if (authority.Roles.Count > 0 &&
            !authority.Roles.Contains(envelope.AuthorityRole, StringComparer.OrdinalIgnoreCase))
        {
            return $"Authority '{authority.AuthorityId}' does not hold role '{envelope.AuthorityRole}'.";
        }

        if (authority.SourceChannels.Count > 0 &&
            !authority.SourceChannels.Contains(envelope.SourceChannel, StringComparer.OrdinalIgnoreCase))
        {
            return $"Channel '{envelope.SourceChannel}' is not an approved source for '{authority.AuthorityId}'.";
        }

        if (!verifier.Verify(envelope, authority))
        {
            return "Approval signature is not valid for the declared authority.";
        }

        // Consumed last so a rejected envelope does not burn its nonce - otherwise a malformed
        // approval could be used to block the correct one from being presented.
        if (consumeNonce && !_nonces.TryConsume(envelope.Nonce))
        {
            return "Approval nonce has already been used; replay refused.";
        }

        return null;
    }
}
