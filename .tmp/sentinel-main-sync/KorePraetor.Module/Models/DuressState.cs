namespace KorePraetor.Module.Models;

/// <summary>
/// KorePraetor duress state machine.
/// Transitions: NORMAL → DEGRADED → DURESS → SEIZED | INCAPACITATED | SILENT
/// Any transition OUT of NORMAL requires a LICK-signed AuthorisationEnvelope.
/// </summary>
public enum DuressState
{
    /// <summary>All systems operating normally. Full authority active.</summary>
    NORMAL,

    /// <summary>One or more authority signals degraded. Restricted operations.</summary>
    DEGRADED,

    /// <summary>Active duress condition detected. Sentinel notified. Restricted settlement.</summary>
    DURESS,

    /// <summary>Authority has been lawfully seized by a sovereign authority. Platform locked.</summary>
    SEIZED,

    /// <summary>Authority is incapacitated. Dead-man-switch protocol active.</summary>
    INCAPACITATED,

    /// <summary>Silent duress — platform appears normal externally but is signalling distress.</summary>
    SILENT
}

/// <summary>Transitions that are permitted from each state.</summary>
public static class DuressStateTransitions
{
    private static readonly Dictionary<DuressState, IReadOnlySet<DuressState>> _allowed = new()
    {
        [DuressState.NORMAL] = new HashSet<DuressState> { DuressState.DEGRADED, DuressState.DURESS, DuressState.SILENT },
        [DuressState.DEGRADED] = new HashSet<DuressState> { DuressState.NORMAL, DuressState.DURESS, DuressState.INCAPACITATED },
        [DuressState.DURESS] = new HashSet<DuressState> { DuressState.SEIZED, DuressState.INCAPACITATED, DuressState.SILENT },
        [DuressState.SEIZED] = new HashSet<DuressState>(),  // Terminal — requires runbook to recover.
        [DuressState.INCAPACITATED] = new HashSet<DuressState>(),  // Terminal.
        [DuressState.SILENT] = new HashSet<DuressState> { DuressState.NORMAL, DuressState.DURESS }
    };

    public static bool CanTransition(DuressState from, DuressState to) =>
        _allowed.TryGetValue(from, out var allowed) && allowed.Contains(to);

    public static IReadOnlySet<DuressState> AllowedTransitionsFrom(DuressState state) =>
        _allowed.TryGetValue(state, out var allowed) ? allowed : new HashSet<DuressState>();
}
