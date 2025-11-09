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

app.Run();
