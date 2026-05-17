using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Sentinel.Worker.Data;
using KoreNet.Sentinel.Worker.Services;
using KoreNet.Sentinel.Worker.Workers;

namespace KoreNet.Sentinel.Worker.Extensions;

/// <summary>
/// Extension methods for registering Visibility Watchdog services.
/// </summary>
public static class VisibilityWatchdogServiceExtensions
{
    /// <summary>
    /// Adds Visibility Watchdog services to the service collection.
    /// </summary>
    public static IServiceCollection AddVisibilityWatchdog(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        // Configure options
        services.Configure<VisibilityWatchdogOptions>(configuration.GetSection("VisibilityWatchdog"));
        services.Configure<VisibilitySlaOptions>(configuration.GetSection("VisibilitySla"));
        services.Configure<TeamsEscalationOptions>(configuration.GetSection("Escalation:Teams"));
        services.Configure<EmailEscalationOptions>(configuration.GetSection("Escalation:Email"));
        services.Configure<CrmEscalationOptions>(options =>
        {
            configuration.GetSection("Escalation:Crm").Bind(options);
            if (string.IsNullOrWhiteSpace(options.CrmApiKey))
            {
                options.CrmApiKey = configuration["CRM:ApiKey"]
                    ?? Environment.GetEnvironmentVariable("CRM_API_KEY")
                    ?? Environment.GetEnvironmentVariable("SENTINEL_BEARER")
                    ?? Environment.GetEnvironmentVariable("SENTINEL-BEARER");
            }
        });
        services.Configure<ServiceBusEscalationOptions>(configuration.GetSection("Escalation:ServiceBus"));
        services.Configure<BankEscalationOptions>(configuration.GetSection("Escalation:Bank"));
        services.Configure<KorsEscalationOptions>(configuration.GetSection("Escalation:Kors"));
        services.Configure<GbccEscalationOptions>(configuration.GetSection("Escalation:Gbcc"));

        // Add DbContext
        var connectionString = configuration.GetConnectionString("SentinelDb") 
            ?? configuration["SentinelDb:ConnectionString"];
        
        if (!string.IsNullOrEmpty(connectionString))
        {
            services.AddDbContext<SentinelDbContext>(options =>
                options.UseNpgsql(connectionString, npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 3,
                        maxRetryDelay: TimeSpan.FromSeconds(10),
                        errorCodesToAdd: null);
                }));
        }

        // Add HttpClient for escalation services
        services.AddHttpClient<ITeamsEscalationService, TeamsEscalationService>();
        services.AddHttpClient<IEmailEscalationService, EmailEscalationService>();
        services.AddHttpClient<ICrmEscalationService, CrmEscalationService>();

        // Register escalation channel services
        services.AddSingleton<IServiceBusEscalationService, ServiceBusEscalationService>();
        services.AddSingleton<IBankEscalationService, BankEscalationService>();
        services.AddSingleton<IKorsEscalationService, KorsEscalationService>();
        services.AddSingleton<IGbccEscalationService, GbccEscalationService>();
        
        // Register all escalation channels as IEscalationChannelService
        services.AddTransient<IEscalationChannelService>(sp => 
            sp.GetRequiredService<ITeamsEscalationService>());
        services.AddTransient<IEscalationChannelService>(sp => 
            sp.GetRequiredService<IEmailEscalationService>());
        services.AddTransient<IEscalationChannelService>(sp => 
            sp.GetRequiredService<ICrmEscalationService>());
        services.AddTransient<IEscalationChannelService>(sp => 
            sp.GetRequiredService<IServiceBusEscalationService>());
        services.AddTransient<IEscalationChannelService>(sp => 
            sp.GetRequiredService<IBankEscalationService>());
        services.AddTransient<IEscalationChannelService>(sp => 
            sp.GetRequiredService<IKorsEscalationService>());
        services.AddTransient<IEscalationChannelService>(sp => 
            sp.GetRequiredService<IGbccEscalationService>());

        // Register main watchdog service
        services.AddScoped<IVisibilityWatchdogService, VisibilityWatchdogService>();

        // Register background worker
        services.AddHostedService<VisibilityWatchdogWorker>();

        return services;
    }
}
