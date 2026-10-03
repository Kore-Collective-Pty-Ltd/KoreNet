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
}
