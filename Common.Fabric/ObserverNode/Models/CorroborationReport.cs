// CorroborationReport.cs
// Observer Node evidence tier — corroboration verdict models.
// Reports classify how much genuine independence exists behind a subject's
// evidence; they never promote state or move money. An internal projection
// or agent self-report can never manufacture an Independent verdict.

using System.Collections.Generic;

namespace Common.Fabric.ObserverNode.Models;

/// <summary>
/// Verdict on the independence of the evidence behind a subject.
/// </summary>
public enum CorroborationVerdict
{
    /// <summary>
    /// At least two distinct EXTERNAL provenance classes corroborate the
    /// subject, including <see cref="ProvenanceClass.BankOriginated"/>. An
    /// independent observer record plus a bank-originated record is the
    /// minimum honest signal; internal classes never upgrade a verdict.
    /// </summary>
    Independent,

    /// <summary>
    /// Evidence exists but only from a single effective external origin —
    /// e.g. one bank record alone, bank + internal projection, or observer
    /// records with no bank-originated assertion.
    /// </summary>
    SingleSource,

    /// <summary>
    /// Every record is internal — <see cref="ProvenanceClass.InternalProjection"/>
    /// and/or <see cref="ProvenanceClass.AgentSelfReport"/> only. No external
    /// observation exists at all.
    /// </summary>
    InternalOnly,

    /// <summary>
    /// Two observations of the same subject disagree on a normative fact
    /// (e.g. one says "settled", another says "rejected"). Conflict takes
    /// precedence over every other verdict — conflicting evidence is never
    /// silently resolved.
    /// </summary>
    Conflicting,
}

/// <summary>
/// A disagreement between two observations on the same normative fact key.
/// </summary>
/// <param name="FactKey">The comparable fact key the records disagree on.</param>
/// <param name="First">The first (earlier-captured) observation.</param>
/// <param name="Second">The disagreeing observation.</param>
/// <param name="FirstValue">Value asserted by <paramref name="First"/>.</param>
/// <param name="SecondValue">Value asserted by <paramref name="Second"/>.</param>
public sealed record CorroborationConflict(
    string FactKey,
    ObservedEvidence First,
    ObservedEvidence Second,
    string FirstValue,
    string SecondValue);

/// <summary>
/// The corroboration picture for one subject: every observation held against
/// it, which provenance classes are present, which classes actually
/// corroborate an independent origin, any detected conflicts, and the
/// resulting <see cref="CorroborationVerdict"/>.
/// </summary>
/// <param name="SubjectRef">The subject the report covers.</param>
/// <param name="Verdict">The independence verdict.</param>
/// <param name="Observations">All observations held for the subject.</param>
/// <param name="ProvenanceClassesPresent">
/// Distinct provenance classes across all observations.
/// </param>
/// <param name="CorroboratingProvenanceClasses">
/// Distinct provenance classes that participate in at least one
/// corroborating pair (independent origins agreeing).
/// </param>
/// <param name="Conflicts">All detected normative-fact disagreements.</param>
public sealed record CorroborationReport(
    string SubjectRef,
    CorroborationVerdict Verdict,
    IReadOnlyList<ObservedEvidence> Observations,
    IReadOnlyList<ProvenanceClass> ProvenanceClassesPresent,
    IReadOnlyList<ProvenanceClass> CorroboratingProvenanceClasses,
    IReadOnlyList<CorroborationConflict> Conflicts);
