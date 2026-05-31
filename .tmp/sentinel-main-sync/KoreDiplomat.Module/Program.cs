using Common.Fabric;
using FleetToolsClient;
using ControlPlaneEvents;
using SovereignEnvelope;
using KoreDiplomat.Module;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .WriteTo.Console()
    .WriteTo.File("logs/kore-diplomat-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

builder.Services.AddSovereignEnvelope();
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddControlPlaneEvents();
builder.Services.AddFleetToolsClient(builder.Configuration);
builder.Services.AddKoreDiplomatServices();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "KoreDiplomat", Version = "v1" });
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
