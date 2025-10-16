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
app.Run();

record NotificationRequest(string Message, string? Title, string Level);
