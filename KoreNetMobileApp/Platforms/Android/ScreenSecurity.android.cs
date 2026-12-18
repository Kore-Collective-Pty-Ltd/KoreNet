#if ANDROID
using Android.Views;

namespace KoreNetMobileApp.Platforms.Android;

/// <summary>
/// FLAG_SECURE for screens that must not be captured (screenshots, recents
/// thumbnails, screen share). Applied on vault detail, payment detail,
/// documents and receipts pages.
/// </summary>
public static class ScreenSecurity
{
    public static void Protect()
    {
        Platform.CurrentActivity?.Window?.AddFlags(WindowManagerFlags.Secure);
    }

    public static void Unprotect()
    {
        Platform.CurrentActivity?.Window?.ClearFlags(WindowManagerFlags.Secure);
    }
}
#endif
