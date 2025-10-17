using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddControllers();
builder.Services.AddHealthChecks();

var app = builder.Build();
app.MapHealthChecks("/health");

app.MapGet("/", () => new
{
    service = "Monitoring",
    version = "7.7.7",
    capabilities = new[] { "Metrics Collection", "Log Aggregation", "Distributed Tracing", "Alerting" }
});

app.Run();
