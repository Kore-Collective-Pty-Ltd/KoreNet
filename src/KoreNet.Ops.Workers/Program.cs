using Azure.Messaging.ServiceBus;
using KoreNet.Ops.Domain;
using KoreNet.Ops.Workers;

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

builder.Services.AddHostedService<InstructionProcessorWorker>();
builder.Services.AddHostedService<UvReconcilerWorker>();
builder.Services.AddHostedService<EscalationDispatcherWorker>();

var host = builder.Build();
host.Run();
