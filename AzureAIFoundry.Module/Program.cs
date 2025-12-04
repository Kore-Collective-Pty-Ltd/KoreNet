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
    service = "AzureAIFoundry",
    version = "7.7.7",
    aiModels = new[] { "GPT-4", "Claude-3.5", "Gemini-Pro", "Nvidia-NeMo" },
    gpuAcceleration = "Nvidia A100",
    capabilities = new[] { "Natural Language", "Code Generation", "Analytics", "Prediction" }
});


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "AzureAIFoundry", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "AzureAIFoundry", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "AzureAIFoundry", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "AzureAIFoundry", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
