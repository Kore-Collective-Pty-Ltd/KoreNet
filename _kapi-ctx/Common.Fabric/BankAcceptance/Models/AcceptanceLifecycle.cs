// AcceptanceLifecycle.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
// Invariant: no institution may be asserted as accepted/approved without bank-originated evidence

using System;
using System.Collections.Generic;

namespace Common.Fabric.BankAcceptance.Models;

/// <summary>
/// Institution engagement lifecycle for the Global Bank Acceptance and Activation Factory
/// (GBAAF). The sequential path is fixed and ordered; no state may be skipped:
/// <para>
/// BankDiscovered → BankQualified → RelationshipIdentified → EngagementPrepared →
/// ContactAuthorized → EngagementInitiated → BankResponseReceived → TechnicalReview →
/// LegalReview → SecurityReview → CommercialReview → ParticipationApproved →
/// IntegrationAgreementExecuted → CredentialsProvisioned → NetworkApproved →
/// HandshakeCompleted → NodeEnrolled → IntegrationTested → ProductionApproved →
/// BankActivated → OperationsAccepted → ContinuouslyMonitored.
/// </para>
/// <para>
/// <see cref="BankDeclined"/> is terminal and reachable only from states strictly before
/// <see cref="ParticipationApproved"/>. <see cref="EngagementSuspended"/> is non-terminal
/// and resumes to the state the engagement held at suspension.
/// </para>
/// </summary>
public enum AcceptanceLifecycleState
{
    /// <summary>Institution identified as a candidate participant.</summary>
    BankDiscovered,

    /// <summary>Institution passes initial qualification screening.</summary>
    BankQualified,

    /// <summary>A named relationship owner at the institution is identified.</summary>
    RelationshipIdentified,

    /// <summary>The tailored engagement package and outreach plan are prepared.</summary>
    EngagementPrepared,

    /// <summary>Outreach to the identified contact is authorized.</summary>
    ContactAuthorized,

    /// <summary>First formal engagement contact has been made.</summary>
    EngagementInitiated,

    /// <summary>The institution has responded to the engagement.</summary>
    BankResponseReceived,

    /// <summary>Technical review of the institution's integration posture.</summary>
    TechnicalReview,

    /// <summary>Legal review of participation and agreement terms.</summary>
    LegalReview,

    /// <summary>Security review of the institution's controls and KoreNet's exposure.</summary>
    SecurityReview,

    /// <summary>Commercial review of terms, pricing, and responsibilities.</summary>
    CommercialReview,

    /// <summary>Institution participation approved. Requires bank-originated evidence.</summary>
    ParticipationApproved,

    /// <summary>Integration agreement executed by both parties.</summary>
    IntegrationAgreementExecuted,

    /// <summary>Credentials and identity material provisioned for the institution.</summary>
    CredentialsProvisioned,

    /// <summary>Network-level approval for connectivity granted.</summary>
    NetworkApproved,

    /// <summary>Network handshake between institution and KoreNet completed.</summary>
    HandshakeCompleted,

    /// <summary>Institution node enrolled into the mesh.</summary>
    NodeEnrolled,

    /// <summary>End-to-end integration testing passed.</summary>
    IntegrationTested,

    /// <summary>Production use approved for the institution.</summary>
    ProductionApproved,

    /// <summary>Institution activated on production rails.</summary>
    BankActivated,

    /// <summary>Operations handover accepted by the operating team.</summary>
    OperationsAccepted,

    /// <summary>Steady state — the institution is continuously monitored.</summary>
    ContinuouslyMonitored,

    /// <summary>Terminal state — the institution declined or was disqualified. Irreversible.</summary>
    BankDeclined,

    /// <summary>Non-terminal hold — resumes to the state held at suspension.</summary>
    EngagementSuspended
}

/// <summary>
/// Ordered transition table for <see cref="AcceptanceLifecycleState"/>. The allowed
/// transitions are encoded explicitly: forward progression is strictly one state at a
/// time along <see cref="SequentialPath"/>; decline and suspension are governed by
/// <see cref="CanDeclineFrom"/> and <see cref="CanSuspendFrom"/>. Resumption is not a
/// transition on this table — the engine restores the recorded pre-suspension state.
/// </summary>
public static class AcceptanceLifecycle
{
    private static readonly AcceptanceLifecycleState[] SequentialPathArray =
    {
        AcceptanceLifecycleState.BankDiscovered,
        AcceptanceLifecycleState.BankQualified,
        AcceptanceLifecycleState.RelationshipIdentified,
        AcceptanceLifecycleState.EngagementPrepared,
        AcceptanceLifecycleState.ContactAuthorized,
        AcceptanceLifecycleState.EngagementInitiated,
        AcceptanceLifecycleState.BankResponseReceived,
        AcceptanceLifecycleState.TechnicalReview,
        AcceptanceLifecycleState.LegalReview,
        AcceptanceLifecycleState.SecurityReview,
        AcceptanceLifecycleState.CommercialReview,
        AcceptanceLifecycleState.ParticipationApproved,
        AcceptanceLifecycleState.IntegrationAgreementExecuted,
        AcceptanceLifecycleState.CredentialsProvisioned,
        AcceptanceLifecycleState.NetworkApproved,
        AcceptanceLifecycleState.HandshakeCompleted,
        AcceptanceLifecycleState.NodeEnrolled,
        AcceptanceLifecycleState.IntegrationTested,
        AcceptanceLifecycleState.ProductionApproved,
        AcceptanceLifecycleState.BankActivated,
        AcceptanceLifecycleState.OperationsAccepted,
        AcceptanceLifecycleState.ContinuouslyMonitored
    };

