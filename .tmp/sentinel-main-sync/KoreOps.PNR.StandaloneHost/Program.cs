using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using KoreOps.PNR.Module;
using KoreOps.PNR.Module.Controllers;

var builder = WebApplication.CreateBuilder(args);

builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?>
{
    ["PnrControlPlane:GoLiveArmed"] = "false",
    ["PnrControlPlane:TenantId"] = "korenet-production",
    ["PnrEmergencyPayroll:DryRun"] = builder.Configuration["PnrEmergencyPayroll:DryRun"] ?? "true",
    ["PnrEmergencyPayroll:KoreNetApiBaseUrl"] = builder.Configuration["PnrEmergencyPayroll:KoreNetApiBaseUrl"] ?? "https://api.korenet.cloud",
    ["PnrEmergencyPayroll:CrmApiEndpoint"] = ""
});

builder.Services.AddSingleton<IAuditTrail, NoOpAuditTrail>();
builder.Services.AddSingleton<IMessageBus, NoOpMessageBus>();
builder.Services.AddSingleton<ILickSigner, NoOpLickSigner>();
builder.Services.AddKoreOpsPnrControlPlane();
builder.Services.AddControllers()
    .AddApplicationPart(typeof(PnrEmergencyPayrollController).Assembly);

var app = builder.Build();
app.MapControllers();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KoreOps.PNR.StandaloneHost" }));
app.Run();

sealed class NoOpAuditTrail : IAuditTrail
{
    public Task LogAsync(string action, object data) => Task.CompletedTask;
    public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
    public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
    public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
    public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
}

sealed class NoOpMessageBus : IMessageBus
{
    public Task PublishAsync<T>(string topic, T message) => Task.CompletedTask;
    public Task<T?> RequestAsync<T>(string topic, object request) where T : class => Task.FromResult<T?>(null);
    public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;
    public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => Task.CompletedTask;
    public Task PublishSecurityEventAsync(string eventType, object data) => Task.CompletedTask;
}

sealed class NoOpLickSigner : ILickSigner
{
    public string Sign(string body, long ts) => "standalone-host";
    public bool Verify(string body, long ts, string hexSignature) => true;
}
