using KoreNet.AzureSql.Entities.Omega;
using Ev = KoreNet.AzureSql.Entities.Evidence;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Retention classes for certification evidence (directive §8): certification
/// decays when its evidence does, and evidence that never expires can never
/// decay. Every ingested item therefore carries an expiry — caller-specified
/// when the producer declares one, otherwise the default for its class.
/// </summary>
/// <remarks>
/// The classes follow how fast the underlying observation goes stale:
///
///   CONTINUOUS (24h)   — signals regenerated continuously by machinery:
///                        self-probes, runtime health, operational monitoring.
///                        A day-old health signal says nothing about now, and
///                        the next sweep replaces it long before it lapses.
///   SCAN (30d)         — security scans. The vulnerability landscape moves
///                        daily; a scan older than a month is evidence about
///                        an image nobody runs any more.
///   HORIZON (90d)      — certification-grade evidence. Aligned with the
///                        worker's reassessment horizon: a certified capability
///                        faces hard re-derivation inside 90 days, so evidence
///                        older than that must not be what the decision stands
///                        on.
///
/// A caller-specified expiry is honoured as submitted: the producer is the
/// party attesting to how long its observation holds, and the boundary already
/// authenticates producers by role. The default only applies where the
/// producer declared nothing — silence can no longer mean immortality.
/// </remarks>
public static class OmegaEvidenceRetention
{
    /// <summary>Continuously regenerated machine signals.</summary>
    public static readonly TimeSpan ContinuousSignal = TimeSpan.FromHours(24);

    /// <summary>Security scan freshness.</summary>
    public static readonly TimeSpan ScanFreshness = TimeSpan.FromDays(30);

    /// <summary>Certification-grade evidence, aligned with the reassessment horizon.</summary>
    public static readonly TimeSpan CertificationHorizon = TimeSpan.FromDays(90);

    /// <summary>
    /// Resolve the expiry for an ingested evidence item. Caller-specified
    /// expiry wins; otherwise the retention class of the evidence applies,
    /// measured from when the evidence was <em>issued</em> — freshness is a
    /// property of the observation, not of when it reached the store.
    /// </summary>
    public static DateTimeOffset Resolve(
        string evidenceType,
        string scope,
        string provenance,
        DateTimeOffset issuedAt,
        DateTimeOffset? requested)
    {
        if (requested is not null)
        {
            return requested.Value;
        }

        return issuedAt + Classify(evidenceType, scope, provenance);
    }

    /// <summary>The retention class for an evidence item.</summary>
    public static TimeSpan Classify(string evidenceType, string scope, string provenance)
    {
        if (string.Equals(scope, OmegaSelfProbe.EvidenceScope, StringComparison.Ordinal)
            && provenance == Ev.EvidenceProvenance.InternalGenerated)
        {
            return ContinuousSignal;
        }

        return evidenceType switch
        {
            OmegaEvidenceType.RuntimeHealth or OmegaEvidenceType.OperationalMonitoring
                => ContinuousSignal,
            OmegaEvidenceType.SecurityScan => ScanFreshness,
            _ => CertificationHorizon,
        };
    }
}
