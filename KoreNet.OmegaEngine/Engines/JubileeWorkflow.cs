namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// Jubilee Workflow (§29) — DISCOVER→VERIFY→RECONCILE→ELIGIBILITY→APPROVE→EXECUTE→UPDATE→VERIFY→SEAL.
/// </summary>
/// <remarks>
/// The workflow is a state machine over restitution cases. It computes state
/// transitions and evidence requirements; it never executes a financial act.
/// EXECUTE is reserved to a legally authorised operator action recorded as an
/// approval artifact — the workflow refuses to advance past APPROVE without a
/// creditor-approval record carrying a legal-authority grant. GETBACK, RRR and
/// Jubilee tracks are strictly separate: a case belongs to exactly one track
/// and relief under one track never discharges another. Any missing evidence
/// halts the case — fail closed, never fabricate.
/// </remarks>
public sealed class JubileeWorkflow
{
    public enum Track { Jubilee, Getback, Rrr }

    public enum Stage
    {
        Discover, Verify, Reconcile, Eligibility,
        Approve, Execute, Update, FinalVerify, Seal,
        Halted
    }

    public sealed record RestitutionCase(
        string CaseId,
        Track Track,
        string ObligationId,
        string DebtorId,
        string CreditorId,
        decimal Principal,
        string Currency,
        Stage CurrentStage,
        IReadOnlyList<string> EvidenceRefs);

    public sealed record CreditorApproval(
        string ApprovalId, string CaseId, string CreditorId,
        string LegalAuthorityRef, DateTimeOffset ApprovedAt, string SignatureRef);

    public sealed record TransitionResult(
        bool Advanced, Stage NewStage, string Reason);

    public sealed record RestitutionLedgerEntry(
        string CaseId, Track Track, decimal PrincipalRelieved,
        string Currency, string LegalAuthorityRef, DateTimeOffset RecordedAt);

    private static readonly Dictionary<Stage, Stage> ForwardPath = new()
    {
        [Stage.Discover] = Stage.Verify,
        [Stage.Verify] = Stage.Reconcile,
        [Stage.Reconcile] = Stage.Eligibility,
        [Stage.Eligibility] = Stage.Approve,
        [Stage.Approve] = Stage.Execute,
        [Stage.Execute] = Stage.Update,
        [Stage.Update] = Stage.FinalVerify,
        [Stage.FinalVerify] = Stage.Seal,
    };

    /// <summary>
    /// Advance a case one stage. Evidence rules per stage: Verify requires
    /// identity evidence; Reconcile requires a reconciliation reference;
    /// Eligibility requires the JubileeEngine eligibility decision; Approve
    /// requires a creditor-approval record with a legal-authority grant;
    /// Execute is operator-recorded only (the workflow never moves value);
    /// Update requires a ledger-posting reference; FinalVerify requires
    /// post-execution verification evidence; Seal requires a harmonic seal
    /// reference. Missing evidence halts the case at its current stage.
    /// </summary>
    public TransitionResult Advance(
        RestitutionCase c,
        IReadOnlyList<string> presentedEvidence,
        CreditorApproval? creditorApproval = null,
        JubileeEngine.EligibilityDecision? eligibility = null)
    {
        if (c.CurrentStage is Stage.Seal or Stage.Halted)
        {
            return new(false, c.CurrentStage,
                c.CurrentStage == Stage.Seal ? "case sealed — terminal" : "case halted");
        }

        var next = ForwardPath[c.CurrentStage];
        var missing = MissingEvidence(next, presentedEvidence, creditorApproval, eligibility);
        if (missing.Count > 0)
        {
            return new(false, Stage.Halted,
                $"halted at {c.CurrentStage}: missing evidence for {next}: {string.Join("; ", missing)}");
        }

        return new(true, next, $"advanced {c.CurrentStage} → {next}");
    }

    private static List<string> MissingEvidence(
        Stage target,
        IReadOnlyList<string> presented,
        CreditorApproval? approval,
        JubileeEngine.EligibilityDecision? eligibility)
    {
        bool Has(string prefix) => presented.Any(e => e.StartsWith(prefix, StringComparison.OrdinalIgnoreCase));
        var missing = new List<string>();
        switch (target)
        {
            case Stage.Verify:
                if (!Has("identity:")) missing.Add("identity evidence");
                break;
            case Stage.Reconcile:
                if (!Has("reconciliation:")) missing.Add("reconciliation reference");
                break;
            case Stage.Eligibility:
                if (eligibility is null) missing.Add("eligibility decision");
                else if (!eligibility.Eligible) missing.Add($"not eligible: {eligibility.Reason}");
                break;
            case Stage.Approve:
                if (approval is null) missing.Add("creditor-approval record");
                else if (string.IsNullOrWhiteSpace(approval.LegalAuthorityRef)) missing.Add("legal-authority grant on approval");
                else if (string.IsNullOrWhiteSpace(approval.SignatureRef)) missing.Add("approval signature reference");
                break;
            case Stage.Execute:
                if (!Has("operator-execution:")) missing.Add("operator-recorded execution artifact");
                break;
            case Stage.Update:
                if (!Has("ledger-posting:")) missing.Add("ledger-posting reference");
                break;
            case Stage.FinalVerify:
                if (!Has("verification:")) missing.Add("post-execution verification evidence");
                break;
            case Stage.Seal:
                if (!Has("harmonic-seal:")) missing.Add("harmonic seal reference");
                break;
        }
        return missing;
    }

    /// <summary>
    /// Record a relief entry in the restitution ledger — only for cases at or
    /// past Execute. The entry's track is the case's track; entries keyed
    /// (case, track) so relief under one track never discharges another.
    /// </summary>
    public RestitutionLedgerEntry RecordRelief(
        RestitutionCase c, CreditorApproval approval, DateTimeOffset at)
    {
        if (c.CurrentStage is not (Stage.Execute or Stage.Update or Stage.FinalVerify or Stage.Seal))
        {
            throw new InvalidOperationException(
                $"Relief cannot be recorded at stage {c.CurrentStage} — execution evidence required first.");
        }
        if (approval.CaseId != c.CaseId || approval.CreditorId != c.CreditorId)
        {
            throw new InvalidOperationException(
                "Creditor-approval does not bind to this case/creditor — refuse to record.");
        }
        return new RestitutionLedgerEntry(
            c.CaseId, c.Track, c.Principal, c.Currency, approval.LegalAuthorityRef, at);
    }

    /// <summary>Track-separation and double-counting guard over recorded relief.</summary>
    public IReadOnlyList<string> VerifyTrackSeparation(IReadOnlyList<RestitutionLedgerEntry> entries)
    {
        var findings = new List<string>();
        foreach (var group in entries.GroupBy(e => e.CaseId).Where(g => g.Select(e => e.Track).Distinct().Count() > 1))
        {
            findings.Add($"track separation violated for case {group.Key}: multiple tracks recorded relief");
        }
        foreach (var dup in entries.GroupBy(e => (e.CaseId, e.Track)).Where(g => g.Count() > 1))
        {
            findings.Add($"duplicate relief recorded for case {dup.Key.CaseId} on track {dup.Key.Track} — double-counting prevention");
        }
        return findings;
    }
}
