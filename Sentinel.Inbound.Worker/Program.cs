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

connectionString ??= KoreDb.ResolveConnectionString(builder.Configuration, "FabricSqlDb");
if (string.IsNullOrWhiteSpace(connectionString))
    throw new InvalidOperationException("[DB-CONNECTION] Database connection string is required for Sentinel Inbound Worker (KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb for SQL Server).");

builder.Services.AddDbContext<SentinelInboundDbContext>(options =>
    options.UseKoreDb(connectionString, builder.Configuration, sqlserver: sqlOptions =>
    {
        sqlOptions.EnableRetryOnFailure(
            maxRetryCount: 5,
            maxRetryDelay: TimeSpan.FromSeconds(30),
            errorNumbersToAdd: null);
        sqlOptions.CommandTimeout(60);
    }));

builder.Services.AddHostedService<SentinelInboundWorker>();
builder.Services.AddHostedService<SlaMonitorWorker>();
builder.Services.AddHostedService<NarrativeMonitorWorker>();

var host = builder.Build();
host.Run();
// Trigger deployment workflow - 2026-01-08T22:48:46Z
