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

app.Run();
