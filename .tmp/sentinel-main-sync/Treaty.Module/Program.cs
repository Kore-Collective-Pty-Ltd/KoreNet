using Common.Fabric;
using FleetToolsClient;
using ControlPlaneEvents;
using SovereignEnvelope;
using Treaty.Module;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .WriteTo.Console(outputTemplate: "[{Timestamp:HH:mm:ss} {Level:u3}] {CorrelationId} {Message:lj}{NewLine}{Exception}")
    .WriteTo.File("logs/treaty-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

builder.Services.AddSovereignEnvelope();
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddControlPlaneEvents();
builder.Services.AddFleetToolsClient(builder.Configuration);
builder.Services.AddTreatyServices();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "Treaty — Sovereign Treaty Registry & Enforcement Engine", Version = "v1" });
});

builder.Services.AddHealthChecks();

var app = builder.Build();
app.UseSovereignEnvelope();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.MapControllers();
app.MapHealthChecks("/health");

app.Run();
