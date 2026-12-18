namespace KoreNetMobileApp.Services;

/// <summary>
/// Device-integrity signals (root/jailbreak indicators) reported as risk
/// telemetry. Per OWASP MASVS guidance this is a SIGNAL, never a sole control:
/// a "clean" result proves nothing, and a "rooted" result must not silently
/// lock a user out — it's surfaced for operators and step-up policy.
/// </summary>
public interface IDeviceIntegrityService
{
    /// <summary>Human-readable signals detected, e.g. "su-binary", "test-keys".</summary>
    IReadOnlyList<string> DetectSignals();
    bool IsLikelyCompromised { get; }
}
