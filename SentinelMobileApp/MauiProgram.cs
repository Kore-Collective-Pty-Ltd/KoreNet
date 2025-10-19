using Microsoft.Extensions.Logging;
using Sentinel.Core.Services;
using SentinelMobileApp.Services;
using SentinelMobileApp.ViewModels;
using SentinelMobileApp.Views;

namespace SentinelMobileApp;

public static class MauiProgram
{
    public static MauiApp CreateMauiApp()
    {
        var builder = MauiApp.CreateBuilder();
        builder
            .UseMauiApp<App>()
            .ConfigureFonts(fonts =>
            {
                fonts.AddFont("OpenSans-Regular.ttf", "OpenSansRegular");
                fonts.AddFont("OpenSans-Semibold.ttf", "OpenSansSemibold");
            });

        builder.Services.AddSingleton<IKeyVaultService, SentinelMobileApp.Services.KeyVaultService>();
        builder.Services.AddSingleton<ITriggerService, TriggerService>();
        builder.Services.AddHttpClient();

        builder.Services.AddTransient<MainViewModel>();
        builder.Services.AddTransient<PersonaViewModel>();
        builder.Services.AddTransient<DeployViewModel>();
        builder.Services.AddTransient<VaultViewModel>();

        builder.Services.AddTransient<MainPage>();
        builder.Services.AddTransient<PersonaPage>();
        builder.Services.AddTransient<DeployPage>();
        builder.Services.AddTransient<VaultPage>();
        
        builder.Services.AddTransient<KrptApprovalsPage>();
        builder.Services.AddTransient<KrptApprovalsViewModel>();
        
        builder.Services.AddTransient<KeyManagementPage>();

#if DEBUG
        builder.Logging.AddDebug();
#endif

        return builder.Build();
    }
}
