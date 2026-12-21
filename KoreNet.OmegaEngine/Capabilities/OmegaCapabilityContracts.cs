namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// A certifiable capability's self-description — what the certification
/// registry records as the capability's identity and dependencies.
/// </summary>
public sealed record OmegaCapabilityDescriptor(
    string CapabilityId,
    string Name,
    string CertificationScope,
    IReadOnlyList<string> Dependencies,
    IReadOnlyDictionary<string, string> Contracts);

/// <summary>
/// The result of a capability's self-verification probe. The digest commits the
/// probe to the inputs it ran over — certification evidence must be attributable,
/// not asserted (certification store contract).
/// </summary>
public sealed record OmegaCapabilityProbe(
    string CapabilityId,
    bool Operational,
    IReadOnlyDictionary<string, string> DataPoints,
    IReadOnlyList<string> Findings,
    string EvidenceDigest);

/// <summary>
/// Implemented by each of the twenty Omega capabilities. A capability that
/// cannot run its self-verification reports Operational=false with the finding
/// — it does not silently pass.
/// </summary>
public interface IOmegaCapabilityService
{
    OmegaCapabilityDescriptor Descriptor { get; }

    /// <summary>
    /// Deterministic self-verification: the capability runs its own logic over
    /// a fixed input corpus and checks the invariants it claims. Proves the
    /// implementation actually executes; it does not assert production health.
    /// </summary>
    Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default);
}

/// <summary>Marker for capabilities that aggregate over the registry itself —
/// aggregates probe leaf capabilities only, never each other.</summary>
public interface IOmegaAggregateCapability : IOmegaCapabilityService
{
}

/// <summary>
/// Digest helper shared by capability probes — evidence items commit to their
/// inputs so a probe result cannot be detached from what it measured.
/// </summary>
public static class OmegaProbeDigest
{
    public static string Of(IEnumerable<string> parts)
    {
        var ordered = parts.OrderBy(p => p, StringComparer.Ordinal);
        var bytes = System.Text.Encoding.UTF8.GetBytes(string.Join("|", ordered));
        return Convert.ToHexString(
            System.Security.Cryptography.SHA256.HashData(bytes)).ToLowerInvariant();
    }

    /// <summary>True when the value is a 64-char lowercase-or-uppercase hex SHA-256 digest.</summary>
    public static bool IsSha256Hex(string? value) =>
        !string.IsNullOrEmpty(value) && value.Length == 64
        && value.All(Uri.IsHexDigit);
}
