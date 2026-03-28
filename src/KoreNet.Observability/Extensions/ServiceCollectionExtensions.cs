using Azure.Monitor.OpenTelemetry.Exporter;
using KoreNet.Observability.Logging;
using KoreNet.Observability.Metrics;
using KoreNet.Observability.Telemetry;
using KoreNet.Observability.Tracing;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.Extensibility;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using OpenTelemetry;
using OpenTelemetry.Metrics;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;
using Serilog.Events;

namespace KoreNet.Observability.Extensions;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddKoreNetObservability(this IServiceCollection services, IConfiguration configuration)
    {
        var serviceName = configuration["Observability:ServiceName"] ?? "KoreNet";
        var serviceVersion = configuration["Observability:ServiceVersion"] ?? "7777.7.7";
        var appInsightsConnectionString = configuration["ApplicationInsights:ConnectionString"]
            ?? configuration["APPLICATIONINSIGHTS_CONNECTION_STRING"]
            ?? Environment.GetEnvironmentVariable("APPLICATIONINSIGHTS_CONNECTION_STRING");

        services.AddKoreNetLogging(configuration, serviceName);
        services.AddKoreNetTelemetry(configuration, appInsightsConnectionString);
        services.AddKoreNetMetrics(serviceName, serviceVersion);
        services.AddKoreNetTracing(configuration, serviceName, serviceVersion, appInsightsConnectionString);

        return services;
    }

    public static IServiceCollection AddKoreNetLogging(this IServiceCollection services, IConfiguration configuration, string serviceName = "KoreNet")
    {
        var logLevel = configuration.GetValue<LogEventLevel>("Observability:LogLevel", LogEventLevel.Information);
        var logPath = configuration["Observability:LogPath"] ?? "logs/korenet-.log";

        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.Is(logLevel)
            .MinimumLevel.Override("Microsoft", LogEventLevel.Warning)
            .MinimumLevel.Override("System", LogEventLevel.Warning)
            .Enrich.FromLogContext()
            .Enrich.WithMachineName()
            .Enrich.WithEnvironmentName()
            .Enrich.WithThreadId()
            .Enrich.WithProcessId()
            .Enrich.WithProperty("ServiceName", serviceName)
            .Enrich.WithProperty("Version", "7777.7.7")
            .WriteTo.Console(outputTemplate: "[{Timestamp:HH:mm:ss} {Level:u3}] [{ServiceName}] {Message:lj}{NewLine}{Exception}")
            .WriteTo.File(logPath,
                rollingInterval: RollingInterval.Day,
                retainedFileCountLimit: 30,
                outputTemplate: "{Timestamp:yyyy-MM-dd HH:mm:ss.fff zzz} [{Level:u3}] [{ServiceName}] [{KoreId}] {Message:lj}{NewLine}{Exception}")
            .CreateLogger();

        services.AddLogging(builder =>
        {
            builder.ClearProviders();
            builder.AddSerilog(Log.Logger, dispose: true);
        });

        services.AddSingleton(typeof(IKoreNetLogger<>), typeof(KoreNetLogger<>));

        return services;
    }

    public static IServiceCollection AddKoreNetTelemetry(this IServiceCollection services, IConfiguration configuration, string? appInsightsConnectionString = null)
    {
        if (!string.IsNullOrEmpty(appInsightsConnectionString))
        {
            services.Configure<TelemetryConfiguration>(config =>
            {
                config.ConnectionString = appInsightsConnectionString;
            });

            services.AddSingleton<TelemetryClient>(sp =>
            {
                var config = new TelemetryConfiguration
                {
                    ConnectionString = appInsightsConnectionString
                };
                return new TelemetryClient(config);
            });
        }
        else
        {
            services.AddSingleton<TelemetryClient?>(sp => null);
        }

        services.AddSingleton<IKoreNetTelemetry, KoreNetTelemetry>();

        return services;
    }

    public static IServiceCollection AddKoreNetMetrics(this IServiceCollection services, string serviceName = "KoreNet", string serviceVersion = "7777.7.7")
    {
        services.AddSingleton<IKoreNetMetrics>(new KoreNetMetrics(serviceName, serviceVersion));

        return services;
    }

    public static IServiceCollection AddKoreNetTracing(this IServiceCollection services, IConfiguration configuration, string serviceName = "KoreNet", string serviceVersion = "7777.7.7", string? appInsightsConnectionString = null)
    {
        services.AddSingleton<IKoreNetTracing>(new KoreNetTracing(serviceName, serviceVersion));

        var resourceBuilder = ResourceBuilder.CreateDefault()
            .AddService(serviceName, serviceVersion: serviceVersion)
            .AddAttributes(new Dictionary<string, object>
            {
                ["deployment.environment"] = configuration["ASPNETCORE_ENVIRONMENT"] ?? "Production",
                ["service.namespace"] = "KoreNet"
            });

        services.AddOpenTelemetry()
            .WithTracing(builder =>
            {
                builder
                    .SetResourceBuilder(resourceBuilder)
                    .AddSource(serviceName)
                    .AddAspNetCoreInstrumentation(options =>
                    {
                        options.RecordException = true;
                        options.Filter = context => !context.Request.Path.StartsWithSegments("/health");
                    })
                    .AddHttpClientInstrumentation(options =>
                    {
                        options.RecordException = true;
                    });

                if (!string.IsNullOrEmpty(appInsightsConnectionString))
                {
                    builder.AddAzureMonitorTraceExporter(options =>
                    {
                        options.ConnectionString = appInsightsConnectionString;
                    });
                }

                builder.AddConsoleExporter();
            })
            .WithMetrics(builder =>
            {
                builder
                    .SetResourceBuilder(resourceBuilder)
                    .AddMeter(serviceName)
                    .AddAspNetCoreInstrumentation()
                    .AddHttpClientInstrumentation();

                if (!string.IsNullOrEmpty(appInsightsConnectionString))
                {
                    builder.AddAzureMonitorMetricExporter(options =>
                    {
                        options.ConnectionString = appInsightsConnectionString;
                    });
                }

                builder.AddConsoleExporter();
            });

        return services;
    }
}
