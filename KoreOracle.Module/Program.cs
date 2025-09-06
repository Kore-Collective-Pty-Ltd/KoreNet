using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreOracle.Module.Services;
using Common.Fabric.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddGrpc();
builder.Services.AddScoped<IOracleDataService, OracleDataService>();
builder.Services.AddScoped<IKoreIdService, KoreIdService>();
builder.Services.AddLogging();

var app = builder.Build();

var logger = app.Services.GetRequiredService<ILogger<Program>>();
logger.LogInformation("KoreOracle Module starting...");

app.MapGrpcService<OracleDataService>();
app.MapGet("/health", () => "Healthy");

await app.RunAsync();
