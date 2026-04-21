using KoreVirtualCardManager.Module;
using KoreVirtualCardManager.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddHealthChecks();
builder.Services.AddKoreVirtualCardManager();

var app = builder.Build();

app.UseRouting();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/ready");
app.MapGet("/", () => Results.Ok(new { service = "KoreVirtualCardManager", version = "7.7.7", status = "running" }));

app.Run();
