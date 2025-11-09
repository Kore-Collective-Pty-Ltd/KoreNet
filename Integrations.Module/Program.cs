using Grpc.Health.V1;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddControllers();
builder.Services.AddHealthChecks();

var app = builder.Build();
app.MapHealthChecks("/health");

app.MapGet("/", () => new
{
    service = "Integrations",
    version = "7.7.7",
    integrations = new[] { "SWIFT", "SEPA", "FedWire", "CIPS", "Blockchain", "Azure", "AWS" }
});

app.Run();
