using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Common.Fabric.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddGrpc();
builder.Services.AddScoped<IKoreIdService, KoreIdService>();
builder.Services.AddLogging();


// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();

var app = builder.Build();

var logger = app.Services.GetRequiredService<ILogger<Program>>();
logger.LogInformation("KoreRouter Module starting...");

app.MapGet("/health", () => "Healthy");

await app.RunAsync();
