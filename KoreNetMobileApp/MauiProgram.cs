using KoreNetMobileApp.Configuration;
using KoreNetMobileApp.Services;
using KoreNetMobileApp.Services.Api;
using KoreNetMobileApp.Services.FeatureFlags;
using KoreNetMobileApp.ViewModels;
using KoreNetMobileApp.Views;
using Microsoft.Extensions.Logging;

namespace KoreNetMobileApp;

public static class MauiProgram
{
    public static MauiApp CreateMauiApp()
    {
        var builder = MauiApp.CreateBuilder();
        builder.UseMauiApp<App>();

        // ---- Configuration ----
        var environmentConfig = MobileEnvironmentConfig.CurrentConfig;
        builder.Services.AddSingleton(environmentConfig);

        // ---- HTTP ----
        builder.Services.AddSingleton(_ => new HttpClient
        {
            Timeout = environmentConfig.HttpTimeout
        });

        // ---- Platform plumbing ----
        builder.Services.AddSingleton<ICorrelationIdProvider, CorrelationIdProvider>();
        builder.Services.AddSingleton<ILickKeyProvider, SecureLickKeyProvider>();
        builder.Services.AddSingleton<LickSigner>();
        builder.Services.AddSingleton<IIdempotencyKeyProvider>(_ => IdempotencyStore.Create());

        // ---- Identity ----
        builder.Services.AddSingleton<IAuthenticationService, AuthenticationService>();

        // ---- API layer (single choke point) ----
        builder.Services.AddSingleton<KoreNetApiClient>();
        builder.Services.AddSingleton<IKoreNetApiService, KoreNetApiService>();

        // ---- Feature flags ----
        builder.Services.AddSingleton<IFeatureFlagService, FeatureFlagService>();

        // ---- Domain services ----
        builder.Services.AddSingleton<IVaultService, VaultService>();
        builder.Services.AddSingleton<IPaymentService, PaymentService>();
        builder.Services.AddSingleton<IBlockchainService, BlockchainService>();
        builder.Services.AddSingleton<IEscrowService, EscrowService>();
        builder.Services.AddSingleton<IPdfGenerationService, PdfGenerationService>();

        // ---- Observability ----
        builder.Services.AddSingleton<EcosystemGatewayService>();
        builder.Services.AddSingleton<OmniViewService>();

        // ---- ViewModels ----
        builder.Services.AddTransient<MainViewModel>();
        builder.Services.AddTransient<DashboardViewModel>();
        builder.Services.AddTransient<VaultViewModel>();
        builder.Services.AddTransient<PaymentViewModel>();
        builder.Services.AddTransient<TransferViewModel>();
        builder.Services.AddTransient<BlockchainViewModel>();
        builder.Services.AddTransient<SettingsViewModel>();
        builder.Services.AddTransient<OrchestrationDashboardViewModel>();
        builder.Services.AddTransient<ModuleHealthDashboardViewModel>();
        builder.Services.AddTransient<QuantumLedgerViewModel>();

        // ---- Pages ----
        builder.Services.AddTransient<MainPage>();
        builder.Services.AddTransient<DashboardPage>();
        builder.Services.AddTransient<VaultPage>();
        builder.Services.AddTransient<PaymentPage>();
        builder.Services.AddTransient<TransferPage>();
        builder.Services.AddTransient<BlockchainPage>();
        builder.Services.AddTransient<SettingsPage>();
        builder.Services.AddTransient<OrchestrationDashboardPage>();
        builder.Services.AddTransient<ModuleHealthDashboardPage>();
        builder.Services.AddTransient<QuantumLedgerPage>();

#if DEBUG
        builder.Logging.AddDebug();
#endif

        return builder.Build();
    }
}
