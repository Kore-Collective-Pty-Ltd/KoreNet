using Common.Fabric.Audit;
using KoreBridge.Module.Services;
using UniversalBridges.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddHttpClient();
builder.Services.AddAuthorization();

builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<IKoreBridgeService, KoreBridgeService>();
builder.Services.AddScoped<IUniversalBridgeTopologyService, UniversalBridgeTopologyService>();

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    service = "universal-bridges",
    timestamp = DateTimeOffset.UtcNow
})).AllowAnonymous();

// Readiness depends on the workflow hand-off target, without which no route can be executed.
app.MapGet("/readyz", () =>
{
    var workflowEndpoint = Environment.GetEnvironmentVariable("WORKFLOW_ENGINE_ENDPOINT");
    if (string.IsNullOrWhiteSpace(workflowEndpoint))
    {
        return Results.Json(new
        {
            status = "not-ready",
            reason = "WORKFLOW_ENGINE_ENDPOINT is not configured"
        }, statusCode: StatusCodes.Status503ServiceUnavailable);
    }

    return Results.Ok(new { status = "ready", service = "universal-bridges" });
}).AllowAnonymous();

app.Run();
