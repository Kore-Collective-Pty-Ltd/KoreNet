namespace Common.Fabric.Gating;

/// <summary>
/// Canonical action types for KoreNet Gate API authorization.
/// Single source of truth for action type definitions.
/// </summary>
public static class ActionTypes
{
    // Tier A actions - always require human ACK
    public const string PostLedger = "POST_LEDGER";
    public const string ReleaseToBeneficiary = "RELEASE_TO_BENEFICIARY";
    public const string Settle = "SETTLE";
    public const string Resend = "RESEND";
    public const string KrptFire = "KRPT_FIRE";
    public const string Dissolve = "DISSOLVE";
    public const string Wipe = "WIPE";
    public const string Net = "NET";
    public const string Rebalance = "REBALANCE";
    public const string VaultUnlock = "VAULT_UNLOCK";
    public const string TreasuryTransfer = "TREASURY_TRANSFER";
    public const string EscrowRelease = "ESCROW_RELEASE";
    public const string BridgeTransfer = "BRIDGE_TRANSFER";
    public const string SwiftSend = "SWIFT_SEND";
    public const string Mt103Send = "MT103_SEND";
    public const string Mt910Confirm = "MT910_CONFIRM";
    public const string GenesisExecute = "GENESIS_EXECUTE";

    /// <summary>
    /// Tier A actions that always require human ACK
    /// </summary>
    public static readonly HashSet<string> TierAActions = new(StringComparer.OrdinalIgnoreCase)
    {
        Dissolve,
        Wipe,
        VaultUnlock,
        TreasuryTransfer
    };

    /// <summary>
    /// Tier B actions - high value, may require ACK based on amount
    /// </summary>
    public static readonly HashSet<string> TierBActions = new(StringComparer.OrdinalIgnoreCase)
    {
        ReleaseToBeneficiary,
        EscrowRelease,
        BridgeTransfer
    };

    /// <summary>
    /// Tier C actions - standard operations
    /// </summary>
    public static readonly HashSet<string> TierCActions = new(StringComparer.OrdinalIgnoreCase)
    {
        PostLedger,
        Settle,
        Resend,
        SwiftSend,
        Mt103Send,
        Mt910Confirm,
        KrptFire
    };

    /// <summary>
    /// Tier D actions - low risk
    /// </summary>
    public static readonly HashSet<string> TierDActions = new(StringComparer.OrdinalIgnoreCase)
    {
        Net,
        Rebalance,
        GenesisExecute
    };

    /// <summary>
    /// Destructive actions that require LICK_MODE=FULL
    /// </summary>
    public static readonly HashSet<string> DestructiveActions = new(StringComparer.OrdinalIgnoreCase)
    {
        Dissolve,
        Wipe,
        Net,
        Rebalance
    };

    /// <summary>
    /// Actions that can trigger KRPT autonomous execution
    /// </summary>
    public static readonly HashSet<string> KrptFireableActions = new(StringComparer.OrdinalIgnoreCase)
    {
        KrptFire,
        ReleaseToBeneficiary,
        Settle,
        TreasuryTransfer
    };

    /// <summary>
    /// Determine base tier for an action type
    /// </summary>
    public static string GetBaseTier(string actionType)
    {
        if (TierAActions.Contains(actionType)) return "A";
        if (TierBActions.Contains(actionType)) return "B";
        if (TierCActions.Contains(actionType)) return "C";
        if (TierDActions.Contains(actionType)) return "D";
        return "B"; // Unknown actions default to Tier B (cautious)
    }

    /// <summary>
    /// Check if action is destructive
    /// </summary>
    public static bool IsDestructive(string actionType) => DestructiveActions.Contains(actionType);

    /// <summary>
    /// Check if action can trigger KRPT fire
    /// </summary>
    public static bool IsKrptFireable(string actionType) => KrptFireableActions.Contains(actionType);
}

/// <summary>
/// Gate authorization decision
/// </summary>
public enum GateDecision
{
    Allow,
    Deny,
    RequireAck
}

/// <summary>
/// Genesis execution mode
/// </summary>
public enum GenesisMode
{
    ExecuteWithHumanGate,
    ValidateOnly,
    DryRun
}

/// <summary>
/// KRPT operational mode
/// </summary>
public enum KrptMode
{
    ListenOnly,
    Armed
}

/// <summary>
/// LICK operational mode
/// </summary>
public enum LickMode
{
    ValidationOnly,
    Full
}

/// <summary>
/// HTTP headers for gate tokens
/// </summary>
public static class GateHeaders
{
    public const string DecisionToken = "X-Gate-Decision-Token";
    public const string AckToken = "X-Gate-Ack-Token";
    public const string IntentHash = "X-Gate-Intent-Hash";
    public const string CallerService = "X-Gate-Caller-Service";
}
