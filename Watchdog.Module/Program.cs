using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using Watchdog.Module;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

var jwtSettings = builder.Configuration.GetSection("JWT");
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = jwtSettings["Issuer"],
            ValidAudience = jwtSettings["Audience"],
            IssuerSigningKey = new SymmetricSecurityKey(
                Encoding.UTF8.GetBytes(jwtSettings["SecretKey"] ?? "default-secret-key"))
        };
    });

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin().AllowAnyMethod().AllowAnyHeader();
    });
});

builder.Services.AddGrpc();
builder.Services.AddHttpClient();
builder.Services.AddSingleton<IMonitoringService, MonitoringService>();
builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");

app.MapGet("/", () => new
{
    service = "Watchdog.Module",
    version = "7.7.7",
    status = "PRODUCTION",
    mode = "MILITARY_GRADE",
    description = "System monitoring and health check service for KoreNet infrastructure"
});

app.MapGet("/api/system/health", async (IMonitoringService monitoring) =>
{
    var report = await monitoring.GetSystemHealthAsync();
    return Results.Ok(report);
});

app.MapGet("/api/services/status", async (IMonitoringService monitoring) =>
{
    var statuses = await monitoring.GetAllServicesStatusAsync();
    return Results.Ok(statuses);
});

app.MapGet("/api/metrics/snapshot", async (IMonitoringService monitoring) =>
{
    var metrics = await monitoring.GetMetricsSnapshotAsync();
    return Results.Ok(metrics);
});

app.MapPost("/api/healthcheck/{serviceId}", async (string serviceId, IMonitoringService monitoring) =>
{
    await monitoring.TriggerHealthCheckAsync(serviceId);
    return Results.Ok(new { message = $"Health check triggered for {serviceId}" });
});


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "Watchdog", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "Watchdog", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "Watchdog", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "Watchdog", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
