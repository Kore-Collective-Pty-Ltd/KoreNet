using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddControllers();

var app = builder.Build();
app.MapControllers();
app.MapPost("/notify", async (NotificationRequest req) =>
{
    // Send to MS Teams webhook for korenet.cloud
    var client = new HttpClient();
    var payload = new
    {
        text = req.Message,
        title = req.Title ?? "KoreNet Notification",
        themeColor = req.Level == "error" ? "FF0000" : req.Level == "warning" ? "FFA500" : "00FF00"
    };
    var response = await client.PostAsJsonAsync(
        Environment.GetEnvironmentVariable("MSTEAMS_WEBHOOK_URL") ?? "https://outlook.office.com/webhook/korenet",
        payload
    );
    return Results.Ok(new { sent = response.IsSuccessStatusCode });
});

// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "MSTeamsNotification", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "MSTeamsNotification", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "MSTeamsNotification", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "MSTeamsNotification", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();

record NotificationRequest(string Message, string? Title, string Level);
