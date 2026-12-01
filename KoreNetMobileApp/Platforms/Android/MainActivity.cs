using Android.App;
using Android.Content.PM;
using Android.OS;

namespace KoreNetMobileApp;

[Activity(Theme = "@style/Maui.SplashTheme", MainLauncher = true,
    LaunchMode = LaunchMode.SingleTop,
    ConfigurationChanges = ConfigChanges.ScreenSize | ConfigChanges.Orientation | ConfigChanges.UiMode
        | ConfigChanges.ScreenLayout | ConfigChanges.SmallestScreenSize | ConfigChanges.Density)]
// Deep links: korenet://payment/{id}, korenet://approval/{id}, korenet://transfer/{id}
// Payloads are references only — content is always re-fetched server-side with
// auth; a deep link can never inject state.
[IntentFilter(new[] { Android.Content.Intent.ActionView },
    Categories = new[] { Android.Content.Intent.CategoryDefault, Android.Content.Intent.CategoryBrowsable },
    DataScheme = "korenet", AutoVerify = false)]
public class MainActivity : MauiAppCompatActivity
{
    protected override void OnCreate(Bundle? savedInstanceState)
    {
        base.OnCreate(savedInstanceState);
        Forward(Intent?.DataString);
    }

    protected override void OnNewIntent(Android.Content.Intent? intent)
    {
        base.OnNewIntent(intent);
        Forward(intent?.DataString);
    }

    private static void Forward(string? dataString)
    {
        if (string.IsNullOrEmpty(dataString) || !Uri.TryCreate(dataString, UriKind.Absolute, out var uri))
            return;
        App.HandleDeepLink(uri);
    }
}
