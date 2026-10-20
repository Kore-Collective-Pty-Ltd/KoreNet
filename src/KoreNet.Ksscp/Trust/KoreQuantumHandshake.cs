using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Policy;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Trust;

/// <summary>Spec §22 — handshake outcomes. TRUSTED_WITH_LIMITATIONS scopes to granted ops.</summary>
public enum HandshakeResult
{
    Trusted,
    TrustedWithLimitations,
    Untrusted,
    Revoked,
    Expired,
    PolicyMismatch,
    MandateMismatch,
    SovereigntyBoundaryMismatch,
    CertificateMismatch,
    ParticipantIdMismatch
}

/// <summary>Everything the institutional handshake validates (spec §22).</summary>
public sealed record HandshakeContext
{
    public required string CorrelationId { get; init; }
    public required string InstitutionId { get; init; }
    public required string Jurisdiction { get; init; }
    public required string TenantId { get; init; }
    public required string NodeId { get; init; }
    public string? WorkloadIdentity { get; init; }
    public required string CertificateThumbprint { get; init; }
    public required string TrustAnchorId { get; init; }
    public string? MandateId { get; init; }
    public string? DelegationId { get; init; }
    /// <summary>AP/member number presented by the peer.</summary>
    public string? ApNumber { get; init; }
    public string? ParticipantId { get; init; }
    public IReadOnlySet<string> RequestedOperations { get; init; } = new HashSet<string>();
    public IReadOnlySet<string> RequestedCapabilities { get; init; } = new HashSet<string>();
    /// <summary>Country whose sovereignty boundary applies, if the request touches one.</summary>
    public string? TargetCountryId { get; init; }
    public IReadOnlySet<string> RequestedPowers { get; init; } = new HashSet<string>();
}

public sealed record HandshakeVerdict
{
    public required HandshakeResult Result { get; init; }
    public string? Reason { get; init; }
    /// <summary>On TRUSTED_WITH_LIMITATIONS — the operations actually permitted.</summary>
    public IReadOnlySet<string> GrantedOperations { get; init; } = new HashSet<string>();
}

/// <summary>
/// Spec §22 — the Kore Quantum Handshake: the cryptographic institutional handshake.
/// NOTE: named "Quantum" per the constitution; this validates institutional trust.
/// It does not itself provide post-quantum cryptography unless PQ primitives are
/// configured in the certificate layer beneath it.
/// </summary>
public interface IKoreQuantumHandshake
{
    Task<HandshakeVerdict> ExecuteAsync(HandshakeContext context, CancellationToken ct = default);
}

public sealed class KoreQuantumHandshake : IKoreQuantumHandshake
{
    private readonly KsscpRegistries _registries;
    private readonly IKoreNationConstitutionalGuardrail _guardrail;
    private readonly IKsscpEventSink _events;

    public KoreQuantumHandshake(
        KsscpRegistries registries,
        IKoreNationConstitutionalGuardrail guardrail,
        IKsscpEventSink events)
    {
        _registries = registries;
        _guardrail = guardrail;
        _events = events;
    }

