using KoreNet.PostGenesisVerification.Host;
using Azure.Messaging.ServiceBus;
using KoreNet.Ops.Domain;
using KoreNet.Ops.Workers;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddKoreNetOpsDomain(builder.Configuration);

builder.Services.AddSingleton(_ =>
{
    var connectionString = builder.Configuration["ServiceBus:ConnectionString"]
        ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required.");
    return new ServiceBusClient(connectionString);
});

builder.Services.AddApplicationInsightsTelemetryWorkerService(options =>
{
    options.ConnectionString = builder.Configuration["ApplicationInsights:ConnectionString"];
});

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

builder.Services.AddHostedService<InstructionProcessorWorker>();
builder.Services.AddHostedService<UvReconcilerWorker>();
builder.Services.AddHostedService<EscalationDispatcherWorker>();
builder.Services.AddHostedService<BankStatementBridgeWorker>();

var host = builder.Build();
host.Run();
