using System.Text.Json.Serialization;

namespace KoreNetMobileApp.Models;

/// <summary>
/// Where a piece of displayed data actually came from. This is the core of the
/// mobile provenance contract: internal KoreNet records, shadow ledgers,
/// agent-reported state and simulated data are never presented to the user as
/// bank-side confirmation, blockchain finality, or settlement.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ProvenanceSource
{
    /// <summary>Source could not be determined. Displayed as unverified.</summary>
    Unknown = 0,

    /// <summary>KoreNet's own authoritative internal ledger.</summary>
    KoreNetLedger,

    /// <summary>KoreNet shadow ledger — a mirror/expectation, not bank truth.</summary>
    KoreNetShadowLedger,

    /// <summary>A live, authenticated connection to an external bank API.</summary>
    BankApi,

    /// <summary>An ingested bank statement file (e.g. camt.053, MT940).</summary>
    BankStatement,

    /// <summary>A direct blockchain RPC/explorer read on the named network.</summary>
    BlockchainRpc,

    /// <summary>A custodian or prime-broker custody API.</summary>
    CustodianApi,

    /// <summary>The KoreNet settlement engine's own record.</summary>
    SettlementEngine,

    /// <summary>A KoreNet reconciliation run.</summary>
    ReconciliationEngine,

    /// <summary>Reported by an agent node (bank-hosted or KoreNet-hosted).</summary>
    Agent,

    /// <summary>A manually entered confirmation by an operator.</summary>
    Manual,

    /// <summary>A simulator or test harness. Never shown in production as real.</summary>
    Simulator,

    /// <summary>An automated test harness fixture.</summary>
    TestHarness
}

/// <summary>
/// Where an agent/adapter actually runs — matters because a KoreNet-hosted
/// service named after a bank is not bank-side confirmation (§17 of the
/// mobile architecture contract).
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum AgentDeploymentLocation
{
    Unknown = 0,
    BankHosted,
    KoreNetAks,
    KoreNetOther,
    EdgeNode,
    ExternalProvider,
    Simulator
}

[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ProvenanceEnvironment
{
    Unknown = 0,
    Production,
    Staging,
    Uat,
    Integration,
    Development,
    Simulator
}

/// <summary>
/// Standard provenance block attached to balances, statuses and evidence
/// throughout the app. Mirrors the backend contract in docs/mobile/provenance.md.
/// </summary>
public sealed record DataProvenance
{
    [JsonPropertyName("sourceSystem")]
    public ProvenanceSource SourceSystem { get; init; } = ProvenanceSource.Unknown;

    [JsonPropertyName("provider")]
    public string? Provider { get; init; }

    [JsonPropertyName("environment")]
    public ProvenanceEnvironment Environment { get; init; } = ProvenanceEnvironment.Unknown;

    [JsonPropertyName("evidenceType")]
    public string? EvidenceType { get; init; }

    /// <summary>
    /// True only when an authoritative external source verified the datum.
    /// Internal consistency checks do not set this flag.
    /// </summary>
    [JsonPropertyName("verified")]
    public bool Verified { get; init; }

    [JsonPropertyName("capturedAt")]
    public DateTimeOffset? CapturedAt { get; init; }

    [JsonPropertyName("externalReference")]
    public string? ExternalReference { get; init; }

    [JsonPropertyName("correlationId")]
    public string? CorrelationId { get; init; }

    /// <summary>
    /// For agent-reported data: where that agent is actually deployed.
    /// BankHosted is required for data to count as bank-side evidence.
    /// </summary>
    [JsonPropertyName("agentDeployment")]
    public AgentDeploymentLocation? AgentDeployment { get; init; }

    /// <summary>Convenience: does this provenance represent external bank-side truth?</summary>
    public bool IsExternalBankEvidence =>
        SourceSystem is ProvenanceSource.BankApi or ProvenanceSource.BankStatement
        && Verified
        && Environment == ProvenanceEnvironment.Production;

    /// <summary>Convenience: does this provenance represent on-chain truth?</summary>
    public bool IsBlockchainEvidence =>
        SourceSystem == ProvenanceSource.BlockchainRpc && Verified;

    /// <summary>Bindable short label — same contract as ProvenanceDisplay.ToLabel.</summary>
    [JsonIgnore]
    public string DisplayLabel => ProvenanceDisplay.ToLabel(this);
}

public static class ProvenanceDisplay
{
    /// <summary>
    /// Short, honest label for display next to balances/statuses. Never returns
    /// a bare "Confirmed" — the source class is always named.
    /// </summary>
    public static string ToLabel(DataProvenance? provenance)
    {
        if (provenance is null || provenance.SourceSystem == ProvenanceSource.Unknown)
            return "Unverified";

        return provenance.SourceSystem switch
        {
            ProvenanceSource.BankApi => provenance.Verified ? "Bank-confirmed (API)" : "Bank API — unverified",
            ProvenanceSource.BankStatement => "Bank statement",
            ProvenanceSource.KoreNetLedger => "KoreNet ledger",
            ProvenanceSource.KoreNetShadowLedger => "KoreNet shadow ledger",
            ProvenanceSource.BlockchainRpc => provenance.Verified ? "On-chain confirmed" : "On-chain — pending",
            ProvenanceSource.CustodianApi => "Custodian-confirmed",
            ProvenanceSource.SettlementEngine => "KoreNet settlement engine",
            ProvenanceSource.ReconciliationEngine => "Reconciliation-derived",
            ProvenanceSource.Agent => provenance.AgentDeployment switch
            {
                AgentDeploymentLocation.BankHosted => "Bank-hosted agent",
                AgentDeploymentLocation.KoreNetAks or AgentDeploymentLocation.KoreNetOther
                    => "KoreNet-hosted adapter (not bank-side)",
                AgentDeploymentLocation.EdgeNode => "Edge node report",
                AgentDeploymentLocation.ExternalProvider => "External provider agent",
                AgentDeploymentLocation.Simulator => "Simulated",
                _ => "Agent-reported (unverified)"
            },
            ProvenanceSource.Manual => "Manual confirmation",
            ProvenanceSource.Simulator or ProvenanceSource.TestHarness => "Simulated",
            _ => "Unverified"
        };
    }
}
