using System.Diagnostics.CodeAnalysis;
using KoreNation.Genesis.Module.Enums;

namespace KoreNation.Genesis.Module.Domain;

/// <summary>
/// A registered participant in the KoreNation ecosystem.
///
/// Invariants:
///   - KoreId is the canonical identifier — set at registration, never changed.
///   - EnrollmentState advances strictly through the enrollment pipeline.
///   - Role determines what the participant can authorize within the system.
///   - CertificateThumbprint is required before state can advance to CERTIFIED.
///   - PII (name, email) is stored here only; all audit logs use KoreId.
///
/// Threat assumptions:
///   - This record may be persisted to regulated storage and inspected by auditors.
///   - CertificateThumbprint is a public key thumbprint — not a secret.
///   - Do not store raw credentials, passwords, or private keys here.
/// </summary>
public sealed class KoreNationParticipant
{
    /// <summary>Stable unique database ID for this participant record.</summary>
    public Guid Id { get; init; } = Guid.NewGuid();

    /// <summary>
    /// KoreID — canonical identity across all KoreNet services.
    /// Format: KID-{ROLE_PREFIX}-{YYYYMMDD}-{8HEX}
    /// Set at registration; immutable.
    /// </summary>
    public required string KoreId { get; init; }

    /// <summary>Human-readable display name. May be a legal entity name or individual name.</summary>
    public required string DisplayName { get; init; }

    /// <summary>Role in the KoreNation ecosystem.</summary>
    public required ParticipantRole Role { get; init; }

    /// <summary>Current enrollment state.</summary>
    public ParticipantEnrollmentState EnrollmentState { get; private set; } = ParticipantEnrollmentState.PENDING_REGISTRATION;

    /// <summary>
    /// Certificate thumbprint (SHA-256 hex of the DER-encoded public certificate).
    /// Must be set before CERTIFIED state can be reached.
    /// This is NOT a secret — it's a public key fingerprint.
    /// </summary>
    public string? CertificateThumbprint { get; private set; }

    /// <summary>KoreID module used for identity verification. Set at KYC_VERIFIED.</summary>
    public string? KoreIdVerificationRef { get; private set; }

    /// <summary>Genesis context this participant is enrolled in.</summary>
    public required string GenesisContextId { get; init; }

