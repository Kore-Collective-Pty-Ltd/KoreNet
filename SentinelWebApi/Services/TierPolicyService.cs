using SentinelWebApi.Controllers;

namespace SentinelWebApi.Services;

/// <summary>
/// Tier Policy Service - Determines action tier based on action type, context, and amount thresholds.
/// This is the single source of truth for tier classification.
/// </summary>
public class TierPolicyService : ITierPolicyService
{
    private readonly ILogger<TierPolicyService> _logger;
    private readonly IConfiguration _configuration;

    // Tier A actions - always require human ACK
    private static readonly HashSet<string> TierAActions = new(StringComparer.OrdinalIgnoreCase)
    {
        "DISSOLVE",
        "WIPE",
        "VAULT_UNLOCK",
        "TREASURY_TRANSFER"
    };

    // Tier B actions - high value, may require ACK based on amount
    private static readonly HashSet<string> TierBActions = new(StringComparer.OrdinalIgnoreCase)
    {
        "RELEASE_TO_BENEFICIARY",
        "ESCROW_RELEASE",
        "BRIDGE_TRANSFER"
    };

    // Tier C actions - standard operations
    private static readonly HashSet<string> TierCActions = new(StringComparer.OrdinalIgnoreCase)
    {
        "POST_LEDGER",
        "SETTLE",
        "RESEND",
        "SWIFT_SEND",
        "MT103_SEND",
        "MT910_CONFIRM",
        "KRPT_FIRE"
    };

    // Tier D actions - low risk
    private static readonly HashSet<string> TierDActions = new(StringComparer.OrdinalIgnoreCase)
    {
        "NET",
        "REBALANCE",
        "GENESIS_EXECUTE"
    };

    // Amount thresholds for tier escalation (in USD equivalent)
    private static readonly Dictionary<string, decimal> TierThresholds = new()
    {
        { "A", 1_000_000m },  // $1M+ always Tier A
        { "B", 100_000m },    // $100K-$1M Tier B
        { "C", 10_000m },     // $10K-$100K Tier C
        { "D", 0m }           // Below $10K Tier D
    };

    // Currency conversion rates to USD (approximate)
    private static readonly Dictionary<string, decimal> CurrencyRates = new(StringComparer.OrdinalIgnoreCase)
    {
        { "USD", 1.0m },
        { "EUR", 1.1m },
        { "GBP", 1.27m },
        { "ZAR", 0.055m },
        { "AED", 0.27m },
        { "CHF", 1.13m },
        { "USDT", 1.0m },
        { "USDC", 1.0m },
        { "DAI", 1.0m },
        { "BTC", 42000m },
        { "ETH", 2200m },
        { "BNB", 300m },
        { "SOL", 100m },
        { "KORE", 1.0m },
        { "MATIC", 0.8m }
    };

    public TierPolicyService(ILogger<TierPolicyService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    public Task<string> DetermineTierAsync(string actionType, string? tierHint, GateContext? context)
    {
        // If explicit tier hint is provided and valid, use it (but never downgrade from A)
        if (!string.IsNullOrEmpty(tierHint) && tierHint != "AUTO")
        {
            var baseTier = DetermineBaseTier(actionType);
            
            // Never allow downgrading from Tier A
            if (baseTier == "A")
            {
                _logger.LogWarning("Attempted to downgrade Tier A action {ActionType} to {TierHint}, denied",
                    actionType, tierHint);
                return Task.FromResult("A"); // Production: sync result wrapped
            }

            // Allow tier hint if it's equal or higher risk
            if (CompareTiers(tierHint, baseTier) <= 0)
            {
                return Task.FromResult(tierHint); // Production: sync result wrapped
            }
        }

        // Determine base tier from action type
        var tier = DetermineBaseTier(actionType);

        // Check if amount escalates the tier
        if (context?.Amount.HasValue == true && !string.IsNullOrEmpty(context.Currency))
        {
            var escalatedTier = EscalateTierByAmount(tier, context.Amount.Value, context.Currency);
            if (escalatedTier != tier)
            {
                _logger.LogInformation("Tier escalated from {BaseTier} to {EscalatedTier} for {ActionType} due to amount {Amount} {Currency}",
                    tier, escalatedTier, actionType, context.Amount.Value, context.Currency);
                tier = escalatedTier;
            }
        }

        _logger.LogInformation("Determined tier {Tier} for action {ActionType}", tier, actionType);
        return Task.FromResult(tier); // Production: sync result wrapped
    }

    private string DetermineBaseTier(string actionType)
    {
        if (TierAActions.Contains(actionType))
            return "A";
        if (TierBActions.Contains(actionType))
            return "B";
        if (TierCActions.Contains(actionType))
            return "C";
        if (TierDActions.Contains(actionType))
            return "D";

        // Unknown actions default to Tier B (cautious)
        _logger.LogWarning("Unknown action type {ActionType}, defaulting to Tier B", actionType);
        return "B";
    }

    private string EscalateTierByAmount(string currentTier, decimal amount, string currency)
    {
        // Convert to USD
        var rate = CurrencyRates.GetValueOrDefault(currency, 1.0m);
        var usdAmount = amount * rate;

        // Determine tier based on amount
        string amountTier;
        if (usdAmount >= TierThresholds["A"])
            amountTier = "A";
        else if (usdAmount >= TierThresholds["B"])
            amountTier = "B";
        else if (usdAmount >= TierThresholds["C"])
            amountTier = "C";
        else
            amountTier = "D";

        // Return the higher risk tier (A > B > C > D)
        return CompareTiers(currentTier, amountTier) <= 0 ? currentTier : amountTier;
    }

    /// <summary>
    /// Compare tiers: returns negative if tier1 is higher risk, positive if tier2 is higher risk, 0 if equal
    /// </summary>
    private int CompareTiers(string tier1, string tier2)
    {
        var tierOrder = new Dictionary<string, int> { { "A", 0 }, { "B", 1 }, { "C", 2 }, { "D", 3 } };
        var order1 = tierOrder.GetValueOrDefault(tier1, 1);
        var order2 = tierOrder.GetValueOrDefault(tier2, 1);
        return order1 - order2;
    }
}
