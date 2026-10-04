using Microsoft.EntityFrameworkCore;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Extensions;
using Sentinel.Inbound.Worker;
using KoreNet.Common.Persistence;

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddApplicationInsightsTelemetryWorkerService();

builder.Services.AddSentinelInboundServices(builder.Configuration);

// Try multiple connection string sources
var connectionString = builder.Configuration.GetConnectionString("SentinelDb")
    ?? builder.Configuration.GetConnectionString("DefaultConnection")
    ?? builder.Configuration["ConnectionString"]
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

// Register DbContext - PostgreSQL is system-of-record
if (string.IsNullOrWhiteSpace(connectionString))
    throw new InvalidOperationException("[DB-CONNECTION] PostgreSQL connection string is required for Sentinel Inbound Worker.");

if (connectionString.Contains("Server=", StringComparison.OrdinalIgnoreCase))
    throw new InvalidOperationException("[DB-CONNECTION] SQL Server connection strings are not supported. Provide PostgreSQL connection string.");

builder.Services.AddDbContext<SentinelInboundDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration, npgsql: npgsqlOptions =>
    {
        npgsqlOptions.EnableRetryOnFailure(
            maxRetryCount: 5,
            maxRetryDelay: TimeSpan.FromSeconds(30),
            errorCodesToAdd: null);
        npgsqlOptions.CommandTimeout(60);
    }, sqlserver: npgsqlOptions =>
    {
        npgsqlOptions.EnableRetryOnFailure(
            maxRetryCount: 5,
            maxRetryDelay: TimeSpan.FromSeconds(30),
            errorNumbersToAdd: null);
        npgsqlOptions.CommandTimeout(60);
    }));

builder.Services.AddHostedService<SentinelInboundWorker>();
builder.Services.AddHostedService<SlaMonitorWorker>();
builder.Services.AddHostedService<NarrativeMonitorWorker>();

var host = builder.Build();
host.Run();
// Trigger deployment workflow - 2026-01-08T22:48:46Z
