using Android.App;
using Android.Content;
using Android.Content.PM;
using KoreNetMobileApp.Configuration;

namespace KoreNetMobileApp.Platforms.Android;

/// <summary>
/// Receives the Microsoft 365 (Entra) sign-in redirect
/// (<c>msauth.cloud.korenet.mobile://auth</c>) from the system browser and hands
/// it back to <see cref="Microsoft.Maui.Authentication.WebAuthenticator"/>.
/// </summary>
[Activity(NoHistory = true, LaunchMode = LaunchMode.SingleTop, Exported = true)]
[IntentFilter(new[] { Intent.ActionView },
    Categories = new[] { Intent.CategoryDefault, Intent.CategoryBrowsable },
    DataScheme = MobileEnvironmentConfig.M365CallbackScheme,
    DataHost = "auth")]
public class M365CallbackActivity : Microsoft.Maui.Authentication.WebAuthenticatorCallbackActivity
{
}
