namespace OmegaOmega.KoreNet.Core.Domain;

/// <summary>
/// QUEST Hyperledger Quantum domain model — mirrors the
/// /api/v1/quest-hyperledger/* contract served by KoreNet.API. All values are
/// declared spec registry entries, never live balances or verified coverage.
/// </summary>
public sealed class QuestLiquidityMap
{
    public Dictionary<string, List<string>> Pools { get; init; } = new();
    public string? DeclaredDepth { get; init; }
    public List<string> AssetClasses { get; init; } = new();
    public string? Note { get; init; }
}

public sealed class QuestPaymentRails
{
    public List<string> Traditional { get; init; } = new();
    public List<string> Digital { get; init; } = new();
    public List<string> Blockchain { get; init; } = new();
}

public sealed class QuestInsuranceWrap
{
    public string? Provider { get; init; }
    public string? Policy { get; init; }
    public Dictionary<string, string> Coverage { get; init; } = new();
    public Dictionary<string, string> Claims { get; init; } = new();
    public string? Note { get; init; }
}

public sealed class QuestCompliancePolicy
{
    public List<string> PreTrade { get; init; } = new();
    public List<string> PostTrade { get; init; } = new();
    public List<string> Reporting { get; init; } = new();
}

public sealed class QuestSmartContractProfile
{
    public string? Type { get; init; }
    public List<string> Features { get; init; } = new();
    public string? Security { get; init; }
}

public sealed class QuestDashboardContract
{
    public List<string> Features { get; init; } = new();
    public List<string> Access { get; init; } = new();
}

public sealed class QuestDeploymentRegistry
{
    public string? Phase { get; init; }
    public List<string> Exchanges { get; init; } = new();
    public List<string> Banks { get; init; } = new();
    public List<string> Sovereign { get; init; } = new();
    public string? Note { get; init; }
}

public sealed class QuestDiagnosticCheck
{
    public string Check { get; init; } = string.Empty;
    public string Result { get; init; } = string.Empty;
    public string? Detail { get; init; }
    public string? RecommendedAction { get; init; }
}

public sealed class QuestDiagnostics
{
    public string? CorrelationId { get; init; }
    public string Overall { get; init; } = string.Empty;
    public int FailureCount { get; init; }
    public List<QuestDiagnosticCheck> Checks { get; init; } = new();
    public string? TimestampUtc { get; init; }
}

public sealed class QuestConversionQuote
{
    public string Status { get; init; } = string.Empty;
    public string From { get; init; } = string.Empty;
    public string To { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public decimal? Rate { get; init; }
    public decimal? Converted { get; init; }
    public string? CorrelationId { get; init; }
    public string? Reason { get; init; }
    public string? TimestampUtc { get; init; }
}

public sealed class QuestSettlementSlip
{
    public string SlipId { get; init; } = string.Empty;
    public string Reference { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public string IssuedUtc { get; init; } = string.Empty;
    public string Originator { get; init; } = string.Empty;
    public string Beneficiary { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public string SovereignSeal { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
}

/// <summary>
/// Aggregated QUEST Hyperledger view with an explicit availability flag — a
/// portal renders UNAVAILABLE rather than silently empty panels when the
/// spec backend cannot be reached (fail-visible, never fabricated).
/// </summary>
public sealed class QuestHyperledgerState
{
    public bool Available { get; init; }
    public string? Error { get; init; }
    public QuestLiquidityMap? LiquidityMap { get; init; }
    public QuestPaymentRails? Rails { get; init; }
    public QuestInsuranceWrap? Insurance { get; init; }
    public QuestCompliancePolicy? Compliance { get; init; }
    public QuestSmartContractProfile? SmartContracts { get; init; }
    public QuestDashboardContract? Dashboard { get; init; }
    public QuestDeploymentRegistry? Deployment { get; init; }
}