    /// <summary>When this participant was first registered.</summary>
    public DateTimeOffset RegisteredAtUtc { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>When this participant was last updated.</summary>
    public DateTimeOffset LastModifiedAtUtc { get; private set; } = DateTimeOffset.UtcNow;

    /// <summary>Reason for the most recent state change. For audit trail.</summary>
    public string? LastStateChangeReason { get; private set; }

    /// <summary>KoreId of the principal that authorized the most recent state change.</summary>
    public string? LastModifiedByKoreId { get; private set; }

    // ── Enrollment state machine ─────────────────────────────────────────────

    private static readonly IReadOnlyDictionary<ParticipantEnrollmentState, IReadOnlySet<ParticipantEnrollmentState>> ValidTransitions =
        new Dictionary<ParticipantEnrollmentState, IReadOnlySet<ParticipantEnrollmentState>>
        {
            [ParticipantEnrollmentState.PENDING_REGISTRATION] = new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.REGISTERED },
            [ParticipantEnrollmentState.REGISTERED]           = new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.PENDING_KYC, ParticipantEnrollmentState.REVOKED },
            [ParticipantEnrollmentState.PENDING_KYC]          = new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.KYC_VERIFIED, ParticipantEnrollmentState.REVOKED },
            [ParticipantEnrollmentState.KYC_VERIFIED]         = new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.PENDING_CERTIFICATION, ParticipantEnrollmentState.REVOKED },
            [ParticipantEnrollmentState.PENDING_CERTIFICATION]= new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.CERTIFIED, ParticipantEnrollmentState.REVOKED },
            [ParticipantEnrollmentState.CERTIFIED]            = new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.ACTIVE, ParticipantEnrollmentState.REVOKED },
            [ParticipantEnrollmentState.ACTIVE]               = new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.SUSPENDED, ParticipantEnrollmentState.REVOKED },
            [ParticipantEnrollmentState.SUSPENDED]            = new HashSet<ParticipantEnrollmentState> { ParticipantEnrollmentState.ACTIVE, ParticipantEnrollmentState.REVOKED },
            [ParticipantEnrollmentState.REVOKED]              = new HashSet<ParticipantEnrollmentState>() // terminal
        };

    /// <summary>
    /// Advances the enrollment state. Validates the transition is legal.
    /// </summary>
    /// <exception cref="InvalidOperationException">If the transition is not permitted.</exception>
    public void AdvanceEnrollment(
        ParticipantEnrollmentState newState,
        string authorizedByKoreId,
        string reason,
        string? certificateThumbprint = null,
        string? koreIdVerificationRef = null)
    {
        if (string.IsNullOrWhiteSpace(authorizedByKoreId))
            throw new ArgumentException("Authorizing KoreId is required.", nameof(authorizedByKoreId));
        if (string.IsNullOrWhiteSpace(reason))
            throw new ArgumentException("Reason is required.", nameof(reason));

        if (!ValidTransitions.TryGetValue(EnrollmentState, out var allowed) || !allowed.Contains(newState))
            throw new InvalidOperationException(
                $"Illegal enrollment transition for participant {KoreId}: {EnrollmentState} → {newState}.");

        // Certificate is required before CERTIFIED
        if (newState == ParticipantEnrollmentState.CERTIFIED)
        {
            var thumbprint = certificateThumbprint ?? CertificateThumbprint;
            if (string.IsNullOrWhiteSpace(thumbprint))
                throw new InvalidOperationException(
                    $"CertificateThumbprint must be set before participant {KoreId} can be CERTIFIED.");
            CertificateThumbprint = thumbprint;
        }

        if (koreIdVerificationRef is not null)
            KoreIdVerificationRef = koreIdVerificationRef;

        EnrollmentState = newState;
        LastModifiedByKoreId = authorizedByKoreId;
        LastStateChangeReason = reason;
        LastModifiedAtUtc = DateTimeOffset.UtcNow;
    }

    /// <summary>Whether this participant is ready to participate in genesis launch.</summary>
    public bool IsReadyForLaunch =>
        EnrollmentState == ParticipantEnrollmentState.ACTIVE &&
        CertificateThumbprint is not null;

    // ── Persistence restore ───────────────────────────────────────────────────

    /// <summary>Restores a <see cref="KoreNationParticipant"/> from persisted state without triggering state machine logic.</summary>
    public static KoreNationParticipant Restore(
        Guid id,
        string koreId,
        string displayName,
        ParticipantRole role,
        ParticipantEnrollmentState enrollmentState,
        string? certificateThumbprint,
        string? koreIdVerificationRef,
        string genesisContextId,
        DateTimeOffset registeredAtUtc,
        DateTimeOffset lastModifiedAtUtc,
        string? lastStateChangeReason,
        string? lastModifiedByKoreId)
    {
        return new KoreNationParticipant(id, koreId, displayName, role, enrollmentState,
            certificateThumbprint, koreIdVerificationRef, genesisContextId,
            registeredAtUtc, lastModifiedAtUtc, lastStateChangeReason, lastModifiedByKoreId);
    }

    /// <summary>Public parameterless constructor for object-initializer syntax. Required members must be set by the caller.</summary>
    public KoreNationParticipant() { }

    [SetsRequiredMembers]
    private KoreNationParticipant(
        Guid id,
        string koreId,
        string displayName,
        ParticipantRole role,
        ParticipantEnrollmentState enrollmentState,
        string? certificateThumbprint,
        string? koreIdVerificationRef,
        string genesisContextId,
        DateTimeOffset registeredAtUtc,
        DateTimeOffset lastModifiedAtUtc,
        string? lastStateChangeReason,
        string? lastModifiedByKoreId)
    {
        Id = id;
        KoreId = koreId;
        DisplayName = displayName;
        Role = role;
        EnrollmentState = enrollmentState;
        CertificateThumbprint = certificateThumbprint;
        KoreIdVerificationRef = koreIdVerificationRef;
        GenesisContextId = genesisContextId;
        RegisteredAtUtc = registeredAtUtc;
        LastModifiedAtUtc = lastModifiedAtUtc;
        LastStateChangeReason = lastStateChangeReason;
        LastModifiedByKoreId = lastModifiedByKoreId;
    }
}

