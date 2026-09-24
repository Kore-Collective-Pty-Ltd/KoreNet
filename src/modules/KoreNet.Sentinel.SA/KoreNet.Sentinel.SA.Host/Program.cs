var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddHttpClient();

var app = builder.Build();

app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "sentinel-sa", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "sentinel-sa", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "sentinel-sa", version = "7.7.7" }));

Console.WriteLine("KoreNet v7.7.7 sentinel-sa service starting...");

app.Run();
