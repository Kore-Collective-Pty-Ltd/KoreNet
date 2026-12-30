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

        // ---- Identity & device ----
        builder.Services.AddSingleton<IAuthenticationService, AuthenticationService>();
#if ANDROID
        builder.Services.AddSingleton<IBiometricService, Platforms.Android.BiometricService>();
        builder.Services.AddSingleton<IDeviceIntegrityService, Platforms.Android.DeviceIntegrityService>();
#else
        builder.Services.AddSingleton<IBiometricService, BiometricService>();
        builder.Services.AddSingleton<IDeviceIntegrityService, DeviceIntegrityService>();
#endif

        // ---- API layer (single choke point) ----
        builder.Services.AddSingleton<KoreNetApiClient>();
        builder.Services.AddSingleton<IKoreNetApiService, KoreNetApiService>();
        builder.Services.AddSingleton<ISentinelApiService, SentinelApiService>();

        // ---- Acting entity (multi-org context) ----
        builder.Services.AddSingleton<IActingEntityService, ActingEntityService>();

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
        builder.Services.AddTransient<LoginViewModel>();
        builder.Services.AddTransient<AccountsViewModel>();
        builder.Services.AddTransient<ApprovalsViewModel>();
        builder.Services.AddTransient<BeneficiariesViewModel>();
        builder.Services.AddTransient<LedgerExplorerViewModel>();
        builder.Services.AddTransient<SettlementViewModel>();
        builder.Services.AddTransient<ReconciliationViewModel>();
        builder.Services.AddTransient<DocumentsViewModel>();
        builder.Services.AddTransient<PaymentDetailViewModel>();
        builder.Services.AddTransient<OperationsViewModel>();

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
        builder.Services.AddTransient<LoginPage>();
        builder.Services.AddTransient<AccountsPage>();
        builder.Services.AddTransient<ApprovalsPage>();
        builder.Services.AddTransient<BeneficiariesPage>();
        builder.Services.AddTransient<LedgerExplorerPage>();
        builder.Services.AddTransient<SettlementPage>();
        builder.Services.AddTransient<ReconciliationPage>();
        builder.Services.AddTransient<DocumentsPage>();
        builder.Services.AddTransient<PaymentDetailPage>();
        builder.Services.AddTransient<OperationsPage>();
        builder.Services.AddTransient<AppShell>();

#if DEBUG
        builder.Logging.AddDebug();
#endif

        return builder.Build();
    }
}
