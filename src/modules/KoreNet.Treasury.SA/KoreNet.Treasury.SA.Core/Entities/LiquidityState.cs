using KoreNet.Treasury.SA.Core.Enums;
using KoreNet.Persistence.SqlServer.Abstractions;

namespace KoreNet.Treasury.SA.Core.Entities;

public sealed class LiquidityState : BaseEntity
{
    public string Bank { get; private set; } = string.Empty;
    public PasaRailType Rail { get; private set; }
    public decimal Available { get; private set; }
    public decimal Reserved { get; private set; }
    public decimal InfinityFunds { get; private set; }
    public string InfinitySourceAccount { get; private set; } = string.Empty;
    public string TreasuryAccountId { get; private set; } = string.Empty;
    public new DateTime UpdatedAt { get; private set; } = DateTime.UtcNow;

    private LiquidityState() { }

    /// <summary>
    /// Approved sender banks for Infinity fund-sourced payments.
    /// </summary>
    public static readonly HashSet<string> ApprovedInfinitySenderBanks = new()
    {
        "ABN_AMRO", "ING", "WELLS_FARGO", "STANDARD_BANK", "WISE", "CAPITEC_BIZ_OPS"
    };

    /// <summary>
    /// Nostro account mappings for each approved sender bank.
    /// </summary>
    public static readonly Dictionary<string, string> NostroAccountMappings = new()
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
    public static readonly Dictionary<string, string> TreasuryAccountMappings = new()
    {
        ["ABN_AMRO"] = "ABN-TREASURY-EUR",
        ["ING"] = "ING-TREASURY-EUR",
        ["WELLS_FARGO"] = "WFC-TREASURY-USD",
        ["STANDARD_BANK"] = "STD-TREASURY-ZAR",
        ["WISE"] = "WISE-TREASURY-MULTI",
        ["CAPITEC_BIZ_OPS"] = "CAPITEC-BIZ-OPS-TREASURY-ZAR"
    };

    public static LiquidityState Create(
        Guid tenantId, string bank, PasaRailType rail,
        decimal available, decimal reserved, string actor = "system")
    {
        var state = new LiquidityState
        {
            Bank = bank,
            Rail = rail,
            Available = Math.Round(available, 4),
            Reserved = Math.Round(reserved, 4),
            InfinityFunds = 0m
        };
        state.SetTenant(tenantId);
        state.SetAudit(actor);
        return state;
    }

    public void UpdateBalances(decimal available, decimal reserved, string actor)
    {
        Available = Math.Round(available, 4);
        Reserved = Math.Round(reserved, 4);
        UpdatedAt = DateTime.UtcNow;
        SetAudit(actor);
    }

    /// <summary>
    /// Moves withdrawn Infinity funds into the treasury account for this bank.
    /// Infinity funds are tracked separately and prioritized over Available funds.
    /// </summary>
    public void DepositInfinityFunds(
        decimal amount,
        string infinitySourceAccount,
        string treasuryAccountId,
        string actor)
    {
        if (amount <= 0)
            throw new InvalidOperationException("Infinity fund deposit amount must be positive.");

        if (!ApprovedInfinitySenderBanks.Contains(Bank))
            throw new InvalidOperationException(
                $"Bank '{Bank}' is not an approved sender for Infinity fund operations. " +
                $"Approved banks: {string.Join(", ", ApprovedInfinitySenderBanks)}");

        InfinityFunds = Math.Round(InfinityFunds + amount, 4);
        InfinitySourceAccount = infinitySourceAccount;
        TreasuryAccountId = treasuryAccountId;
        UpdatedAt = DateTime.UtcNow;
        SetAudit(actor);
    }

    /// <summary>
    /// Allocates funds for a payment, drawing from Infinity funds first before Available.
    /// Returns the amount sourced from Infinity funds vs Available funds.
    /// </summary>
    public (decimal fromInfinity, decimal fromAvailable) AllocateWithInfinityPriority(
        decimal amount, string actor)
    {
        if (amount <= 0)
            throw new InvalidOperationException("Allocation amount must be positive.");

        var totalFunds = InfinityFunds + Available;
        if (totalFunds < amount)
            throw new InvalidOperationException(
                $"Insufficient funds. Requested: {amount:N4}, " +
                $"Infinity: {InfinityFunds:N4}, Available: {Available:N4}");

        decimal fromInfinity;
        decimal fromAvailable;

        if (InfinityFunds >= amount)
        {
            fromInfinity = amount;
            fromAvailable = 0m;
        }
        else
        {
            fromInfinity = InfinityFunds;
            fromAvailable = amount - InfinityFunds;
        }

        InfinityFunds = Math.Round(InfinityFunds - fromInfinity, 4);
        Available = Math.Round(Available - fromAvailable, 4);
        Reserved = Math.Round(Reserved + amount, 4);
        UpdatedAt = DateTime.UtcNow;
        SetAudit(actor);

        return (Math.Round(fromInfinity, 4), Math.Round(fromAvailable, 4));
    }

    /// <summary>
    /// Releases previously allocated funds back from Reserved to Infinity/Available.
    /// This is the compensating operation for AllocateWithInfinityPriority when
    /// the settlement rail fails or rejects the payment.
    /// </summary>
    public void ReleaseAllocation(decimal fromInfinity, decimal fromAvailable, string actor)
    {
        var totalRelease = fromInfinity + fromAvailable;
        if (totalRelease <= 0)
            throw new InvalidOperationException("Release amount must be positive.");

        if (Reserved < totalRelease)
            throw new InvalidOperationException(
                $"Cannot release {totalRelease:N4} from Reserved ({Reserved:N4}). " +
                "Reserved balance is insufficient for release.");

        InfinityFunds = Math.Round(InfinityFunds + fromInfinity, 4);
        Available = Math.Round(Available + fromAvailable, 4);
        Reserved = Math.Round(Reserved - totalRelease, 4);
        UpdatedAt = DateTime.UtcNow;
        SetAudit(actor);
    }

    /// <summary>
    /// Gets the nostro account for the current bank. Fails closed if not configured.
    /// </summary>
    public string GetNostroAccount()
    {
        if (!NostroAccountMappings.TryGetValue(Bank, out var nostro))
            throw new InvalidOperationException(
                $"No nostro account configured for bank '{Bank}'. " +
                $"Approved banks: {string.Join(", ", NostroAccountMappings.Keys)}");
        return nostro;
    }

    /// <summary>
    /// Gets the treasury account for the current bank. Fails closed if not configured.
    /// </summary>
    public string GetTreasuryAccount()
    {
        if (!TreasuryAccountMappings.TryGetValue(Bank, out var treasury))
            throw new InvalidOperationException(
                $"No treasury account configured for bank '{Bank}'. " +
                $"Approved banks: {string.Join(", ", TreasuryAccountMappings.Keys)}");
        return treasury;
    }

    /// <summary>
    /// Returns true if this state has Infinity funds available for payment sourcing.
    /// </summary>
    public bool HasInfinityFunds => InfinityFunds > 0;

    /// <summary>
    /// Returns the total available liquidity (Infinity + Available).
    /// </summary>
    public decimal TotalLiquidity => InfinityFunds + Available;
}
