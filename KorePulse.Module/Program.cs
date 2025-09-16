using KorePulse.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddGrpc();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5004, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

builder.Services.AddScoped<PulseService>();
builder.Services.AddScoped<KorePulse.Module.Services.IBankSideGrpcService, KorePulse.Module.Services.BankSideGrpcService>();

var app = builder.Build();

app.MapGrpcService<PulseService>();
app.MapGet("/", () => "KorePulse Module - Monitoring & Ingestion Service");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KorePulse.Module" }));

app.Run();
