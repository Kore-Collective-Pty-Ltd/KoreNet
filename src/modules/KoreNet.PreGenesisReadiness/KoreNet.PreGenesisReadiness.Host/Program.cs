using KoreNet.PreGenesisReadiness.Host;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddPreGenesisReadiness(builder.Configuration);

// The only deployment that schedules assessments. Consuming services take the
// types above without also becoming a scheduler.
builder.Services.AddPreGenesisReadinessScheduler();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

var app = builder.Build();

app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "pre-genesis-readiness", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "pre-genesis-readiness", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "pre-genesis-readiness", version = "7.7.7" }));

Console.WriteLine("KoreNet v7.7.7 pre-genesis-readiness service starting...");

app.Run();
