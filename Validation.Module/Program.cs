using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddControllers();
builder.Services.AddHealthChecks();

var app = builder.Build();
app.MapHealthChecks("/health");

app.MapGet("/", () => new
{
    service = "Validation",
    version = "7.7.7",
    validators = new[] { "Schema", "Business Rules", "Compliance", "Data Integrity", "Cryptographic" }
});

app.Run();
