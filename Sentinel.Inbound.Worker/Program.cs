using Fabric.Data;
using Fabric.Data.Data;
using Sentinel.Inbound.Module.Extensions;
using Sentinel.Inbound.Worker;

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddApplicationInsightsTelemetryWorkerService();

// Registers the shared FabricDbContext (SQL Server, schema "sentinel") plus all
// Sentinel Inbound services. Fail-closed: AddFabricData throws [DB-CONNECTION]
// when no FabricDb connection string resolves.
builder.Services.AddSentinelInboundServices(builder.Configuration);

builder.Services.AddHostedService<SentinelInboundWorker>();
builder.Services.AddHostedService<SlaMonitorWorker>();
builder.Services.AddHostedService<NarrativeMonitorWorker>();

var host = builder.Build();
host.Run();
