using System.Text.Json.Serialization;

namespace KoreDiplomat.Module.Models;

/// <summary>
/// Discriminated union of inter-sovereign protocol types.
/// All variants require KoreNation entitlement verification before LICK signs the decision.
/// </summary>
[JsonPolymorphic(TypeDiscriminatorPropertyName = "protocol_type")]
[JsonDerivedType(typeof(SovereignInquiry), "Inquiry")]
[JsonDerivedType(typeof(SovereignFreezeRequest), "FreezeRequest")]
[JsonDerivedType(typeof(SovereignMutualAid), "MutualAid")]
[JsonDerivedType(typeof(SovereignTreatyOverride), "TreatyOverride")]
public abstract record SovereignRequest
{
    [JsonPropertyName("request_id")]
    public string RequestId { get; init; } = Guid.NewGuid().ToString("D");

    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("requesting_sovereign")]
    public required string RequestingSovereign { get; init; }

    [JsonPropertyName("target_sovereign")]
    public required string TargetSovereign { get; init; }

    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    [JsonPropertyName("submitted_at")]
    public DateTimeOffset SubmittedAt { get; init; } = DateTimeOffset.UtcNow;

    [JsonPropertyName("expires_at")]
    public DateTimeOffset ExpiresAt { get; init; } = DateTimeOffset.UtcNow.AddHours(24);
}

/// <summary>Inquiry — read-only information request between sovereign entities.</summary>
public sealed record SovereignInquiry : SovereignRequest
{
    [JsonPropertyName("subject")]
    public required string Subject { get; init; }

    [JsonPropertyName("scope")]
    public IReadOnlyList<string> Scope { get; init; } = [];
}

/// <summary>FreezeRequest — request to freeze a corridor, account, or settlement window.</summary>
public sealed record SovereignFreezeRequest : SovereignRequest
{
    [JsonPropertyName("target")]
    public required string Target { get; init; }

    [JsonPropertyName("duration_hours")]
    public int DurationHours { get; init; } = 24;

    [JsonPropertyName("reason")]
    public required string Reason { get; init; }
}

/// <summary>MutualAid — request for liquidity or settlement support under treaty.</summary>
public sealed record SovereignMutualAid : SovereignRequest
{
    [JsonPropertyName("requested_amount")]
    public required decimal RequestedAmount { get; init; }

    [JsonPropertyName("currency")]
    public required string Currency { get; init; }

    [JsonPropertyName("treaty_ref")]
    public required string TreatyRef { get; init; }
}

/// <summary>TreatyOverride — invocation of treaty right to override platform settlement controls.</summary>
public sealed record SovereignTreatyOverride : SovereignRequest
{
    [JsonPropertyName("treaty_ref")]
    public required string TreatyRef { get; init; }

    [JsonPropertyName("override_scope")]
    public required string OverrideScope { get; init; }

    [JsonPropertyName("authorised_by")]
    public required string AuthorisedBy { get; init; }
}

/// <summary>Decision issued by KoreDiplomat after KoreNation entitlement + Sentinel evidence + LICK sign.</summary>
public sealed record SovereignDecision
{
    [JsonPropertyName("decision_id")]
    public string DecisionId { get; init; } = Guid.NewGuid().ToString("D");

    [JsonPropertyName("request_id")]
    public required string RequestId { get; init; }

    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("outcome")]
    public required DecisionOutcome Outcome { get; init; }

    [JsonPropertyName("reason")]
    public string? Reason { get; init; }

    [JsonPropertyName("lick_signature_b64")]
    public string? LickSignatureB64 { get; init; }

    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    [JsonPropertyName("decided_at")]
    public DateTimeOffset DecidedAt { get; init; } = DateTimeOffset.UtcNow;
}

public enum DecisionOutcome
{
    Approved,
    Rejected,
    DeferredToSentinel,
    PendingLickSignature
}
