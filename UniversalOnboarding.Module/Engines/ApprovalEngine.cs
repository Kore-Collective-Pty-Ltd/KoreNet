using System.Text.Json;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Approval Engine (§33) — pure, deterministic chain evaluation. No I/O.
///
/// Modes:
///   serial    — stages decided in declared order; pendingStages is the
///               head-of-line required stage only (next only after prior APPROVED).
///   parallel  — every required stage must be APPROVED; all are pending at once.
///   threshold — satisfied when approved required-stage count ≥ threshold_count
///               (null → all required stages; fail closed).
///   quorum    — satisfied when approved required-stage count ≥
///               ceil(quorum_pct% × required-stage count) (null pct → 100).
///   delegated — like parallel, but an APPROVED decision counts only when the
///               approver's attested role (recorded in the approval signature as
///               "role:&lt;role&gt;") is the stage's own role or a delegation rule
///               whose validity window covered the decision timestamp.
///
/// Any REJECTED decision on a required stage marks the chain Rejected and can
/// never be satisfied. Malformed JSON → empty definitions → unsatisfied
/// (fail closed).
/// </summary>
public static class ApprovalEngine
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    public static readonly HashSet<string> Modes = new(StringComparer.OrdinalIgnoreCase)
        { "serial", "parallel", "threshold", "quorum", "delegated" };

    /// <summary>One stage inside stages_json.</summary>
    public record StageDef(string Stage, string Role, bool Required, int Order);

    /// <summary>One delegated-authority window inside delegation_rules_json.</summary>
    public record DelegationRule(
        string FromRole, string ToRole,
        DateTime? ValidFrom, DateTime? ValidTo, decimal? MaxAmount);

    /// <summary>Result of chain evaluation.</summary>
    public record ChainEvaluation(
        bool Satisfied, List<string> PendingStages, string Mode, bool Rejected);

    // ---------- definition parsing (fail closed: bad JSON → empty) ----------

    public static List<StageDef> Stages(ApprovalChainDefinitionEntity chain)
        => ParseList<StageDef>(chain.StagesJson).OrderBy(s => s.Order).ToList();

    public static List<DelegationRule> DelegationRules(ApprovalChainDefinitionEntity chain)
        => ParseList<DelegationRule>(chain.DelegationRulesJson);

    public static List<string> AppliesToKinds(ApprovalChainDefinitionEntity chain)
        => ParseList<string>(chain.AppliesToKindsJson);

    private static List<T> ParseList<T>(string json)
    {
        try { return JsonSerializer.Deserialize<List<T>>(json, JsonOpts) ?? new(); }
        catch (JsonException) { return new(); }
    }

    // ---------- chain evaluation ----------

    /// <summary>
    /// Evaluate a chain definition against the recorded decisions for one
    /// onboarding + subject + chain (caller pre-filters the approval set).
    /// </summary>
    public static ChainEvaluation EvaluateChain(
        ApprovalChainDefinitionEntity chain,
        IEnumerable<OnboardingApprovalEntity> approvals)
    {
        var mode = (chain.Mode ?? "serial").Trim().ToLowerInvariant();
        var required = Stages(chain).Where(s => s.Required).OrderBy(s => s.Order).ToList();
        var list = approvals.ToList();

        // Fail closed: no required stages → nothing can satisfy the chain.
        if (required.Count == 0 || !Modes.Contains(mode))
            return new ChainEvaluation(false, new List<string>(), mode, false);

        var rejected = list.Any(a =>
            string.Equals(a.Decision, "REJECTED", StringComparison.OrdinalIgnoreCase)
            && required.Any(s => Eq(s.Stage, a.Stage)));

        int approvedCount = 0;
        var unsatisfied = new List<StageDef>();
        foreach (var s in required)
        {
            if (list.Any(a => Counts(chain, mode, s, a))) approvedCount++;
            else unsatisfied.Add(s);
        }

        var satisfied = mode switch
        {
            "serial" or "parallel" or "delegated" => unsatisfied.Count == 0,
            "threshold" => approvedCount >= (chain.ThresholdCount ?? required.Count),
            "quorum" => approvedCount >= RequiredForQuorum(chain.QuorumPct, required.Count),
            _ => false
        };
        if (rejected) satisfied = false;

        // serial: only the head-of-line stage is actionable now; later stages
        // are blocked, not pending (visible via ChainStatusAsync as BLOCKED).
        var pending = mode == "serial"
            ? unsatisfied.Take(1).Select(s => s.Stage).ToList()
            : unsatisfied.Select(s => s.Stage).ToList();

        return new ChainEvaluation(satisfied, pending, mode, rejected);
    }

    /// <summary>Number of required approvals a quorum chain needs: ceil(pct% × total).</summary>
    public static int RequiredForQuorum(int? quorumPct, int requiredStageCount)
    {
        if (requiredStageCount <= 0) return 0;
        var pct = Math.Clamp(quorumPct ?? 100, 1, 100);
        return (int)Math.Ceiling(pct / 100.0 * requiredStageCount);
    }

    /// <summary>
    /// Does an APPROVED decision on this stage count toward satisfaction?
    /// For delegated chains the attested signature role must be the stage's own
    /// role, or a delegate whose rule window covered the decision timestamp —
    /// a delegation that lapses later does not retroactively void the decision.
    /// </summary>
    private static bool Counts(
        ApprovalChainDefinitionEntity chain, string mode,
        StageDef stage, OnboardingApprovalEntity approval)
    {
        if (!string.Equals(approval.Decision, "APPROVED", StringComparison.OrdinalIgnoreCase)
            || !Eq(approval.Stage, stage.Stage))
            return false;
        if (mode != "delegated") return true;

        var sigRole = SignatureRole(approval.Signature);
        if (sigRole is null) return false; // unattested authority — fail closed
        if (Eq(sigRole, stage.Role)) return true;
        var asOf = approval.DecidedAt ?? approval.CreatedAt;
        return RuleMatches(chain, stage.Role, sigRole, null, asOf);
    }

    // ---------- delegated authority ----------

    /// <summary>
    /// Delegated-authority check (§33): the role holder always retains
    /// authority; otherwise a rule {fromRole → toRole} must exist whose
    /// [validFrom, validTo] window covers asOf and whose maxAmount (when set)
    /// covers the amount. A null amount is treated as 0 — a non-financial
    /// decision is within any cap.
    /// </summary>
    public static bool DelegationAllowed(
        ApprovalChainDefinitionEntity chain, string fromRole, string approverRole,
        decimal? amount = null, DateTime? asOf = null)
    {
        if (string.IsNullOrWhiteSpace(fromRole) || string.IsNullOrWhiteSpace(approverRole))
            return false;
        if (Eq(fromRole, approverRole)) return true; // role holder retains authority
        return RuleMatches(chain, fromRole, approverRole, amount, asOf ?? DateTime.UtcNow);
    }

    private static bool RuleMatches(
        ApprovalChainDefinitionEntity chain, string fromRole, string toRole,
        decimal? amount, DateTime asOf)
        => DelegationRules(chain).Any(r =>
            Eq(r.FromRole, fromRole) && Eq(r.ToRole, toRole)
            && (r.ValidFrom is null || asOf >= r.ValidFrom.Value)
            && (r.ValidTo is null || asOf <= r.ValidTo.Value)
            && (r.MaxAmount is null || (amount ?? 0m) <= r.MaxAmount.Value));

    /// <summary>Extract the attested role recorded in an approval signature ("role:&lt;role&gt;").</summary>
    public static string? SignatureRole(string? signature)
        => signature is not null
           && signature.StartsWith("role:", StringComparison.OrdinalIgnoreCase)
           && signature.Length > 5
            ? signature[5..].Trim()
            : null;

    private static bool Eq(string? a, string? b)
        => string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
}
