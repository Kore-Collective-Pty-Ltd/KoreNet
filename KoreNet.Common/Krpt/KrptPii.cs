using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Common.Krpt;

/// <summary>
/// PII protection for PII-classified triggers (the IDENTITY domain declares
/// dataClassification PII / auditClassification REGULATED).
///
/// The primary control is NON-EMISSION, enforced by <see cref="AssertNoRawSubject"/>:
/// a raw subject identifier must never reach an audit payload, log line or bus event.
/// <see cref="Reference"/> exists so an audit can still be correlated to its subject
/// without disclosing it.
/// </summary>
public static class KrptPii
{
    public const string Classification = "PII";

    /// <summary>Shortest value worth scanning for; below this, a match is noise rather than disclosure.</summary>
    internal const int MinimumSubjectLength = 8;

    private const string DomainSeparator = "korenet.krpt.pii.v1|";

    /// <summary>
    /// Stable pseudonym for a subject identifier, for correlation without disclosure.
    /// Deterministic, so the same subject correlates across audits.
    ///
    /// This is NOT a confidentiality control for low-entropy inputs: a digest of a short
    /// or guessable value (a national ID, a phone number) is recoverable by enumeration.
    /// It is safe for the high-entropy identifiers KRPT carries (KoreId, GUID-like entity
    /// ids). The control that actually protects PII is never emitting the raw value.
    /// </summary>
    public static string Reference(string? value)
    {
        if (string.IsNullOrEmpty(value))
        {
            return string.Empty;
        }

        var digest = SHA256.HashData(Encoding.UTF8.GetBytes(DomainSeparator + value));
        return "pii:" + Convert.ToHexString(digest)[..16].ToLowerInvariant();
    }

    /// <summary>
    /// Fail-closed guard: throws when a raw subject identifier from a PII-classified
    /// envelope survives into <paramref name="payload"/>.
    ///
    /// This is a detector rather than a convention because a convention is silently
    /// bypassed by any handler that forgets it.
    /// </summary>
    public static void AssertNoRawSubject(string? payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (string.IsNullOrEmpty(payload) || !IsPiiClassified(envelope))
        {
            return;
        }

        foreach (var (field, value) in Subjects(envelope))
        {
            if (value is { } subject && subject.Length >= MinimumSubjectLength &&
                payload.Contains(subject, StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a PII-classified audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    public static bool IsPiiClassified(KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        return string.Equals(envelope.DataClassification, Classification, StringComparison.Ordinal);
    }

    private static IEnumerable<(string Field, string? Value)> Subjects(KrptEnvelope envelope)
    {
        yield return (nameof(envelope.KoreId), envelope.KoreId);
        yield return (nameof(envelope.ActorId), envelope.ActorId);
        yield return (nameof(envelope.EntityId), envelope.EntityId);
    }
}
