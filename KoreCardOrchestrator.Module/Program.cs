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

app.Run();
