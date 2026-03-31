using KoreNet.VisibilityEngine.SA.Core.Enums;

namespace KoreNet.Payments.SA.Application.Remediation.Models;

public sealed record RemediationRequest
{
    public Guid TransactionId { get; init; }
    public string Actor { get; init; } = "system";
    public string Reason { get; init; } = string.Empty;
    public string? CorrelationId { get; init; }
    public SenderNostroOverride? SenderOverride { get; init; }
}

/// <summary>
/// Override configuration for sender bank and nostro account during remediation.
/// Used to resync/resend payments through approved Infinity fund sender banks.
/// </summary>
public sealed record SenderNostroOverride
{
    /// <summary>
    /// Target sender bank code (ABN_AMRO, ING, WELLS_FARGO, STANDARD_BANK, WISE, CAPITEC_BIZ_OPS).
    /// </summary>
    public string SenderBankCode { get; init; } = string.Empty;

    /// <summary>
    /// Nostro account ID at the sender bank.
    /// </summary>
    public string NostroAccountId { get; init; } = string.Empty;

    /// <summary>
    /// Treasury account ID where Infinity funds are held.
    /// </summary>
    public string TreasuryAccountId { get; init; } = string.Empty;

    /// <summary>
    /// Whether to source funds from Infinity funds in the treasury account.
    /// </summary>
    public bool UseInfinityFunds { get; init; } = true;

    /// <summary>
    /// The Infinity source account from which funds were withdrawn.
    /// </summary>
    public string InfinitySourceAccount { get; init; } = string.Empty;

    /// <summary>
    /// Approved sender banks for Infinity fund operations.
    /// </summary>
    public static readonly HashSet<string> ApprovedSenderBanks = new()
    {
        "ABN_AMRO", "ING", "WELLS_FARGO", "STANDARD_BANK", "WISE", "CAPITEC_BIZ_OPS"
    };

    /// <summary>
    /// Nostro account mappings for each approved sender bank.
    /// </summary>
    public static readonly Dictionary<string, string> NostroMappings = new()
    {
        ["ABN_AMRO"] = "ABN-NOSTRO-EUR",
        ["ING"] = "ING-NOSTRO-EUR",
        ["WELLS_FARGO"] = "WFC-NOSTRO-USD",
        ["STANDARD_BANK"] = "STD-NOSTRO-ZAR",
        ["WISE"] = "WISE-TREASURY-MULTI",
        ["CAPITEC_BIZ_OPS"] = "CAPITEC-BIZ-OPS-TREASURY-ZAR"
    };

    /// <summary>
    /// Treasury account mappings for each approved sender bank.
    /// </summary>
    public static readonly Dictionary<string, string> TreasuryMappings = new()
    {
        ["ABN_AMRO"] = "ABN-TREASURY-EUR",
        ["ING"] = "ING-TREASURY-EUR",
        ["WELLS_FARGO"] = "WFC-TREASURY-USD",
        ["STANDARD_BANK"] = "STD-TREASURY-ZAR",
        ["WISE"] = "WISE-TREASURY-MULTI",
        ["CAPITEC_BIZ_OPS"] = "CAPITEC-BIZ-OPS-TREASURY-ZAR"
    };

    /// <summary>
    /// Validates that the sender bank is an approved Infinity fund sender.
    /// Fails closed on validation failure per Kore ecosystem policy.
    /// </summary>
    public void Validate()
    {
        if (string.IsNullOrEmpty(SenderBankCode))
            throw new InvalidOperationException("SenderBankCode is required for sender/nostro override.");

        if (!ApprovedSenderBanks.Contains(SenderBankCode))
            throw new InvalidOperationException(
                $"Bank '{SenderBankCode}' is not an approved Infinity fund sender. " +
                $"Approved: {string.Join(", ", ApprovedSenderBanks)}");

        if (string.IsNullOrEmpty(NostroAccountId))
            throw new InvalidOperationException("NostroAccountId is required for sender/nostro override.");

        if (NostroMappings.TryGetValue(SenderBankCode, out var expectedNostro) && NostroAccountId != expectedNostro)
            throw new InvalidOperationException(
                $"NostroAccountId '{NostroAccountId}' does not match expected '{expectedNostro}' for bank '{SenderBankCode}'.");

        if (UseInfinityFunds && string.IsNullOrEmpty(TreasuryAccountId))
            throw new InvalidOperationException(
                "TreasuryAccountId is required when UseInfinityFunds is enabled.");

        if (UseInfinityFunds && TreasuryMappings.TryGetValue(SenderBankCode, out var expectedTreasury) && TreasuryAccountId != expectedTreasury)
            throw new InvalidOperationException(
                $"TreasuryAccountId '{TreasuryAccountId}' does not match expected '{expectedTreasury}' for bank '{SenderBankCode}'.");
    }

    /// <summary>
    /// Creates a SenderNostroOverride from a bank code, auto-resolving nostro and treasury accounts.
    /// </summary>
    public static SenderNostroOverride FromBankCode(string bankCode, string infinitySourceAccount = "INF-PRIMARY")
    {
        if (!ApprovedSenderBanks.Contains(bankCode))
            throw new InvalidOperationException(
                $"Bank '{bankCode}' is not an approved Infinity fund sender.");

        return new SenderNostroOverride
        {
            SenderBankCode = bankCode,
            NostroAccountId = NostroMappings[bankCode],
            TreasuryAccountId = TreasuryMappings[bankCode],
            UseInfinityFunds = true,
            InfinitySourceAccount = infinitySourceAccount
        };
    }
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
