using Microsoft.Extensions.Logging;
using KoreNetMobileApp.Services;
using KoreNetMobileApp.ViewModels;
using KoreNetMobileApp.Views;

namespace KoreNetMobileApp;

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

        builder.Services.AddSingleton<IKoreNetApiService, KoreNetApiService>();
        builder.Services.AddSingleton<IAuthenticationService, AuthenticationService>();
        builder.Services.AddSingleton<IVaultService, VaultService>();
        builder.Services.AddSingleton<IPaymentService, PaymentService>();
        builder.Services.AddSingleton<IBlockchainService, BlockchainService>();
        builder.Services.AddSingleton<IEscrowService, EscrowService>();
        builder.Services.AddSingleton<IPdfGenerationService, PdfGenerationService>();
        builder.Services.AddHttpClient();

        builder.Services.AddTransient<MainViewModel>();
        builder.Services.AddTransient<DashboardViewModel>();
        builder.Services.AddTransient<VaultViewModel>();
        builder.Services.AddTransient<PaymentViewModel>();
        builder.Services.AddTransient<TransferViewModel>();
        builder.Services.AddTransient<BlockchainViewModel>();
        builder.Services.AddTransient<SettingsViewModel>();

        builder.Services.AddTransient<MainPage>();
        builder.Services.AddTransient<DashboardPage>();
        builder.Services.AddTransient<VaultPage>();
        builder.Services.AddTransient<PaymentPage>();
        builder.Services.AddTransient<TransferPage>();
        builder.Services.AddTransient<BlockchainPage>();
        builder.Services.AddTransient<SettingsPage>();

#if DEBUG
        builder.Logging.AddDebug();
#endif

        return builder.Build();
    }
}
