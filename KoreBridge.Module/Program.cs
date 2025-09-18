using KoreBridge.Module.Services;
using Microsoft.AspNetCore.Server.Kestrel.Core;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(5008, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;
    });
});

builder.Services.AddGrpc();
builder.Services.AddScoped<ICrossChainBridgeService, CrossChainBridgeService>();

var app = builder.Build();

app.MapGrpcService<CrossChainBridgeService>();

app.MapGet("/health", () => "Healthy");

app.Run();
