using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Common.Fabric;
using BlockchainMonitor.Module.Services;
using Grpc.Core;

var builder = WebApplication.CreateBuilder(args);

builder.Configuration
    .AddJsonFile("appsettings.json", optional: false)
    .AddJsonFile($"appsettings.{builder.Environment.EnvironmentName}.json", optional: true)
    .AddEnvironmentVariables();

builder.Services.AddCommonFabric();

builder.Services.AddHttpClient();

builder.Services.AddSingleton<IBlockchainScannerService, BlockchainScannerService>();
builder.Services.AddSingleton<ICreditProcessorService, CreditProcessorService>();
builder.Services.AddHostedService<BlockchainMonitoringService>();

builder.Services.AddGrpc();

builder.Services.AddHealthChecks();

builder.Services.AddLogging();

var app = builder.Build();


app.MapHealthChecks("/health");

app.MapGet("/", () => new
{
    service = "BlockchainMonitor.Module",
    version = "7.7.7",
    status = "Running",
    description = "Production blockchain transaction monitoring and auto-crediting service"
});

app.Run();
