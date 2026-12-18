using System.Text.Json.Serialization;

namespace KoreNet.Companion.Core;

/// <summary>Contracts mirroring the KoreNet Prime Agent OS JSON responses.</summary>
public sealed record HealthDto(
    [property: JsonPropertyName("service")] string Service,
    [property: JsonPropertyName("version")] string Version,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("registeredAgents")] int RegisteredAgents,
    [property: JsonPropertyName("trust")] string Trust);

public sealed record FleetCounts(
    [property: JsonPropertyName("healthy")] int Healthy,
    [property: JsonPropertyName("degraded")] int Degraded,
    [property: JsonPropertyName("down")] int Down,
    [property: JsonPropertyName("stale")] int Stale);

public sealed record FleetHealthDto(
    [property: JsonPropertyName("total")] int Total,
    [property: JsonPropertyName("counts")] FleetCounts Counts,
    [property: JsonPropertyName("healthyRatio")] double HealthyRatio);

public sealed record ThreatCentreDto(
    [property: JsonPropertyName("active")] int Active,
    [property: JsonPropertyName("bySeverity")] Dictionary<string, int> BySeverity);

public sealed record ComplianceCentreDto(
    [property: JsonPropertyName("total")] int Total,
    [property: JsonPropertyName("byStatus")] Dictionary<string, int> ByStatus);

public sealed record RiskCentreDto(
    [property: JsonPropertyName("total")] int Total,
    [property: JsonPropertyName("byLevel")] Dictionary<string, int> ByLevel);

public sealed record OverviewDto(
    [property: JsonPropertyName("posture")] string Posture,
    [property: JsonPropertyName("fleet")] FleetHealthDto Fleet,
    [property: JsonPropertyName("threats")] ThreatCentreDto Threats,
    [property: JsonPropertyName("compliance")] ComplianceCentreDto Compliance,
    [property: JsonPropertyName("risk")] RiskCentreDto Risk);

public sealed record GraphHit(
    [property: JsonPropertyName("id")] string Id,
    [property: JsonPropertyName("type")] string Type);

public sealed record GraphSearchDto(
    [property: JsonPropertyName("query")] string Query,
    [property: JsonPropertyName("mode")] string Mode,
    [property: JsonPropertyName("count")] int Count,
    [property: JsonPropertyName("results")] IReadOnlyList<GraphHit> Results);
