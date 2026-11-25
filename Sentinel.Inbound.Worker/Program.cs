using Microsoft.EntityFrameworkCore;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Extensions;
using Sentinel.Inbound.Worker;

using KoreNet.Common.Persistence;
var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddApplicationInsightsTelemetryWorkerService();

builder.Services.AddSentinelInboundServices(builder.Configuration);

var sqlConnectionString = KoreDb.ResolveConnectionString(builder.Configuration, "SentinelInboundDb")
    ?? throw new InvalidOperationException("[DB-CONNECTION] SQL Server connection string is required for Sentinel Inbound Worker.");

builder.Services.AddDbContext<SentinelInboundDbContext>(options =>
    options.UseKoreDb(sqlConnectionString, sqlserver: npgsqlOptions =>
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
