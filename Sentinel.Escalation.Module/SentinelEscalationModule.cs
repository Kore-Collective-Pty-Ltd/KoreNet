using Azure.Storage.Blobs;
using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Validation;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Config;
using Sentinel.Escalation.Module.Dashboard;
using Sentinel.Escalation.Module.Data;
using Sentinel.Escalation.Module.KRPT;
using Sentinel.Escalation.Module.Services;
using Sentinel.Escalation.Module.StateMachine;

namespace Sentinel.Escalation.Module;

/// <summary>
/// Sentinel Escalation Module registration and configuration.
/// </summary>
public static class SentinelEscalationModule
{
    /// <summary>
    /// Add Sentinel Escalation services to the service collection.
    /// </summary>
    public static IServiceCollection AddSentinelEscalation(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        // Load and validate config bundle (fail-fast)
        var configBasePath = configuration["Sentinel:ConfigBasePath"] ?? "config";
        var loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
        var configLoader = new SentinelConfigLoader(
            loggerFactory.CreateLogger<SentinelConfigLoader>(),
            configBasePath);
        var configBundle = configLoader.LoadAndValidate();
        services.AddSingleton(configBundle);

        // Register DbContext - Always use Azure PostgreSQL
        var connectionString = configuration.GetConnectionString("SentinelDb")
            ?? configuration.GetConnectionString("FabricDb")
            ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_sentinel;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD")};SSL Mode=Require;Trust Server Certificate=true";

        if (string.IsNullOrWhiteSpace(connectionString) || connectionString.Contains("Server=", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("[DB-CONNECTION] PostgreSQL connection string is required for Sentinel escalation.");

        services.AddDbContext<SentinelDbContext>(options =>
        {
            options.UseNpgsql(connectionString, npgsqlOptions =>
            {
                npgsqlOptions.EnableRetryOnFailure(3);
                npgsqlOptions.CommandTimeout(30);
            });
        });

        // Register state machine
        services.AddSingleton<SentinelStateMachine>();

        // Register validators
        services.AddScoped<IValidator<SentinelCaseActionRequestDto>, SentinelCaseActionRequestValidator>();
        services.AddScoped<IValidator<ExportRequestDto>, ExportRequestValidator>();

        // Register storage service
        var storageConnectionString = configuration.GetConnectionString("AzureBlob")
            ?? configuration["Azure:Storage:ConnectionString"];
        
        if (!string.IsNullOrEmpty(storageConnectionString))
        {
            services.AddSingleton(sp => new BlobServiceClient(storageConnectionString));
            services.AddSingleton<IArtifactStorageService, AzureBlobStorageService>();
        }
        else
        {
            // Use in-memory storage for development/testing
            services.AddSingleton<IArtifactStorageService, InMemoryArtifactStorageService>();
        }

        // Register services
        services.AddScoped<SlaResolutionService>();
        services.AddScoped<SentinelDocumentService>();
        services.AddScoped<SentinelWorkflowService>();
        services.AddScoped<SentinelDashboardService>();
        services.AddScoped<KrptTriggerAdapter>();

        // Register background timer service
        services.AddHostedService<SentinelTimerService>();

        return services;
    }

    /// <summary>
    /// Apply database migrations for Sentinel.
    /// </summary>
    public static async Task ApplySentinelMigrationsAsync(this IServiceProvider services)
    {
        using var scope = services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();
        var logger = scope.ServiceProvider.GetRequiredService<ILogger<SentinelDbContext>>();

        try
        {
            logger.LogInformation("Applying Sentinel database migrations...");
            await dbContext.Database.MigrateAsync();
            logger.LogInformation("Sentinel database migrations applied successfully");
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Failed to apply Sentinel database migrations");
            throw;
        }
    }

    /// <summary>
    /// Ensure Sentinel database is created (for development).
    /// </summary>
    public static async Task EnsureSentinelDatabaseAsync(this IServiceProvider services)
    {
        using var scope = services.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();
        var logger = scope.ServiceProvider.GetRequiredService<ILogger<SentinelDbContext>>();

        try
        {
            logger.LogInformation("Ensuring Sentinel database exists...");
            await dbContext.Database.EnsureCreatedAsync();
            logger.LogInformation("Sentinel database ready");
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Failed to ensure Sentinel database");
            throw;
        }
    }
}
