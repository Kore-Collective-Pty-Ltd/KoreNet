using KoreNet.Sentinel.Worker;
using KoreNet.Sentinel.Worker.Extensions;
using KoreNet.Sentinel.Worker.Models;
using KoreNet.Sentinel.Worker.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = Host.CreateApplicationBuilder(args);

// Configure services
builder.Services.Configure<SentinelOptions>(builder.Configuration.GetSection("Sentinel"));
builder.Services.Configure<ServiceBusOptions>(builder.Configuration.GetSection("ServiceBus"));
builder.Services.Configure<FabricGrpcOptions>(builder.Configuration.GetSection("FabricGrpc"));

// Configure Tiered Escalation
builder.Services.Configure<SentinelTieredConfig>(builder.Configuration.GetSection("SentinelTiered"));

// Register gRPC client factory
builder.Services.AddSingleton<IOpsControlPlaneClient, OpsControlPlaneClient>();

// Register core services
builder.Services.AddSingleton<IStateMachine, StateMachine>();
builder.Services.AddSingleton<ISlaEngine, SlaEngine>();
builder.Services.AddSingleton<IActionMatrix, ActionMatrix>();
builder.Services.AddSingleton<IEventProcessor, EventProcessor>();

// Register Tiered Escalation service
builder.Services.AddSingleton<ITieredEscalationService, TieredEscalationService>();
builder.Services.AddSingleton<KrptEscalationRuleSource>();

// Register ACK→POST Monitoring service (hard SLA boundary enforcement)
builder.Services.AddSingleton<IAckPostMonitoringService, AckPostMonitoringService>();

// Register Convergence Tracking service (hard convergence enforcement: ACK→POST→SPENDABLE→DESTINATION)
builder.Services.AddSingleton<IConvergenceTrackingService, ConvergenceTrackingService>();

// Register Visibility Watchdog services
builder.Services.AddVisibilityWatchdog(builder.Configuration);

// Register hosted services
builder.Services.AddHostedService<ServiceBusSubscriptionWorker>();
builder.Services.AddHostedService<SlaTimerWorker>();
builder.Services.AddHostedService<OutboxDispatcherWorker>();
builder.Services.AddHostedService<TieredEscalationWorker>();
builder.Services.AddHostedService<AckPostMonitoringWorker>(); // Hard SLA boundary enforcement for ACK→POST
builder.Services.AddHostedService<ConvergenceEnforcementWorker>(); // Hard convergence: ACK→POST→SPENDABLE→DESTINATION

var host = builder.Build();
host.Run();
