using KoreNet.VisibilityEngine.SA.Core.Enums;

namespace KoreNet.Payments.SA.Application.Remediation.Models;

public sealed record RemediationRequest
{
    public Guid TransactionId { get; init; }
    public string Actor { get; init; } = "system";
    public string Reason { get; init; } = string.Empty;
    public string? CorrelationId { get; init; }
}

public sealed record RemediationResult
{
    public Guid TransactionId { get; init; }
    public BlockerClassification? Classification { get; init; }
    public string FinalState { get; init; } = string.Empty;
    public bool IsSpendable { get; init; }
    public IReadOnlyList<RemediationStepResult> Steps { get; init; } = Array.Empty<RemediationStepResult>();
    public IReadOnlyDictionary<string, string> Evidence { get; init; } = new Dictionary<string, string>();
    public DateTime CompletedAt { get; init; } = DateTime.UtcNow;
}

public sealed record RemediationStepResult
{
    public int StepNumber { get; init; }
    public string StepName { get; init; } = string.Empty;
    public bool Passed { get; init; }
    public BlockerClassification? BlockerFound { get; init; }
    public string Details { get; init; } = string.Empty;
    public IReadOnlyDictionary<string, string> Evidence { get; init; } = new Dictionary<string, string>();
}

public sealed record SweepRequest
{
    public string Scope { get; init; } = "all_time";
    public DateTime? FromDate { get; init; }
    public DateTime? ToDate { get; init; }
    public string? BankFilter { get; init; }
    public string? RailFilter { get; init; }
    public Guid? TenantFilter { get; init; }
    public string Mode { get; init; } = "standard";
    public int BatchSize { get; init; } = 100;
    public int MaxParallelism { get; init; } = 4;
}

public sealed record SweepResult
{
    public Guid RunId { get; init; }
    public DateTime StartedAt { get; init; }
    public DateTime EndedAt { get; init; }
    public int TotalProcessed { get; init; }
    public int MadeSpendable { get; init; }
    public int BlockersFound { get; init; }
    public int CasesOpened { get; init; }
    public int Errors { get; init; }
    public IReadOnlyDictionary<string, int> BlockerBreakdown { get; init; } = new Dictionary<string, int>();
    public IReadOnlyDictionary<string, int> BankBreakdown { get; init; } = new Dictionary<string, int>();
}

public sealed record PortfolioSnapshot
{
    public int TotalTransactions { get; init; }
    public int Spendable { get; init; }
    public int NotSpendable { get; init; }
    public IReadOnlyDictionary<string, int> StateBreakdown { get; init; } = new Dictionary<string, int>();
    public IReadOnlyDictionary<string, int> BlockerBreakdown { get; init; } = new Dictionary<string, int>();
    public IReadOnlyDictionary<string, int> BankBacklog { get; init; } = new Dictionary<string, int>();
    public IReadOnlyList<AgingBucket> AgingBuckets { get; init; } = Array.Empty<AgingBucket>();
    public DateTime GeneratedAt { get; init; } = DateTime.UtcNow;
}

public sealed record AgingBucket
{
    public string Label { get; init; } = string.Empty;
    public int Count { get; init; }
    public decimal TotalAmount { get; init; }
}

public sealed record GlobalRepairRequest
{
    public string Actor { get; init; } = "global-repair-playbook";
    public bool NormalizeUetr { get; init; } = true;
    public bool EnsureUip { get; init; } = true;
    public bool EnsureVisibility { get; init; } = true;
    public bool RunRemediation { get; init; } = true;
    public int MaxParallelism { get; init; } = 30;
    public int BatchSize { get; init; } = 100;
}

public sealed record GlobalRepairResult
{
    public Guid RunId { get; init; }
    public DateTime StartedAt { get; init; }
    public DateTime EndedAt { get; init; }
    public int TotalTransactions { get; init; }
    public int UetrNormalized { get; init; }
    public int UipGenerated { get; init; }
    public int MadeVisible { get; init; }
    public int MadeSpendable { get; init; }
    public int Errors { get; init; }
    public IReadOnlyDictionary<string, int> StateBreakdown { get; init; } = new Dictionary<string, int>();
    public IReadOnlyDictionary<string, int> BeneficiaryBreakdown { get; init; } = new Dictionary<string, int>();
    public string HealthScore { get; init; } = string.Empty;
}
