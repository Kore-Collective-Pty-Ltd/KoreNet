using System;
using System.CommandLine;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Fabric.Data;
using MLG.AnomalyHunt.Module.CLI;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Detectors;
using MLG.AnomalyHunt.Module.Evidence;
using MLG.AnomalyHunt.Module.Ingestion;
using MLG.AnomalyHunt.Module.Services;

using KoreNet.Common.Persistence;
namespace MLG.AnomalyHunt.Module
{
    /// <summary>
    /// MLG Banking Anomaly Hunt Module
    /// Production-grade system for detecting and documenting banking anomalies
    /// Version 7.7.7
    /// </summary>
    public class Program
    {
                public static async Task<int> Main(string[] args)
                {
                    var host = CreateHostBuilder(args).Build();

            using var scope = host.Services.CreateScope();
            var services = scope.ServiceProvider;

            try
            {
                var dbContext = services.GetRequiredService<Fabric.Data.Data.FabricDbContext>();
                await dbContext.Database.MigrateAsync();
            }
            catch (Exception ex)
            {
                var logger = services.GetRequiredService<ILogger<Program>>();
                logger.LogCritical(ex, "FATAL: Database migration failed. Refusing to start.");
                throw;
            }

            // If CLI args provided → run batch command and exit (e.g. kubectl exec or Job)
            if (args.Length > 0)
            {
                var cli = services.GetRequiredService<MLGAnomalyHuntCLI>();
                var rootCommand = cli.BuildRootCommand();
                return await rootCommand.InvokeAsync(args);
            }

            // No args → serve mode: long-lived background worker for Kubernetes Deployment
            var serveLogger = services.GetRequiredService<ILogger<Program>>();
            serveLogger.LogInformation("MLG Anomaly Hunt starting in serve mode. DB migration complete. Ready.");
            await host.RunAsync();
            return 0;
        }

        public static IHostBuilder CreateHostBuilder(string[] args) =>
            Host.CreateDefaultBuilder(args)
                .ConfigureAppConfiguration((context, config) =>
                {
                    config.AddJsonFile("appsettings.json", optional: true, reloadOnChange: true);
                    config.AddJsonFile($"appsettings.{context.HostingEnvironment.EnvironmentName}.json", optional: true);
                    config.AddEnvironmentVariables("MLG_");
                })
                .ConfigureServices((context, services) =>
                {
                    ConfigureServices(services, context.Configuration);
                })
                .ConfigureLogging((context, logging) =>
                {
                    logging.ClearProviders();
                    logging.AddConsole();
                    logging.AddDebug();

                    if (context.HostingEnvironment.IsDevelopment())
                    {
                        logging.SetMinimumLevel(LogLevel.Debug);
                    }
                    else
                    {
                        logging.SetMinimumLevel(LogLevel.Information);
                    }
                });

        public static void ConfigureServices(IServiceCollection services, IConfiguration configuration)
        {
            var config = new MLGAnomalyHuntConfig();
            configuration.GetSection("MLGAnomalyHunt").Bind(config);
            services.AddSingleton(config);

                        // Persistence — all data access via the shared Fabric data layer (SQL Server).
            // AddFabricData resolves ConnectionStrings:FabricDb (or KORENET_SQL_CONNECTION_STRING /
            // FABRIC_SQL_CONNECTION_STRING env vars) and fails fast when none is configured.
            services.AddFabricData(configuration);

            services.AddScoped<CSVStatementAdapter>();
            services.AddScoped<SwiftGpiAdapter>();
            services.AddScoped<FedwireAdapter>();
            services.AddScoped<ACHAdapter>();
            services.AddScoped<KoreNetEventsAdapter>();

            services.AddScoped<ICorrelationEngine, CorrelationEngine>();

            services.AddScoped<IIOLTALimboDetector, IOLTALimboDetector>();
            services.AddScoped<ISilentCreditRejectDetector, SilentCreditRejectDetector>();

            services.AddScoped<ILICKSigningService, LICKSigningService>();
            services.AddScoped<IUVVerificationService, UVVerificationService>();
            services.AddScoped<IOmnivisionTraceService, OmnivisionTraceService>();

            services.AddScoped<IEvidencePackGenerator, EvidencePackGenerator>();

            services.AddHttpClient<IKorePulseClient, KorePulseClient>();
            services.AddHttpClient<IOmnivisionClient, OmnivisionClient>();
            services.AddScoped<ISentinelEventPublisher, SentinelEventPublisher>();

            services.AddScoped<IDetectionOrchestrator, DetectionOrchestrator>();

            services.AddScoped<MLGAnomalyHuntCLI>();
        }
    }
}