    public async Task<HandshakeVerdict> ExecuteAsync(HandshakeContext context, CancellationToken ct = default)
    {
        await EmitAsync(KrptEvents.TrustHandshakeRequested, context, ct);
        var now = DateTimeOffset.UtcNow;

        Task<HandshakeVerdict> Fail(HandshakeResult r, string reason)
            => FailAsync(r, reason, context, ct);

        // 1. Certificate — revoked beats expired beats mismatch.
        var cert = await _registries.Certificate.GetAsync(context.CertificateThumbprint, ct);
        if (cert is { Revoked: true })
            return await Fail(HandshakeResult.Revoked, $"Certificate {context.CertificateThumbprint} is revoked");
        if (cert is not null && !cert.IsValidAt(now))
            return await Fail(HandshakeResult.Expired, $"Certificate {context.CertificateThumbprint} is not valid at {now:O}");

        // 2. Node identity — must exist, be unrevoked, and carry the presented certificate.
        var node = await _registries.Node.GetAsync(context.NodeId, ct);
        if (node is null)
            return await Fail(HandshakeResult.Untrusted, $"Node {context.NodeId} is not registered");
        if (node.Revoked)
            return await Fail(HandshakeResult.Revoked, $"Node {context.NodeId} is revoked");
        if (node.CertificateExpiresAt is { } exp && exp <= now)
            return await Fail(HandshakeResult.Expired, $"Node {context.NodeId} certificate expired {exp:O}");
        if (!string.Equals(node.CertificateThumbprint, context.CertificateThumbprint, StringComparison.OrdinalIgnoreCase))
            return await Fail(HandshakeResult.CertificateMismatch,
                $"Node {context.NodeId} presents a certificate not bound to its registration");
        if (!string.Equals(node.InstitutionId, context.InstitutionId, StringComparison.OrdinalIgnoreCase))
            return await Fail(HandshakeResult.ParticipantIdMismatch,
                $"Node {context.NodeId} belongs to {node.InstitutionId}, not {context.InstitutionId}");
        if (!string.Equals(node.TenantId, context.TenantId, StringComparison.OrdinalIgnoreCase))
            return await Fail(HandshakeResult.Untrusted, $"Tenant mismatch for node {context.NodeId}");

        // 3. AP / participant identity — if an AP number is presented it must resolve
        //    to the same participant.
        if (context.ApNumber is not null)
        {
            var ap = await _registries.ApNumber.GetAsync(context.ApNumber, ct);
            var holder = context.ParticipantId ?? context.InstitutionId;
            if (ap is null || !ap.Active ||
                !string.Equals(ap.ParticipantId, holder, StringComparison.OrdinalIgnoreCase))
                return await Fail(HandshakeResult.ParticipantIdMismatch,
                    $"AP number {context.ApNumber} does not resolve to {holder}");
        }

        // 4. Sovereignty boundary — powers requested must be within the country's delegated scope.
        if (context.TargetCountryId is not null || context.RequestedPowers.Count > 0)
        {
            var boundaryVerdict = await _guardrail.ValidateNationalAuthorityBoundaryAsync(
                new PolicyEvaluationRequest
                {
                    PolicyId = $"handshake-{context.NodeId}",
                    PolicyKind = "trust",
                    CorrelationId = context.CorrelationId,
                    RequestedBy = context.InstitutionId,
                    TargetCountryId = context.TargetCountryId,
                    RequestedPowers = context.RequestedPowers
                }, ct);
            if (!boundaryVerdict.Allowed)
                return await Fail(HandshakeResult.SovereigntyBoundaryMismatch,
                    string.Join("; ", boundaryVerdict.Violations.Select(v => v.Detail)));
        }

        // 5. Mandate + delegation — scope must cover requested operations.
        IReadOnlySet<string> granted = new HashSet<string>();
        var partial = false;
        if (context.RequestedOperations.Count > 0)
        {
            if (context.MandateId is null || context.DelegationId is null)
                return await Fail(HandshakeResult.MandateMismatch,
                    "Operations requested without mandate and delegation");

            var mandate = await _registries.Mandate.GetAsync(context.MandateId, ct);
            if (mandate is null || !mandate.IsEffective(now))
                return await Fail(mandate is { Revoked: true } ? HandshakeResult.Revoked : HandshakeResult.MandateMismatch,
                    $"Mandate {context.MandateId} is absent, revoked or expired");

            var delegation = await _registries.Delegation.GetAsync(context.DelegationId, ct);
            if (delegation is null || !delegation.IsEffective(now))
                return await Fail(delegation is { Revoked: true } ? HandshakeResult.Revoked : HandshakeResult.MandateMismatch,
                    $"Delegation {context.DelegationId} is absent, revoked or expired");
            if (!string.Equals(delegation.MandateId, context.MandateId, StringComparison.OrdinalIgnoreCase))
                return await Fail(HandshakeResult.MandateMismatch,
                    "Delegation does not descend from the presented mandate");

            granted = delegation.Operations.Intersect(context.RequestedOperations).ToHashSet();
            partial = granted.Count < context.RequestedOperations.Count;
        }

        // 6. Constitutional guardrail — the policy layer must not object.
        var constitutional = await _guardrail.EvaluateAsync(new PolicyEvaluationRequest
        {
            PolicyId = $"handshake-{context.NodeId}",
            PolicyKind = "trust",
            CorrelationId = context.CorrelationId,
            RequestedBy = context.InstitutionId,
            TargetCountryId = context.TargetCountryId,
            RequestedPowers = context.RequestedPowers,
            RequestedOperations = granted,
            MandateId = context.MandateId,
            DelegationId = context.DelegationId
        }, ct: ct);
        if (!constitutional.Allowed)
            return await Fail(HandshakeResult.PolicyMismatch,
                string.Join("; ", constitutional.Violations.Select(v => v.Detail)));

        var result = partial ? HandshakeResult.TrustedWithLimitations : HandshakeResult.Trusted;
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.TrustHandshakeCompleted,
            CorrelationId = context.CorrelationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["nodeId"] = context.NodeId,
                ["institutionId"] = context.InstitutionId,
                ["result"] = result.ToString()
            }
        }, ct);

        return new HandshakeVerdict { Result = result, GrantedOperations = granted };
    }

    private async Task<HandshakeVerdict> FailAsync(
        HandshakeResult result, string reason, HandshakeContext context, CancellationToken ct)
    {
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.TrustHandshakeFailed,
            CorrelationId = context.CorrelationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["nodeId"] = context.NodeId,
                ["result"] = result.ToString(),
                ["reason"] = reason
            }
        }, ct);
        return new HandshakeVerdict { Result = result, Reason = reason };
    }

    private Task EmitAsync(string eventType, HandshakeContext context, CancellationToken ct)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = eventType,
            CorrelationId = context.CorrelationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["nodeId"] = context.NodeId }
        }, ct).AsTask();
}
