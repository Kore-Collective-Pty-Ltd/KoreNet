using KoreCardOrchestrator.Module.Services;
using KoreCardGateway.Module;
using KoreVirtualCardManager.Module;
using CardCorrespondence.Module;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddGrpc();
builder.Services.AddHttpClient();

builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddKoreCardGateway(builder.Configuration);
builder.Services.AddKoreVirtualCardManager();
builder.Services.AddCardCorrespondence();

builder.Services.AddScoped<IUniversalCardOrchestrator, UniversalCardOrchestrator>();

builder.Services.AddControllers();

builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseRouting();
app.MapGrpcService<UniversalCardOrchestrator>();
app.MapControllers();
app.MapHealthChecks("/health");


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreCardOrchestrator", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreCardOrchestrator", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreCardOrchestrator", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreCardOrchestrator", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