    private static readonly Dictionary<AcceptanceLifecycleState, AcceptanceLifecycleState> SequentialNext =
        BuildSequentialNext();

    /// <summary>The fixed, ordered sequential lifecycle path.</summary>
    public static IReadOnlyList<AcceptanceLifecycleState> SequentialPath => SequentialPathArray;

    /// <summary>
    /// Position of a state on the sequential path, or -1 for off-path states
    /// (<see cref="AcceptanceLifecycleState.BankDeclined"/>,
    /// <see cref="AcceptanceLifecycleState.EngagementSuspended"/>).
    /// </summary>
    public static int Ordinal(AcceptanceLifecycleState state) => Array.IndexOf(SequentialPathArray, state);

    /// <summary>True when the state lies on the sequential path.</summary>
    public static bool IsSequentialState(AcceptanceLifecycleState state) => Ordinal(state) >= 0;

    /// <summary>True only for <see cref="AcceptanceLifecycleState.BankDeclined"/> — the irreversible terminal state.</summary>
    public static bool IsTerminal(AcceptanceLifecycleState state) => state == AcceptanceLifecycleState.BankDeclined;

    /// <summary>
    /// The single legal forward successor of a sequential state, or null when the state
    /// has no successor (<see cref="AcceptanceLifecycleState.ContinuouslyMonitored"/>) or
    /// is off-path.
    /// </summary>
    public static AcceptanceLifecycleState? NextState(AcceptanceLifecycleState state) =>
        SequentialNext.TryGetValue(state, out var next) ? next : null;

    /// <summary>
    /// True only when <paramref name="to"/> is the immediate sequential successor of
    /// <paramref name="from"/>. Any skipped, repeated, or backward target is illegal.
    /// </summary>
    public static bool IsLegalSequentialTransition(AcceptanceLifecycleState from, AcceptanceLifecycleState to) =>
        SequentialNext.TryGetValue(from, out var next) && next == to;

    /// <summary>
    /// Decline is reachable from any state strictly before
    /// <see cref="AcceptanceLifecycleState.ParticipationApproved"/>. Once participation
    /// has been approved on bank-originated evidence, the engagement can no longer be
    /// declined through this machine.
    /// </summary>
    public static bool CanDeclineFrom(AcceptanceLifecycleState state) =>
        IsSequentialState(state) && Ordinal(state) < Ordinal(AcceptanceLifecycleState.ParticipationApproved);

    /// <summary>
    /// Suspension is permitted from any state except the terminal
    /// <see cref="AcceptanceLifecycleState.BankDeclined"/> and
    /// <see cref="AcceptanceLifecycleState.EngagementSuspended"/> itself.
    /// </summary>
    public static bool CanSuspendFrom(AcceptanceLifecycleState state) =>
        state != AcceptanceLifecycleState.BankDeclined &&
        state != AcceptanceLifecycleState.EngagementSuspended;

    /// <summary>
    /// True for every state at or beyond <see cref="AcceptanceLifecycleState.ParticipationApproved"/>.
    /// Transitions into these states assert institutional acceptance and therefore
    /// require a non-empty bank-originated evidence reference.
    /// </summary>
    public static bool RequiresBankEvidence(AcceptanceLifecycleState target) =>
        IsSequentialState(target) && Ordinal(target) >= Ordinal(AcceptanceLifecycleState.ParticipationApproved);

    private static Dictionary<AcceptanceLifecycleState, AcceptanceLifecycleState> BuildSequentialNext()
    {
        var table = new Dictionary<AcceptanceLifecycleState, AcceptanceLifecycleState>(SequentialPathArray.Length - 1);
        for (var i = 0; i < SequentialPathArray.Length - 1; i++)
        {
            table[SequentialPathArray[i]] = SequentialPathArray[i + 1];
        }

        return table;
    }
}
