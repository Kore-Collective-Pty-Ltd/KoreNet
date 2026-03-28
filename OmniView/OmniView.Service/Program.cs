using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Serilog;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Services;
using OmniView.Ingestion;
using OmniView.Ingestion.Services;
using OmniView.Reporting;
using OmniView.Service.Workers;

Log.Logger = new LoggerConfiguration()
    .MinimumLevel.Information()
    .WriteTo.Console(outputTemplate: "[{Timestamp:HH:mm:ss} {Level:u3}] {Message:lj}{NewLine}{Exception}")
    .WriteTo.File("logs/omniview-service-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

try
{
    Log.Information("Starting OmniView Universal Visibility Service v7777.7.77.7");

    var builder = Host.CreateApplicationBuilder(args);

    builder.Configuration
        .SetBasePath(Directory.GetCurrentDirectory())
        .AddJsonFile("appsettings.json", optional: true, reloadOnChange: true)
        .AddJsonFile($"appsettings.{builder.Environment.EnvironmentName}.json", optional: true)
        .AddEnvironmentVariables("OMNIVIEW_");

    builder.Services.AddSerilog();

    builder.Services.Configure<OmniViewConfiguration>(builder.Configuration.GetSection("OmniView"));

    builder.Services.AddOmniViewIngestion(builder.Configuration);
    builder.Services.AddOmniViewReporting(builder.Configuration);

    builder.Services.AddScoped<ILedgerMergeEngine, LedgerMergeEngine>();
    builder.Services.AddScoped<ILickVisibilityEnforcer, LickVisibilityEnforcer>();
    builder.Services.AddScoped<ISovereignLickEnforcer, LickVisibilityEnforcer>();
    builder.Services.AddScoped<IUniversalLickEnforcer, LickVisibilityEnforcer>();
    builder.Services.AddScoped<IUvEngine, UvEngineService>();

    builder.Services.AddHostedService<OmniViewVisibilityWorker>();
    builder.Services.AddHostedService<ServiceBusListenerWorker>();

    var host = builder.Build();
    await host.RunAsync();
}
catch (Exception ex)
{
    Log.Fatal(ex, "Service terminated unexpectedly");
}
finally
{
    await Log.CloseAndFlushAsync();
}
