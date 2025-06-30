using Stablecoin.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddScoped<StablecoinService>();

var app = builder.Build();

app.MapGrpcService<StablecoinService>();
app.MapGet("/", () => "Stablecoin Module - EURC Basket Peg System");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "Stablecoin.Module" }));

app.Run();
