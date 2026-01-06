using KoreNet.Sentinel.Worker;
using KoreNet.Sentinel.Worker.Extensions;
using KoreNet.Sentinel.Worker.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = Host.CreateApplicationBuilder(args);

// Configure services
builder.Services.Configure<SentinelOptions>(builder.Configuration.GetSection("Sentinel"));
builder.Services.Configure<ServiceBusOptions>(builder.Configuration.GetSection("ServiceBus"));
builder.Services.Configure<FabricGrpcOptions>(builder.Configuration.GetSection("FabricGrpc"));

// Register gRPC client factory
builder.Services.AddSingleton<IOpsControlPlaneClient, OpsControlPlaneClient>();

// Register core services
builder.Services.AddSingleton<IStateMachine, StateMachine>();
builder.Services.AddSingleton<ISlaEngine, SlaEngine>();
builder.Services.AddSingleton<IActionMatrix, ActionMatrix>();
builder.Services.AddSingleton<IEventProcessor, EventProcessor>();

// Register Visibility Watchdog services
builder.Services.AddVisibilityWatchdog(builder.Configuration);

// Register hosted services
builder.Services.AddHostedService<ServiceBusSubscriptionWorker>();
builder.Services.AddHostedService<SlaTimerWorker>();
builder.Services.AddHostedService<OutboxDispatcherWorker>();

var host = builder.Build();
host.Run();
