using KoreNet.Sentinel.SA.Core.Runbooks;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

var app = builder.Build();

app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "sentinel-sa", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "sentinel-sa", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "sentinel-sa", version = "7.7.7" }));

app.MapGet("/api/sentinel-sa/runbooks", () => Results.Ok(SaRunbookDefinitions.All));

Console.WriteLine("KoreNet v7.7.7 sentinel-sa service starting...");

app.Run();
