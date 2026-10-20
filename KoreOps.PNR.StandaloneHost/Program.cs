using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using KoreOps.PNR.Module;
using KoreOps.PNR.Module.Controllers;
using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.Logging;

var builder = WebApplication.CreateBuilder(args);

builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?>
{
    ["PnrControlPlane:GoLiveArmed"] = "false",
    ["PnrControlPlane:TenantId"] = "korenet-production",
    ["PnrEmergencyPayroll:DryRun"] = builder.Configuration["PnrEmergencyPayroll:DryRun"] ?? "true",
    ["PnrEmergencyPayroll:KoreNetApiBaseUrl"] = builder.Configuration["PnrEmergencyPayroll:KoreNetApiBaseUrl"] ?? "https://api.korenet.cloud",
    ["PnrEmergencyPayroll:CrmApiEndpoint"] = ""
});

builder.Services.AddLogging();
builder.Services.AddSingleton<IAuditTrail, AuditTrail>();
builder.Services.AddSingleton<IMessageBus, LoggingMessageBus>();
builder.Services.AddSingleton<ILickSigner, LickSigner>();
builder.Services.AddKoreOpsPnrControlPlane();
builder.Services.AddControllers()
    .AddApplicationPart(typeof(PnrEmergencyPayrollController).Assembly);

var app = builder.Build();
app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KoreOps.PNR.StandaloneHost" }));
app.MapGet("/health/ready", (IPnrGoLiveStateStore store) =>
{
    var readiness = PnrReadiness.Check(store);
    return readiness.Ready
        ? Results.Ok(new { status = "ready", service = "KoreOps.PNR.StandaloneHost" })
        : Results.Json(new { status = "not ready", reason = readiness.Reason }, statusCode: StatusCodes.Status503ServiceUnavailable);
});
app.Run();

/// <summary>
/// Publishes audit events to structured logs when Service Bus is not configured.
/// </summary>
sealed class LoggingMessageBus : IMessageBus
{
    private readonly ILogger<LoggingMessageBus> _logger;

    public LoggingMessageBus(ILogger<LoggingMessageBus> logger) => _logger = logger;

    public Task PublishAsync<T>(string topic, T message)
    {
        _logger.LogInformation("MessageBus publish topic={Topic} payload={Payload}", topic, message);
        return Task.CompletedTask;
    }

    public Task<T?> RequestAsync<T>(string topic, object request) where T : class
    {
        _logger.LogWarning("MessageBus request topic={Topic} — no handler registered in StandaloneHost", topic);
        return Task.FromResult<T?>(null);
    }

    public Task SubscribeAsync<T>(string topic, Func<T, Task> handler)
    {
        _logger.LogInformation("MessageBus subscribe topic={Topic} (in-process only)", topic);
        return Task.CompletedTask;
    }

    public Task PublishVaultOperationAsync(string vaultId, string operation, object data)
        => PublishAsync("vault-operations", new { vaultId, operation, data });

    public Task PublishSecurityEventAsync(string eventType, object data)
        => PublishAsync("security-events", new { eventType, data });
}
