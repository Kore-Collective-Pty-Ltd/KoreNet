using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.OpenApi.Models;
using OmniView.Module;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "OmniView Visibility and Intelligence Suite API",
        Version = "v7.7.7",
        Description = "End-to-end observability across KoreVault, KoreLedger, KoreID, KorePulse, KoreChain, KorePay rails, webhooks, and connected banks",
        Contact = new OpenApiContact
        {
            Name = "Kore Collective",
            Email = "support@korenet.cloud",
            Url = new Uri("https://korenet.cloud")
        }
    });
});

builder.Services.AddOmniViewServices(builder.Configuration);

builder.Services.AddHealthChecks();

builder.Services.AddCors(options =>
{
    options.AddPolicy("OmniViewCors", policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

builder.Logging.AddConsole();
builder.Logging.AddDebug();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI(c =>
    {
        c.SwaggerEndpoint("/swagger/v1/swagger.json", "OmniView API v7.7.7");
        c.RoutePrefix = "swagger";
    });
}

app.UseSwagger();
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "OmniView API v7.7.7");
    c.RoutePrefix = "swagger";
});

app.UseCors("OmniViewCors");

app.UseRouting();

app.UseAuthorization();

app.MapControllers();

app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => Results.Json(new
{
    Service = "OmniView Visibility and Intelligence Suite",
    Version = "7.7.7",
    Edition = "Omega Ultra Sovereign Edition",
    Status = "Running",
    Timestamp = DateTime.UtcNow,
    Endpoints = new[]
    {
        "/api/v1/omniview/visibility",
        "/api/v1/omniview/ledger",
        "/api/v1/omniview/beneficiaries",
        "/api/v1/omniview/traces",
        "/api/v1/omniview/krpt",
        "/api/v1/omniview/console",
        "/swagger",
        "/health"
    }
}));

app.Logger.LogInformation("OmniView Visibility and Intelligence Suite v7.7.7 starting...");
app.Logger.LogInformation("Omega Ultra Sovereign Edition - End-to-end observability across KoreNet systems");

app.Run();
