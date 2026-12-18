using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Services;
using OmniView.Ingestion.Services;
using OmniView.KrptListener.Services;
using OmniView.Reporting.Services;
using Serilog;

Log.Logger = new LoggerConfiguration()
    .MinimumLevel.Information()
    .WriteTo.Console()
    .WriteTo.File("logs/omniview-krpt-listener-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

try
{
    Log.Information("Starting OmniView KRPT Listener");

    var host = Host.CreateDefaultBuilder(args)
        .UseSerilog()
        .ConfigureAppConfiguration((context, config) =>
        {
            config.AddJsonFile("appsettings.json", optional: true, reloadOnChange: true);
            config.AddJsonFile($"appsettings.{context.HostingEnvironment.EnvironmentName}.json", optional: true);
            config.AddEnvironmentVariables("OMNIVIEW_");
        })
        .ConfigureServices((context, services) =>
        {
            services.Configure<OmniViewConfiguration>(context.Configuration.GetSection("OmniView"));

            services.AddHttpClient();

            services.AddSingleton<ILedgerMergeEngine, LedgerMergeEngine>();
            services.AddSingleton<ILickVisibilityEnforcer, LickVisibilityEnforcer>();
            services.AddSingleton<IUvEngine, UvEngineService>();

            services.AddSingleton<IngestionOrchestrator>();
            services.AddSingleton<ReportGenerator>();

            services.AddHostedService<KrptListenerService>();
        })
        .Build();

    await host.RunAsync();
}
catch (Exception ex)
{
    Log.Fatal(ex, "OmniView KRPT Listener terminated unexpectedly");
}
finally
{
    Log.CloseAndFlush();
}
