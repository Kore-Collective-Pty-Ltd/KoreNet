using KoreNetMobileApp.Services;
using KoreNetMobileApp.Views;

namespace KoreNetMobileApp;

public partial class App : Application
{
    private readonly IServiceProvider _services;

    public App(IServiceProvider services)
    {
        _services = services;
        InitializeComponent();
    }

    protected override Window CreateWindow(IActivationState? activationState)
    {
        // Authenticated users go straight to the shell; otherwise show login.
        // Session is restored via refresh-token re-auth inside AuthenticationService.
        var auth = _services.GetRequiredService<IAuthenticationService>();
        Page root;
        try
        {
            var authenticated = Task.Run(() => auth.IsAuthenticatedAsync()).GetAwaiter().GetResult();
            root = authenticated
                ? _services.GetRequiredService<AppShell>()
                : (Page)_services.GetRequiredService<LoginPage>();
        }
        catch
        {
            // Fail closed: any auth-state resolution problem routes to login.
            root = _services.GetRequiredService<LoginPage>();
        }

        return new Window(root);
    }

    /// <summary>
    /// Deep-link entry point. Links carry references only — the target screen
    /// re-fetches authoritative state under the user's session. Requires the
    /// authenticated shell; unauthenticated users see the login screen and the
    /// link is dropped (never executed pre-auth).
    /// </summary>
    internal static void HandleDeepLink(Uri uri)
    {
        if (uri.Scheme != "korenet") return;

        var route = uri.Host.ToLowerInvariant() switch
        {
            "payment" when Guid.TryParse(uri.AbsolutePath.Trim('/'), out _) =>
                $"paymentdetail?paymentId={uri.AbsolutePath.Trim('/')}",
            "approval" => "//approvals",
            "reconciliation" => "//reconciliation",
            _ => null
        };
        if (route is null) return;

        var page = Current?.Windows.FirstOrDefault()?.Page;
        if (page is Shell shell)
            MainThread.BeginInvokeOnMainThread(() => shell.GoToAsync(route));
        // LoginPage root → drop the link; never execute actions pre-auth.
    }
}
