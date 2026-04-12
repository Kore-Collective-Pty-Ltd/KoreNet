var builder = WebApplication.CreateBuilder(args);
builder.Services.AddControllers();
builder.Services.AddHealthChecks();
var app = builder.Build();
app.MapHealthChecks("/health");
app.MapGet("/ready", () => Results.Ok(new { status = "ready", service = "teams-integration", version = "7.7.7" }));
app.MapControllers();
app.Run();
