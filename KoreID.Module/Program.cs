using KoreID.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddScoped<IdentityService>();
builder.Services.AddScoped<KoreID.Module.Services.IDeploymentIntegrationService, KoreID.Module.Services.DeploymentIntegrationService>();

var app = builder.Build();

app.MapGrpcService<IdentityService>();
app.MapGet("/", () => "KoreID Module - Identity & Authentication Service");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KoreID.Module" }));

app.Run();
