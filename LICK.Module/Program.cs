using LICK.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddScoped<LiquidityService>();

var app = builder.Build();

app.MapGrpcService<LiquidityService>();
app.MapGet("/", () => "LICK Module - Liquidity Intelligent Contract Kernel");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "LICK.Module" }));

app.Run();
