using System.Text.Json.Serialization;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// What a scale-down instruction binds to. A <see cref="Workload"/>
/// instruction names one deployment (or <c>*</c> for every workload in a
/// namespace); <see cref="Node"/> and <see cref="Desk"/> instructions bind to
/// cluster membership — a node name or a desk identity — so a human can hold
/// down everything that resolves to that member.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ScaleInstructionScopeKind
{
    Desk,
    Node,
    Workload,
}

/// <summary>
/// Instruction lifecycle. <see cref="Issued"/> and <see cref="Active"/> are
/// enforced every reconcile until <see cref="ScaleDownInstruction.ExpiresAt"/>
/// lapses. <see cref="Expired"/>, <see cref="Restored"/> and
/// <see cref="Revoked"/> are terminal: the prior approved target is restored
/// and the instruction file is retained as the audit record — intent ends by
/// state transition, never by deletion.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum ScaleInstructionLifecycle
{
    Issued,
    Active,
    Expired,
    Restored,
    Revoked,
}

/// <summary>
/// Who issued the instruction and under what authority. Both halves are
/// mandatory: <see cref="HumanIdentity"/> names the accountable human (an
/// agent, pipeline or service account holds no scale-down authority) and
/// <see cref="Authority"/> names the human grant acted under.
/// </summary>
public sealed record ScaleInstructionIssuer(
    string HumanIdentity,
    string Authority);

/// <summary>
/// The boundary a scale-down instruction governs. <see cref="Namespace"/> is
/// required for <see cref="ScaleInstructionScopeKind.Workload"/> scope; for
/// desk/node scopes it is optional narrowing. <see cref="Selector"/> is the
/// member identifier inside the scope — workload name (<c>*</c> = the whole
/// namespace), node name, or desk id.
/// </summary>
public sealed record ScaleInstructionScope(
    ScaleInstructionScopeKind Kind,
    string Selector)
{
    /// <summary>
    /// Kubernetes namespace the instruction binds within. Mandatory for
    /// workload scope — a workload instruction without a namespace is
    /// ambiguous and rejected by <see cref="ScaleInstructionValidator"/>.
    /// </summary>
    public string? Namespace { get; init; }
}

/// <summary>
/// A durable, authenticated human instruction to hold a scope at or below a
/// requested replica count — the ONLY artefact
/// <see cref="ScaleInstructionReconciler"/> accepts as evidence of scale-down
/// intent. Deployment history, maintenance windows, cost pressure, low
/// traffic and agent decisions supply no implicit authority and can never be
/// represented here: they have no <see cref="IssuedBy"/>/
/// <see cref="AuthenticatedBy"/> that satisfies validation.
/// </summary>
/// <remarks>
/// Deserialized from one <c>*.json</c> file per instruction under
/// <c>config/scale-control/instructions/</c> (schema:
/// <c>config/scale-control/scale-down-instructions.schema.json</c>). The
/// record is the durable store — durability means the instruction binds on
/// every reconcile cycle until it expires or is explicitly restored/revoked,
/// not merely on the cycle it was issued.
/// </remarks>
public sealed record ScaleDownInstruction(
    string InstructionId,
    ScaleInstructionIssuer IssuedBy,
    string AuthenticatedBy,
    ScaleInstructionScope Scope,
    int RequestedReplicas,
    DateTimeOffset IssuedAt,
    string Reason,
    ScaleInstructionLifecycle Status)
{
    /// <summary>
    /// UTC instant the instruction lapses, or null when it endures until
    /// explicitly restored/revoked. At or after this instant the reconciler
    /// treats the instruction as lapsed and restores the prior approved
    /// target — the stored <see cref="Status"/> need not have caught up for
    /// expiry to take effect.
    /// </summary>
    public DateTimeOffset? ExpiresAt { get; init; }

    /// <summary>
    /// Human-readable restoration condition (e.g. a closed maintenance
    /// window). Evidence only — the reconciler never interprets free text;
    /// restoration happens via <see cref="ExpiresAt"/> or a terminal
    /// <see cref="Status"/>.
    /// </summary>
    public string? RestorationCondition { get; init; }
}

/// <summary>
/// Fail-closed validation for <see cref="ScaleDownInstruction"/>. An
/// instruction missing identity, authority or scope is not a weakened
/// instruction — it is not an instruction at all, and every consumer must
/// treat it as absent. Validation errors are returned, never thrown, so a
/// malformed file can be skipped and accounted for rather than guessed at.
/// </summary>
public static class ScaleInstructionValidator
{
    /// <summary>
    /// Validate an instruction. Returns the list of violations — an empty
    /// list means the instruction is enforceable.
    /// </summary>
    public static IReadOnlyList<string> Validate(ScaleDownInstruction? instruction)
    {
        if (instruction is null)
        {
            return ["instruction did not decode — not enforceable"];
        }

        var violations = new List<string>();

        if (string.IsNullOrWhiteSpace(instruction.InstructionId))
        {
            violations.Add("instructionId is required");
        }

        if (instruction.IssuedBy is null)
        {
            violations.Add("issuedBy (humanIdentity + authority) is required — an instruction without an issuer is not an instruction");
        }
        else
        {
            if (string.IsNullOrWhiteSpace(instruction.IssuedBy.HumanIdentity))
            {
                violations.Add("issuedBy.humanIdentity is required — scale-down authority is human-only");
            }
            if (string.IsNullOrWhiteSpace(instruction.IssuedBy.Authority))
            {
                violations.Add("issuedBy.authority is required — the human grant acted under must be recorded");
            }
        }

        if (string.IsNullOrWhiteSpace(instruction.AuthenticatedBy))
        {
            violations.Add("authenticatedBy is required — an unattributed instruction is not enforceable");
        }

        if (instruction.Scope is null)
        {
            violations.Add("scope is required — an instruction that binds nothing states nothing");
        }
        else
        {
            if (string.IsNullOrWhiteSpace(instruction.Scope.Selector))
            {
                violations.Add("scope.selector is required");
            }
            if (instruction.Scope.Kind == ScaleInstructionScopeKind.Workload
                && string.IsNullOrWhiteSpace(instruction.Scope.Namespace))
            {
                violations.Add("scope.namespace is required for workload scope");
            }
        }

        if (instruction.RequestedReplicas < 0)
        {
            violations.Add("requestedReplicas must be zero or greater");
        }

        if (string.IsNullOrWhiteSpace(instruction.Reason))
        {
            violations.Add("reason is required — every instruction carries its human-authored justification");
        }

        return violations;
    }

    /// <summary>Convenience predicate: the instruction has no violations.</summary>
    public static bool IsValid(ScaleDownInstruction? instruction) =>
        Validate(instruction).Count == 0;
}
