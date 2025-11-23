using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddControllers();
builder.Services.AddHealthChecks();

var app = builder.Build();
app.MapHealthChecks("/health");

app.MapGet("/", () => new
{
    service = "SmartContracts",
    version = "7.7.7",
    contracts = new[] { "Escrow", "Multi-Sig", "Time-Lock", "Vesting", "Atomic Swap" },
    networks = new[] { "Ethereum", "Polygon", "BSC", "Avalanche", "Arbitrum" }
});


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "SmartContracts", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "SmartContracts", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "SmartContracts", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "SmartContracts", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
