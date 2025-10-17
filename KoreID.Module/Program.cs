using KoreID.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);
builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddGrpc();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5005, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

builder.Services.AddScoped<IdentityService>();
builder.Services.AddScoped<KoreID.Module.Services.IDeploymentIntegrationService, KoreID.Module.Services.DeploymentIntegrationService>();


// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();

var app = builder.Build();

app.MapGrpcService<IdentityService>();
app.MapGet("/", () => "KoreID Module - Identity & Authentication Service");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KoreID.Module" }));

app.Run();
