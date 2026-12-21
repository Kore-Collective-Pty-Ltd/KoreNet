namespace Stp.Module.Models;

/// <summary>
/// Unified straight-through transfer state machine (handoff KORE-NO-INTERNAL-HOLDS-STP-FIX-001).
///
/// RECEIVED → VALIDATING → VALIDATED → FUNDED → PRE_SETTLED → ROUTED → SUBMITTED →
/// ACCEPTED → CLEARING → SETTLED → RECONCILED → FINAL
///
/// PRE_SETTLED is the bank-side presettlement stage: after funds are earmarked,
/// the payment is presettled from the infinity/nostro facility — GL and account
/// postings are made on the bank-side books (DLT failover when the bank GL seam
/// is unavailable) BEFORE the rail is dispatched and BEFORE any bank-issued
/// acknowledgement is awaited. A transaction that never receives a bank-issued
/// ack and is not settled externally remains presettled and posted — it is
/// never claimed settled.
///
/// This machine intentionally has NO discretionary Kore-side hold states. A valid,
/// authorized transfer executes straight through; an invalid transfer exits via a
/// deterministic exception state; an unavailable capability is a routing decision
/// (route disabled), never a per-transfer hold.
/// </summary>
public static class StpStates
{
    public const string RECEIVED = "RECEIVED";
    public const string VALIDATING = "VALIDATING";
    public const string VALIDATED = "VALIDATED";
    public const string FUNDED = "FUNDED";
    public const string PRE_SETTLED = "PRE_SETTLED";
    public const string ROUTED = "ROUTED";
    public const string SUBMITTED = "SUBMITTED";
    public const string ACCEPTED = "ACCEPTED";
    public const string CLEARING = "CLEARING";
    public const string SETTLED = "SETTLED";
    public const string RECONCILED = "RECONCILED";
    public const string FINAL = "FINAL";

    /// <summary>All forward states in order.</summary>
    public static readonly string[] AllStates =
    [
        RECEIVED, VALIDATING, VALIDATED, FUNDED, PRE_SETTLED, ROUTED, SUBMITTED,
        ACCEPTED, CLEARING, SETTLED, RECONCILED, FINAL
    ];

    /// <summary>State order used to validate forward progression.</summary>
    public static readonly IReadOnlyDictionary<string, int> StateOrder =
        AllStates.Select((s, i) => (s, i)).ToDictionary(x => x.s, x => x.i);

    /// <summary>
    /// Forward transition allowed; exception states reachable from any non-final state.
    /// RECONCILING (non-terminal exception) may rejoin the forward machine when
    /// evidence resolution proves the original outcome — it is never a dead end.
    /// </summary>
    public static bool CanTransition(string from, string to)
    {
        if (StpExceptionStates.IsException(to))
            // Terminal exceptions never move — except RECONCILING, which is explicitly
            // non-terminal: evidence resolution must be able to close it out into a
            // terminal exception disposition (FAILED_EXTERNAL / REJECT_*).
            return from != FINAL && (!StpExceptionStates.IsException(from) || from == StpExceptionStates.RECONCILING);
        if (from == StpExceptionStates.RECONCILING)
            return StateOrder.ContainsKey(to) && to != RECEIVED;
        if (!StateOrder.TryGetValue(from, out var f) || !StateOrder.TryGetValue(to, out var t))
            return false;
        return t == f + 1;
    }

    public static bool IsTerminal(string state) => state == FINAL || StpExceptionStates.IsException(state);
}

/// <summary>
/// Deterministic exception states. These are NOT holds: every one of them is a
/// terminal or actively-reconciling disposition reached by rule, never by a
/// human pausing an otherwise valid transfer.
/// </summary>
public static class StpExceptionStates
{
    /// <summary>Duplicate of an already-processed idempotency key. Terminal.</summary>
    public const string REJECT_DUPLICATE = "REJECT_DUPLICATE";

    /// <summary>Available-funds validation failed. Terminal.</summary>
    public const string REJECT_INSUFFICIENT_FUNDS = "REJECT_INSUFFICIENT_FUNDS";

    /// <summary>Beneficiary could not be resolved or verified. Terminal.</summary>
    public const string REJECT_BENEFICIARY = "REJECT_BENEFICIARY";

    /// <summary>Designated destination failed validation. Terminal.</summary>
    public const string REJECT_DESTINATION = "REJECT_DESTINATION";

    /// <summary>Mandatory routing fields missing for the selected rail. Terminal.</summary>
    public const string REJECT_ROUTING_DATA = "REJECT_ROUTING_DATA";

    /// <summary>Sanctions/AML control refusal. Terminal.</summary>
    public const string COMPLIANCE_EXCEPTION = "COMPLIANCE_EXCEPTION";

    /// <summary>External rail returned an authenticated rejection. Terminal.</summary>
    public const string FAILED_EXTERNAL = "FAILED_EXTERNAL";

    /// <summary>DLT submission or network confirmation failed. Terminal.</summary>
    public const string FAILED_NETWORK = "FAILED_NETWORK";

    /// <summary>External outcome unknown; automated reconcile-in-progress. Non-terminal.</summary>
    public const string RECONCILING = "RECONCILING";

    /// <summary>Reconciliation found a material variance. Terminal until resolved.</summary>
    public const string RECONCILIATION_EXCEPTION = "RECONCILIATION_EXCEPTION";

    /// <summary>No enabled+certified route can serve this transfer. Terminal.</summary>
    public const string REJECT_NO_ROUTE = "REJECT_NO_ROUTE";

    /// <summary>
    /// Presettlement could not be posted — neither the bank-side GL/account seam
    /// nor the DLT failover rail produced posting evidence. The transfer cannot
    /// be presettled, so it cannot execute: deterministic terminal refusal,
    /// never a hold. Nothing was submitted to any payment rail.
    /// </summary>
    public const string REJECT_PRESERTTLEMENT = "REJECT_PRESERTTLEMENT";

    public static readonly string[] All =
    [
        REJECT_DUPLICATE, REJECT_INSUFFICIENT_FUNDS, REJECT_BENEFICIARY,
        REJECT_DESTINATION, REJECT_ROUTING_DATA, COMPLIANCE_EXCEPTION,
        FAILED_EXTERNAL, FAILED_NETWORK, RECONCILING, RECONCILIATION_EXCEPTION,
        REJECT_NO_ROUTE, REJECT_PRESERTTLEMENT
    ];

    public static bool IsException(string state) => All.Contains(state);

    /// <summary>States that permanently end a transfer.</summary>
    public static bool IsTerminalException(string state) =>
        IsException(state) && state != RECONCILING;
}

/// <summary>Finality levels per the handoff finality model.</summary>
public static class StpFinalityLevels
{
    /// <summary>USETTLE finalised + KoreLedger posted + internal reconciliation complete.</summary>
    public const string INTERNAL_FINAL = "INTERNAL_FINAL";

    /// <summary>Authenticated external settlement evidence verified (bank or DLT).</summary>
    public const string EXTERNALLY_SETTLED = "EXTERNALLY_SETTLED";

    /// <summary>Internal finality AND applicable external finality. Money is real.</summary>
    public const string FINAL = "FINAL";
}
