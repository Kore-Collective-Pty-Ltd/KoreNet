using Microsoft.EntityFrameworkCore;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Extensions;
using Sentinel.Inbound.Worker;

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddApplicationInsightsTelemetryWorkerService();

builder.Services.AddSentinelInboundServices(builder.Configuration);

// Try multiple connection string sources
var connectionString = builder.Configuration.GetConnectionString("SentinelDb")
    ?? builder.Configuration.GetConnectionString("DefaultConnection")
    ?? builder.Configuration["SqlConnectionString"];

// Build PostgreSQL connection string from environment variables if SQL Server not configured
if (string.IsNullOrEmpty(connectionString))
{
    var pgHost = builder.Configuration["POSTGRES_HOST"] ?? Environment.GetEnvironmentVariable("POSTGRES_HOST");
    var pgPort = builder.Configuration["POSTGRES_PORT"] ?? Environment.GetEnvironmentVariable("POSTGRES_PORT") ?? "5432";
    var pgDatabase = builder.Configuration["POSTGRES_DATABASE"] ?? Environment.GetEnvironmentVariable("POSTGRES_DATABASE");
    var pgUser = builder.Configuration["POSTGRES_USER"] ?? Environment.GetEnvironmentVariable("POSTGRES_USER");
    var pgPassword = builder.Configuration["POSTGRES_PASSWORD"] ?? Environment.GetEnvironmentVariable("POSTGRES_PASSWORD");
    var pgSslMode = builder.Configuration["POSTGRES_SSL_MODE"] ?? Environment.GetEnvironmentVariable("POSTGRES_SSL_MODE") ?? "Require";
    
    if (!string.IsNullOrEmpty(pgHost) && !string.IsNullOrEmpty(pgDatabase))
    {
        // Build Npgsql connection string for PostgreSQL
        connectionString = $"Host={pgHost};Port={pgPort};Database={pgDatabase};Username={pgUser};Password={pgPassword};SSL Mode={pgSslMode}";
    }
}

if (!string.IsNullOrEmpty(connectionString))
{
    builder.Services.AddDbContext<SentinelInboundDbContext>(options =>
        options.UseNpgsql(connectionString, npgsqlOptions =>
        {
            npgsqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorCodesToAdd: null);
            npgsqlOptions.CommandTimeout(60);
        }));
}
else
{
    var pgHost = Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com";
    var pgDatabase = Environment.GetEnvironmentVariable("POSTGRES_DATABASE") ?? "sentinel_inbound";
    var pgUser = Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin";
    var pgPassword = Environment.GetEnvironmentVariable("POSTGRES_PASSWORD");
    var fallbackCs = $"Host={pgHost};Database={pgDatabase};Username={pgUser};Password={pgPassword};SSL Mode=Require";
    builder.Services.AddDbContext<SentinelInboundDbContext>(options =>
        options.UseNpgsql(fallbackCs, npgsqlOptions =>
        {
            npgsqlOptions.EnableRetryOnFailure(
                maxRetryCount: 5,
                maxRetryDelay: TimeSpan.FromSeconds(30),
                errorCodesToAdd: null);
            npgsqlOptions.CommandTimeout(60);
        }));
}

builder.Services.AddHostedService<SentinelInboundWorker>();
builder.Services.AddHostedService<SlaMonitorWorker>();
builder.Services.AddHostedService<NarrativeMonitorWorker>();

var host = builder.Build();
host.Run();
// Trigger deployment workflow - 2026-01-08T22:48:46Z
