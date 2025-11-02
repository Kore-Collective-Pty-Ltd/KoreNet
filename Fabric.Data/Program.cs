using Fabric.Data.Data;
using Fabric.Data.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using System;
using System.Net;
using KoreCardGateway.Module;

var builder = WebApplication.CreateBuilder(args);

AppContext.SetSwitch("System.Net.Http.SocketsHttpHandler.Http2UnencryptedSupport", true);

builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));

builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseNpgsql(builder.Configuration.GetConnectionString("FabricDb") ?? "Host=localhost;Database=FabricDb;Username=postgres;Password=postgres;"));

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddSingleton<LickSigner>();
builder.Services.AddSingleton<Common.Fabric.Security.IEncryptionService, Common.Fabric.Security.EncryptionService>();
builder.Services.AddSingleton<Common.Fabric.Audit.IAuditTrail, Common.Fabric.Audit.AuditTrail>();
builder.Services.AddSingleton<Common.Fabric.Services.IKoreIdService, Common.Fabric.Services.KoreIdService>();

// builder.Services.AddKoreCardGateway(builder.Configuration);

if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ASPNETCORE_URLS")))
{
    builder.Services.Configure<KestrelServerOptions>(options =>
    {
        options.ListenAnyIP(50051, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });
        
        options.ListenAnyIP(443, listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });
        
        options.Limits.MinRequestBodyDataRate = null;
        options.Limits.MinResponseDataRate = null;
        options.Limits.KeepAliveTimeout = TimeSpan.FromMinutes(2);
        options.Limits.RequestHeadersTimeout = TimeSpan.FromSeconds(30);
    });
}
else
{
    builder.Services.Configure<KestrelServerOptions>(options =>
    {
        options.ConfigureEndpointDefaults(listenOptions =>
        {
            listenOptions.Protocols = HttpProtocols.Http2;
        });
        
        options.Limits.MinRequestBodyDataRate = null;
        options.Limits.MinResponseDataRate = null;
        options.Limits.KeepAliveTimeout = TimeSpan.FromMinutes(2);
        options.Limits.RequestHeadersTimeout = TimeSpan.FromSeconds(30);
    });
}

var app = builder.Build();

app.UseRouting();

app.MapGrpcService<VaultGrpcService>();
app.MapGrpcService<PaymentsGrpcService>();
app.MapGrpcService<CardOperationsGrpcService>();
app.MapGrpcReflectionService();

var logger = app.Services.GetRequiredService<ILogger<Program>>();
logger.LogInformation("Fabric.Data gRPC services registered with reflection support (Vault, Payments, CardOperations).");

app.MapGet("/", () => "Communication with gRPC endpoints must be made through a gRPC client.");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "Fabric.Data" }));

app.Run();
