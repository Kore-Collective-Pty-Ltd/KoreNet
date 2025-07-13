using KorePulse.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddScoped<PulseService>();

var app = builder.Build();

app.MapGrpcService<PulseService>();
app.MapGet("/", () => "KorePulse Module - Monitoring & Ingestion Service");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KorePulse.Module" }));

app.Run();
