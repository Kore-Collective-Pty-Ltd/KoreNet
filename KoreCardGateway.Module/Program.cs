using KoreCardGateway.Module;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddKoreCardGateway(builder.Configuration);
builder.Services.AddHealthChecks();
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

builder.WebHost.ConfigureKestrel(o => o.ListenAnyIP(8080));

var app = builder.Build();

app.MapHealthChecks("/health");
app.MapHealthChecks("/healthz");
app.MapGet("/", () => Results.Ok(new { service = "KoreCardGateway", version = "7.7.7", status = "running" }));
app.MapGet("/version", () => Results.Ok(new { version = "7.7.7", module = "KoreCardGateway" }));
app.MapControllers();

app.Run();
