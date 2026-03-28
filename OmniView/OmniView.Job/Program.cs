using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Serilog;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Services;
using OmniView.Ingestion;
using OmniView.Ingestion.Services;
using OmniView.Reporting;

namespace OmniView.Job
{
    public class Program
    {
        public static async Task<int> Main(string[] args)
        {
            Log.Logger = new LoggerConfiguration()
                .MinimumLevel.Information()
                .WriteTo.Console(outputTemplate: "[{Timestamp:HH:mm:ss} {Level:u3}] {Message:lj}{NewLine}{Exception}")
                .WriteTo.File("logs/omniview-job-.log", rollingInterval: RollingInterval.Day)
                .CreateLogger();

            try
            {
                Log.Information("Starting OmniView Universal Visibility Job v7777.7.77.7");

                var host = CreateHostBuilder(args).Build();

                var config = host.Services.GetRequiredService<IConfiguration>();
                var omniViewConfig = config.GetSection("OmniView").Get<OmniViewConfiguration>();

                var dateFrom = ParseDateArg(args, "--date-from", omniViewConfig?.DateRange.DateFrom ?? DateTime.UtcNow.AddYears(-1));
                var dateTo = ParseDateArg(args, "--date-to", omniViewConfig?.DateRange.DateTo ?? DateTime.UtcNow);

                Log.Information("Job parameters: DateFrom={DateFrom}, DateTo={DateTo}", dateFrom, dateTo);

                var job = host.Services.GetRequiredService<OmniViewVisibilityJob>();
                var result = await job.ExecuteAsync(dateFrom, dateTo);

                if (result.Success)
                {
                    Log.Information("Job completed successfully");
                    Log.Information("Transactions processed: {Count}", result.TransactionsProcessed);
                    Log.Information("Visibility enforcements: {Count}", result.VisibilityEnforcements);
                    Log.Information("Anchors created: {Count}", result.AnchorsCreated);
                    Log.Information("Reports generated: {Count}", result.ReportsGenerated);
                    Log.Information("Duration: {Duration}", result.Duration);
                    return 0;
                }
                else
                {
                    Log.Error("Job failed: {Error}", result.ErrorMessage);
                    return 1;
                }
            }
            catch (Exception ex)
            {
                Log.Fatal(ex, "Job terminated unexpectedly");
                return 1;
            }
            finally
            {
                await Log.CloseAndFlushAsync();
            }
        }

        private static IHostBuilder CreateHostBuilder(string[] args) =>
            Host.CreateDefaultBuilder(args)
                .UseSerilog()
                .ConfigureAppConfiguration((context, config) =>
                {
                    config.SetBasePath(Directory.GetCurrentDirectory());
                    config.AddJsonFile("appsettings.json", optional: true, reloadOnChange: true);
                    config.AddJsonFile($"appsettings.{context.HostingEnvironment.EnvironmentName}.json", optional: true);
                    config.AddEnvironmentVariables("OMNIVIEW_");
                    config.AddCommandLine(args);
                })
                .ConfigureServices((context, services) =>
                {
                    services.Configure<OmniViewConfiguration>(context.Configuration.GetSection("OmniView"));

                    services.AddOmniViewIngestion(context.Configuration);
                    services.AddOmniViewReporting(context.Configuration);

                    services.AddScoped<ILedgerMergeEngine, LedgerMergeEngine>();
                    services.AddScoped<ILickVisibilityEnforcer, LickVisibilityEnforcer>();
                    services.AddScoped<ISovereignLickEnforcer, LickVisibilityEnforcer>();
                    services.AddScoped<IUniversalLickEnforcer, LickVisibilityEnforcer>();
                    services.AddScoped<IUvEngine, UvEngineService>();

                    services.AddScoped<OmniViewVisibilityJob>();
                });

        private static DateTime ParseDateArg(string[] args, string argName, DateTime defaultValue)
        {
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i].Equals(argName, StringComparison.OrdinalIgnoreCase))
                {
                    if (DateTime.TryParse(args[i + 1], out var date))
                    {
                        return date;
                    }
                }
            }
            return defaultValue;
        }
    }
}