/// <summary>
/// The canonical launch manifest for KoreNation.
/// Defines all required participants that must be enrolled before LIVE state can be reached.
///
/// This is the source of truth for who participates in the genesis.
/// Hard-coded required participants reflect the founding architecture:
///   - Bryan Maiden (Commander) — system architect and commander-in-chief
///   - Life — sovereign life participant
///   - Laure — sovereign life participant
///   - GBCC Ops — Global Banking Clearing and Compliance operations
///   - KORS — Go-Live coordination module
///   - Sentinel — Monitoring, escalation, and transcendental audit
/// </summary>
public static class KoreNationLaunchManifest
{
    /// <summary>
    /// Minimum required participants for launch.
    /// Every entry in this list must be ACTIVE before PARTICIPANTS_ENROLLED can be entered.
    /// </summary>
    public static readonly IReadOnlyList<RequiredParticipantSpec> RequiredParticipants =
        new List<RequiredParticipantSpec>
        {
            new(
                CanonicalName: "Bryan Maiden",
                Role: ParticipantRole.COMMANDER,
                Description: "System commander, principal architect, multi-sig signatory #1.",
                KoreIdPrefix: "KID-CMD"
            ),
            new(
                CanonicalName: "Life",
                Role: ParticipantRole.LIFE,
                Description: "Sovereign life participant — founding member of KoreNation.",
                KoreIdPrefix: "KID-LIFE"
            ),
            new(
                CanonicalName: "Laure",
                Role: ParticipantRole.LAURE,
                Description: "Sovereign life participant — founding member of KoreNation.",
                KoreIdPrefix: "KID-LAURE"
            ),
            new(
                CanonicalName: "GBCC Ops",
                Role: ParticipantRole.GBCC_OPS,
                Description: "Global Banking Clearing and Compliance — cross-border corridor operations.",
                KoreIdPrefix: "KID-GBCC"
            ),
            new(
                CanonicalName: "KORS",
                Role: ParticipantRole.KORS,
                Description: "KORS Go-Live coordination — corridor activation and autonomous handover.",
                KoreIdPrefix: "KID-KORS"
            ),
            new(
                CanonicalName: "Sentinel",
                Role: ParticipantRole.SENTINEL,
                Description: "Sentinel — real-time monitoring, escalation engine, and transcendental audit authority.",
                KoreIdPrefix: "KID-SNTNL"
            )
        }.AsReadOnly();

    /// <summary>Minimum required corridors for CORRIDORS_ACTIVE to be reached.</summary>
    public static readonly IReadOnlyList<RequiredCorridorSpec> RequiredCorridors =
        new List<RequiredCorridorSpec>
        {
            new(CorridorType.SATOSHI_SETTLEMENT, "Primary S.A.T.O.S.H.I. settlement corridor"),
            new(CorridorType.SWIFT_MX, "ISO 20022 SWIFT MX messaging corridor"),
            new(CorridorType.GOVERNANCE, "Governance and audit data corridor")
        }.AsReadOnly();
}

/// <summary>Specification for a required participant in the launch manifest.</summary>
public sealed record RequiredParticipantSpec(
    string CanonicalName,
    ParticipantRole Role,
    string Description,
    string KoreIdPrefix
);

/// <summary>Specification for a required corridor in the launch manifest.</summary>
public sealed record RequiredCorridorSpec(
    CorridorType Type,
    string Description
);
