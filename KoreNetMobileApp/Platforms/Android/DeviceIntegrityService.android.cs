#if ANDROID
using Android.OS;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.Platforms.Android;

/// <summary>
/// Minimal root-signal detection: su binary paths, test-keys builds, known
/// root-management package installs. Signal only — not a gate.
/// </summary>
public sealed class DeviceIntegrityService : IDeviceIntegrityService
{
    private static readonly string[] SuPaths =
    {
        "/system/bin/su", "/system/xbin/su", "/sbin/su",
        "/system/su", "/system/bin/.ext/.su", "/data/local/xbin/su"
    };

    private static readonly string[] RootPackages =
    {
        "com.topjohnwu.magisk", "eu.chainfire.supersu",
        "com.koushikdutta.superuser", "com.noshufou.android.su"
    };

    private bool? _compromised;
    private List<string>? _signals;

    public IReadOnlyList<string> DetectSignals()
    {
        if (_signals is not null) return _signals;

        var signals = new List<string>();

        try
        {
            if (SuPaths.Any(File.Exists)) signals.Add("su-binary");
            if ((Build.Tags?.Contains("test-keys") ?? false)) signals.Add("test-keys");

            var pm = Platform.AppContext.PackageManager;
            if (pm is not null && RootPackages.Any(p =>
                {
                    try { pm.GetPackageInfo(p, 0); return true; }
                    catch { return false; }
                }))
                signals.Add("root-manager");
        }
        catch
        {
            signals.Add("detection-error");
        }

        _signals = signals;
        _compromised = signals.Count > 0;
        return signals;
    }

    public bool IsLikelyCompromised => DetectSignals().Count > 0;
}
#endif
