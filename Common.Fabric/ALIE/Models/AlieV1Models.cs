using System.Text.Json.Serialization;

namespace Common.Fabric.ALIE.Models;

/// <summary>Attestation minted by the PEP. Execution submission is refused without a live one.</summary>
public sealed class AlieAttestation
{
    public string Token { get; set; } = string.Empty;
    public string ObjectiveId { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string Instrument { get; set; } = string.Empty;
    public string Venue { get; set; } = string.Empty;

    /// <summary>Resolved credit counterparty. Equals Venue for a bilateral dealer.</summary>
    public string ExecutingCounterparty { get; set; } = string.Empty;

    public double Notional { get; set; }
    public DateTime IssuedAtUtc { get; set; }
    public DateTime ExpiresAtUtc { get; set; }
    public bool RequiresHumanApproval { get; set; }
    public List<string> ObligationTypes { get; set; } = new();
}

public enum AlieOperationKind
{
    Decision,
    Execution,
    PepEvaluation
}

/// <summary>
/// Static PEP reference data. Mirrors alie-spec/pep/opa/data.static.json, which is the source of
/// truth for both the OPA and Cedar policies.
/// </summary>
public sealed class AliePepStaticData
{
    [JsonPropertyName("pep_bypass_allowed")]
    public bool PepBypassAllowed { get; set; }

    [JsonPropertyName("allowed_instruments")]
    public List<string> AllowedInstruments { get; set; } = new();

    [JsonPropertyName("blacklisted_instruments")]
    public List<string> BlacklistedInstruments { get; set; } = new();

    [JsonPropertyName("blacklisted_venues")]
    public List<string> BlacklistedVenues { get; set; } = new();

    [JsonPropertyName("counterparty_limits")]
    public List<AliePepCounterpartyLimit> CounterpartyLimits { get; set; } = new();

    [JsonPropertyName("venue_kinds")]
    public List<AliePepVenueKind> VenueKinds { get; set; } = new();

    [JsonPropertyName("max_notional_per_order")]
    public double MaxNotionalPerOrder { get; set; }

    [JsonPropertyName("time_in_force_default")]
    public string TimeInForceDefault { get; set; } = string.Empty;
}

public sealed class AliePepCounterpartyLimit
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("limit")]
    public double Limit { get; set; }

    /// <summary>
    /// The legal person the limit is against. Null on entries predating this field; new
    /// counterparties must supply it, which AlieCounterpartyLegalEntityTests enforces.
    /// </summary>
    [JsonPropertyName("legal_entity")]
    public AliePepLegalEntity? LegalEntity { get; set; }
}

/// <summary>
/// A counterparty code is a brand, and a brand is not a legal person: the BIC directory carries
/// 200 entities named "Morgan". Credit is extended to one of them, so the code has to resolve to
/// a specific entity rather than a family.
/// </summary>
public sealed class AliePepLegalEntity
{
    [JsonPropertyName("bic")]
    public string Bic { get; set; } = string.Empty;

    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;
}

/// <summary>
/// Whether a venue is its own credit counterparty. A DEALER trades bilaterally, so the venue IS
/// the counterparty. A PLATFORM only routes -- credit sits with the dealer who fills, which is why
/// a platform order must name one.
/// </summary>
public sealed class AliePepVenueKind
{
    public const string Dealer = "DEALER";
    public const string Platform = "PLATFORM";

    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("kind")]
    public string Kind { get; set; } = string.Empty;
}

/// <summary>
/// Whether a venue is its own credit counterparty. A DEALER trades bilaterally, so the venue IS
/// the counterparty. A PLATFORM only routes -- credit sits with the dealer who fills, which is why
/// a platform order must name one.
/// </summary>
public sealed class AliePepVenueKind
{
    public const string Dealer = "DEALER";
    public const string Platform = "PLATFORM";

    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("kind")]
    public string Kind { get; set; } = string.Empty;
}

/// <summary>Risk flags the PEP policy reads. Derived from live engine state against the active config.</summary>
public sealed class AlieRiskFlags
{
    public bool VarBreached { get; set; }
    public bool LiquidityFloorBreached { get; set; }
    public bool VolatilityCapBreached { get; set; }
}

/// <summary>Canonical ALIE error codes. See alie-spec/governance/error_codes.md.</summary>
public static class AlieErrorCodes
{
    public const string MissingIdempotencyKey = "ALIE-4001";
    public const string InvalidIdempotencyKeyFormat = "ALIE-4002";
    public const string ForbiddenByPolicy = "ALIE-4030";
    public const string DualControlViolation = "ALIE-4031";
    public const string SameRoleApproval = "ALIE-4032";
    public const string AttestationExpired = "ALIE-4033";
    public const string NotFound = "ALIE-4040";
    public const string VersionConflict = "ALIE-4090";
    public const string IllegalStateTransition = "ALIE-4092";
    public const string IdempotencyKeyReused = "ALIE-4220";
    public const string AttestationRequired = "ALIE-4222";
    public const string InvalidAttestation = "ALIE-4223";
    public const string ObjectiveHasActiveExecutions = "ALIE-4224";
    public const string PepUnavailable = "ALIE-5001";
    public const string EngineHalted = "ALIE-5031";
}
