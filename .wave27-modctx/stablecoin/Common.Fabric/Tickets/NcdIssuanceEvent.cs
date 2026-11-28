using System.Text.Json.Serialization;

namespace Common.Fabric.Tickets;

/// <summary>
/// Canonical schema for events published by the NCD issuance orchestrator
/// (see <c>NCD_Issuance_Orchestrator_Pack/scripts/ncd_event_publisher.py</c>).
/// The publisher fans each transition out to three Azure Service Bus topics:
/// <c>gbcc-events</c> (GBCC audience), <c>settlement-events</c> (Treasury Ops),
/// and <c>control-plane-events</c> (Ops). All three carry the same envelope;
/// subscribers filter on <see cref="Audiences"/> when their channel is scoped
/// to a subset of audiences.
/// </summary>
public sealed record NcdIssuanceEvent(
    [property: JsonPropertyName("schemaVersion")] string SchemaVersion,
    [property: JsonPropertyName("eventType")] string EventType,
    [property: JsonPropertyName("mode")] string Mode,
    [property: JsonPropertyName("recordId")] string RecordId,
    [property: JsonPropertyName("correlationId")] string CorrelationId,
    [property: JsonPropertyName("timestamp")] string Timestamp,
    [property: JsonPropertyName("summary")] NcdIssuanceSummary Summary,
    [property: JsonPropertyName("evidencePath")] string EvidencePath,
    [property: JsonPropertyName("gate")] NcdIssuanceGate Gate,
    [property: JsonPropertyName("audiences")] IReadOnlyList<string> Audiences,
    [property: JsonPropertyName("actions")] IReadOnlyList<NcdIssuanceAction> Actions,
    [property: JsonPropertyName("extras")] Dictionary<string, object>? Extras);

public sealed record NcdIssuanceSummary(
    [property: JsonPropertyName("issuer")] string? Issuer,
    [property: JsonPropertyName("holder")] string? Holder,
    [property: JsonPropertyName("currency")] string? Currency,
    [property: JsonPropertyName("notional")] decimal? Notional,
    [property: JsonPropertyName("principalFormatted")] string? PrincipalFormatted,
    [property: JsonPropertyName("couponPct")] decimal? CouponPct,
    [property: JsonPropertyName("tenorDays")] int? TenorDays,
    [property: JsonPropertyName("issueDate")] string? IssueDate,
    [property: JsonPropertyName("maturityDate")] string? MaturityDate,
    [property: JsonPropertyName("immediatelyCallableByHolder")] bool? ImmediatelyCallableByHolder,
    [property: JsonPropertyName("immediatelyPuttable")] bool? ImmediatelyPuttable,
    [property: JsonPropertyName("fundingRail")] string? FundingRail,
    [property: JsonPropertyName("deliveryMethod")] string? DeliveryMethod);

public sealed record NcdIssuanceGate(
    [property: JsonPropertyName("reason")] string Reason);

public sealed record NcdIssuanceAction(
    [property: JsonPropertyName("kind")] string Kind,
    [property: JsonPropertyName("team")] string Team,
    [property: JsonPropertyName("label")] string Label);

/// <summary>
/// Canonical identifiers used when mapping NCD events to Linear teams and
/// Teams channels. The three <c>team</c> values are the source-of-truth
/// across publisher, card builder, Linear adapter, and webhook receiver.
/// </summary>
public static class NcdIssuanceTeams
{
    public const string Gbcc = "gbcc";
    public const string Ops = "ops";
    public const string TreasuryOps = "treasury-ops";

    public static IReadOnlyList<string> All { get; } =
        new[] { Gbcc, Ops, TreasuryOps };

    /// <summary>Human-readable label used in Teams card buttons.</summary>
    public static string Label(string team) => team switch
    {
        Gbcc => "GBCC",
        Ops => "Ops",
        TreasuryOps => "Treasury Ops",
        _ => team,
    };

    /// <summary>
    /// MS Teams channel key used to resolve the webhook / channel id for a
    /// given audience. Matches keys in <c>KoreNet.API/msteams-config.json</c>.
    /// </summary>
    public static string TeamsChannelKey(string team) => team switch
    {
        Gbcc => "GBCC",
        Ops => "Ops",
        TreasuryOps => "TreasuryOps",
        _ => team,
    };
}
