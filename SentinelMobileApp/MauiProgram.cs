using Microsoft.Extensions.Logging;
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
        builder.Services.AddSingleton<ISentinelEventService, SentinelEventService>();
        builder.Services.AddSingleton<IMonitorService, MonitorService>();
        builder.Services.AddSingleton<HttpClient>();
        builder.Services.AddSingleton<IKoreNetServiceClient, KoreNetServiceClient>();
        builder.Services.AddSingleton<ISentinelChatService, SentinelChatService>();
        builder.Services.AddSingleton<IOrchestrationService, OrchestrationService>();
        builder.Services.AddSingleton<IInspectorGadgetService, InspectorGadgetService>();

        builder.Services.AddTransient<MainViewModel>();
        builder.Services.AddTransient<PersonaViewModel>();
        builder.Services.AddTransient<DeployViewModel>();
        builder.Services.AddTransient<VaultViewModel>();
        builder.Services.AddTransient<ChatViewModel>();
        builder.Services.AddTransient<OrchestrationViewModel>();
        builder.Services.AddTransient<InspectorGadgetViewModel>();

        builder.Services.AddTransient<MainPage>();
        builder.Services.AddTransient<PersonaPage>();
        builder.Services.AddTransient<DeployPage>();
        builder.Services.AddTransient<VaultPage>();
        builder.Services.AddTransient<ChatPage>();
        builder.Services.AddTransient<OrchestrationPage>();
        builder.Services.AddTransient<InspectorGadgetPage>();
        
        builder.Services.AddTransient<KrptApprovalsPage>();
        builder.Services.AddTransient<KrptApprovalsViewModel>();
        
        builder.Services.AddTransient<KeyManagementPage>();
        
        builder.Services.AddTransient<SubmitKrptTriggerPage>();
        builder.Services.AddTransient<SubmitKrptTriggerViewModel>();
        
        builder.Services.AddTransient<SubmitSentinelEventPage>();
        builder.Services.AddTransient<SubmitSentinelEventViewModel>();
        
        builder.Services.AddTransient<MonitorsPage>();
        builder.Services.AddTransient<MonitorsViewModel>();

#if DEBUG
        builder.Logging.AddDebug();
#endif

        return builder.Build();
    }
}
