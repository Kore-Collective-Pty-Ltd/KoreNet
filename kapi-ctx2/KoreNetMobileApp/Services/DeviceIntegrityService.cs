#if !ANDROID
namespace KoreNetMobileApp.Services;

/// <summary>Fallback: no signals on platforms without an implementation.</summary>
public sealed class DeviceIntegrityService : IDeviceIntegrityService
{
    public IReadOnlyList<string> DetectSignals() => Array.Empty<string>();
    public bool IsLikelyCompromised => false;
}
#endif
