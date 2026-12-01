// AcceptancePackage.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
// Invariant: sections asserting licences or certifications require a non-empty EvidenceRef

using System;
using System.Collections.Generic;

namespace Common.Fabric.BankAcceptance.Models;

/// <summary>
/// Typed section identifiers for a tailored bank acceptance package. The package is the
/// institution-facing onboarding dossier assembled for a specific bank.
/// </summary>
public enum AcceptancePackageSectionType
{
    /// <summary>Engagement introduction and intent.</summary>
    Introduction,

    /// <summary>Legal entity information for the institution.</summary>
    LegalEntityInfo,

    /// <summary>Verified licences held by KoreNet / the platform — requires evidence.</summary>
    VerifiedLicenses,

    /// <summary>Product overview.</summary>
    ProductOverview,

    /// <summary>Platform architecture overview.</summary>
    ArchitectureOverview,

    /// <summary>Proposed integration approach for the institution.</summary>
    IntegrationProposal,

    /// <summary>Deployment options offered.</summary>
    DeploymentOptions,

    /// <summary>Security architecture — asserts certifications, requires evidence.</summary>
    SecurityArchitecture,

    /// <summary>Identity framework (KoreID / LICK posture).</summary>
    IdentityFramework,

    /// <summary>Data protection posture — asserts certifications, requires evidence.</summary>
    DataProtection,

    /// <summary>Operational resilience posture.</summary>
    OperationalResilience,

    /// <summary>Audit architecture — asserts audit certifications, requires evidence.</summary>
    AuditArchitecture,

    /// <summary>Settlement capabilities.</summary>
    SettlementCapabilities,

    /// <summary>Reconciliation model.</summary>
    ReconciliationModel,

    /// <summary>Service levels offered.</summary>
    ServiceLevels,

    /// <summary>Incident response model.</summary>
    IncidentResponse,

    /// <summary>Disaster recovery posture.</summary>
    DisasterRecovery,

    /// <summary>Commercial terms proposed.</summary>
    CommercialTerms,

    /// <summary>Responsibility split between KoreNet and the institution.</summary>
    Responsibilities,

    /// <summary>Test methodology for integration sign-off.</summary>
    TestMethodology,

    /// <summary>Approvals required from the institution.</summary>
    RequiredApprovals,

    /// <summary>Technical readiness checklist.</summary>
    TechnicalChecklist,

    /// <summary>Go-live checklist.</summary>
    GoLiveChecklist
}

/// <summary>
/// Sections whose content asserts licences, regulatory standing, or third-party
/// certifications. When such a section is <see cref="AcceptancePackageSection.Included"/>
/// it must carry a non-empty <see cref="AcceptancePackageSection.EvidenceRef"/> — the
/// builder enforces this and reports gaps rather than silently shipping unverifiable
/// claims.
/// </summary>
public static class AcceptancePackageSections
{
    private static readonly HashSet<AcceptancePackageSectionType> EvidenceRequired = new()
    {
        AcceptancePackageSectionType.LegalEntityInfo,
        AcceptancePackageSectionType.VerifiedLicenses,
        AcceptancePackageSectionType.SecurityArchitecture,
        AcceptancePackageSectionType.DataProtection,
        AcceptancePackageSectionType.AuditArchitecture
    };

    /// <summary>All defined section types, in package order.</summary>
    public static IReadOnlyList<AcceptancePackageSectionType> All { get; } =
        (AcceptancePackageSectionType[])Enum.GetValues(typeof(AcceptancePackageSectionType));

    /// <summary>
    /// True when a section of this type asserts licences or certifications and therefore
    /// requires a non-empty evidence reference whenever it is included.
    /// </summary>
    public static bool RequiresEvidence(AcceptancePackageSectionType type) => EvidenceRequired.Contains(type);
}

/// <summary>One section of a tailored acceptance package.</summary>
public sealed record AcceptancePackageSection
{
    /// <summary>Typed identifier of the section.</summary>
    public required AcceptancePackageSectionType Type { get; init; }

    /// <summary>Display title.</summary>
    public required string Title { get; init; }

    /// <summary>
    /// Reference to the section's rendered content (document key, artefact id, URI).
    /// Required when <see cref="Included"/> is true.
    /// </summary>
    public string? ContentRef { get; init; }

    /// <summary>True when the section is included in the package.</summary>
    public required bool Included { get; init; }

    /// <summary>
    /// Evidence backing the section's claims. Mandatory for sections covered by
    /// <see cref="AcceptancePackageSections.RequiresEvidence"/>.
    /// </summary>
    public string? EvidenceRef { get; init; }
}

/// <summary>The tailored onboarding package generated for one institution.</summary>
public sealed record AcceptancePackage
{
    /// <summary>Unique package identifier.</summary>
    public required string PackageId { get; init; }

    /// <summary>Institution the package was built for.</summary>
    public required string InstitutionId { get; init; }

    /// <summary>UTC generation timestamp.</summary>
    public required DateTimeOffset GeneratedAtUtc { get; init; }

    /// <summary>Sections in package order.</summary>
    public required IReadOnlyList<AcceptancePackageSection> Sections { get; init; }
}

/// <summary>One validation gap found in a built package.</summary>
public sealed record PackageEvidenceGap
{
    /// <summary>The section the gap applies to.</summary>
    public required AcceptancePackageSectionType Section { get; init; }

    /// <summary>Human-readable explanation of the gap.</summary>
    public required string Reason { get; init; }
}

/// <summary>Validation outcome for a built package.</summary>
public sealed record AcceptancePackageValidationResult
{
    /// <summary>True when no blocking gaps were found.</summary>
    public required bool IsValid { get; init; }

    /// <summary>Blocking gaps — evidence or content missing on included sections.</summary>
    public required IReadOnlyList<PackageEvidenceGap> Gaps { get; init; }

    /// <summary>
    /// Section types not present in the package at all. Informational — a package may
    /// legitimately omit sections — surfaced so callers can see coverage.
    /// </summary>
    public required IReadOnlyList<AcceptancePackageSectionType> MissingSectionTypes { get; init; }
}

/// <summary>
/// Result of building a package. The package is always returned as built; publishability
/// is governed by <see cref="AcceptancePackageValidationResult.IsValid"/> — an invalid
/// package must not be presented to an institution.
/// </summary>
public sealed record AcceptancePackageBuildResult
{
    /// <summary>The built package.</summary>
    public required AcceptancePackage Package { get; init; }

    /// <summary>Validation outcome for the built package.</summary>
    public required AcceptancePackageValidationResult Validation { get; init; }

    /// <summary>True only when the package passed validation and may be delivered.</summary>
    public bool IsPublishable => Validation.IsValid;
}
