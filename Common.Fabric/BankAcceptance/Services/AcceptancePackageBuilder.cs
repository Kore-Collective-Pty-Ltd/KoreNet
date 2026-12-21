// AcceptancePackageBuilder.cs
// Version 7.7.7 - Survivable Financial Operating System
// GBAAF: KoreNet Global Bank Acceptance and Activation Factory
// Invariant: a package asserting licences/certifications without evidence is not publishable —
// gaps are reported, never silently shipped.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;

namespace Common.Fabric.BankAcceptance.Services;

/// <summary>
/// Builds tailored <see cref="AcceptancePackage"/> instances from an
/// <see cref="IAcceptancePackageSectionProvider"/> and validates them. Validation is
/// fail-closed on evidence: any included section whose type asserts licences or
/// certifications (<see cref="AcceptancePackageSections.RequiresEvidence"/>) without a
/// non-empty <see cref="AcceptancePackageSection.EvidenceRef"/> is reported as a gap, and
/// the package is marked not publishable.
/// </summary>
public sealed class AcceptancePackageBuilder : IAcceptancePackageBuilder
{
    private readonly IAcceptancePackageSectionProvider _sectionProvider;
    private readonly Func<DateTimeOffset> _clock;

    /// <summary>
    /// Creates the builder.
    /// </summary>
    /// <param name="sectionProvider">Source of tailored package sections.</param>
    /// <param name="clock">Injectable clock; defaults to <see cref="DateTimeOffset.UtcNow"/>.</param>
    public AcceptancePackageBuilder(
        IAcceptancePackageSectionProvider sectionProvider,
        Func<DateTimeOffset>? clock = null)
    {
        _sectionProvider = sectionProvider ?? throw new ArgumentNullException(nameof(sectionProvider));
        _clock = clock ?? (() => DateTimeOffset.UtcNow);
    }

    /// <inheritdoc />
    public async Task<AcceptancePackageBuildResult> BuildAsync(string institutionId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(institutionId);

        var provided = await _sectionProvider.GetSectionsAsync(institutionId, ct).ConfigureAwait(false)
            ?? Array.Empty<AcceptancePackageSection>();

        // Deterministic package order: the canonical section-type order, then any
        // duplicate-typed sections appended stably.
        var canonicalOrder = AcceptancePackageSections.All
            .Select((type, index) => (type, index))
            .ToDictionary(x => x.type, x => x.index);
        var sections = provided
            .OrderBy(s => canonicalOrder.GetValueOrDefault(s.Type, int.MaxValue))
            .ToList();

        var package = new AcceptancePackage
        {
            PackageId = $"gbaaf-pkg-{institutionId}-{Guid.NewGuid():N}",
            InstitutionId = institutionId,
            GeneratedAtUtc = _clock(),
            Sections = sections
        };

        var validation = Validate(sections);
        return new AcceptancePackageBuildResult
        {
            Package = package,
            Validation = validation
        };
    }

    private static AcceptancePackageValidationResult Validate(IReadOnlyList<AcceptancePackageSection> sections)
    {
        var gaps = new List<PackageEvidenceGap>();

        foreach (var section in sections)
        {
            if (!section.Included)
            {
                continue;
            }

            if (string.IsNullOrWhiteSpace(section.ContentRef))
            {
                gaps.Add(new PackageEvidenceGap
                {
                    Section = section.Type,
                    Reason = $"Included section '{section.Type}' has no ContentRef."
                });
            }

            if (AcceptancePackageSections.RequiresEvidence(section.Type) &&
                string.IsNullOrWhiteSpace(section.EvidenceRef))
            {
                gaps.Add(new PackageEvidenceGap
                {
                    Section = section.Type,
                    Reason = $"Section '{section.Type}' asserts licences/certifications and requires a non-empty EvidenceRef."
                });
            }
        }

        var present = new HashSet<AcceptancePackageSectionType>(sections.Select(s => s.Type));
        var missing = AcceptancePackageSections.All
            .Where(t => !present.Contains(t))
            .ToList();

        return new AcceptancePackageValidationResult
        {
            IsValid = gaps.Count == 0,
            Gaps = gaps,
            MissingSectionTypes = missing
        };
    }
}
