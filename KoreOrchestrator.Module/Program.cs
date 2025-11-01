using KoreOrchestrator.Module;
using KoreOrchestrator.Module.Services;
using Common.Fabric;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using Serilog;
using RabbitMQ.Client;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .WriteTo.Console()
    .WriteTo.File("logs/kore-orchestrator-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "Kore Orchestrator API", Version = "v7.7.7" });
});

var jwtKey = builder.Configuration["Jwt:Key"] ?? "kore-orchestrator-secret-key-change-in-production";
var jwtIssuer = builder.Configuration["Jwt:Issuer"] ?? "KoreOrchestrator";
var jwtAudience = builder.Configuration["Jwt:Audience"] ?? "KoreNet";

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = jwtIssuer,
            ValidAudience = jwtAudience,
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtKey))
        };
    });

builder.Services.AddAuthorization();

builder.Services.AddScoped<IOmniversalOrchestrationService, OmniversalOrchestrationService>();
builder.Services.AddScoped<IRouterIntegrationService, RouterIntegrationService>();
builder.Services.AddScoped<IOracleIntegrationService, OracleIntegrationService>();
builder.Services.AddScoped<ISettlementIntegrationService, SettlementIntegrationService>();
builder.Services.AddScoped<IEscrowIntegrationService, EscrowIntegrationService>();
builder.Services.AddScoped<IULLIntegrationService, ULLIntegrationService>();
builder.Services.AddScoped<IAIIntegrationService, AIIntegrationService>();
builder.Services.AddScoped<IPersonaValidationService, PersonaValidationService>();
builder.Services.AddScoped<IKIPWorkflowService, KIPWorkflowService>();
builder.Services.AddScoped<IReportPackGenerationService, ReportPackGenerationService>();

builder.Services.AddScoped<IKoreOrchestratorService, KoreOrchestratorService>();
builder.Services.AddScoped<ICrossLevelIntegrationService, CrossLevelIntegrationService>();
builder.Services.AddScoped<IBlockchainIntegrationService, BlockchainIntegrationService>();
builder.Services.AddScoped<IEscrowService, EscrowService>();
builder.Services.AddScoped<IAIEnhancementService, AIEnhancementService>();
builder.Services.AddScoped<IMonitoringService, MonitoringService>();
builder.Services.AddScoped<IValidationService, ValidationService>();

builder.Services.AddKoreOrchestratorServices();

builder.Services.AddSingleton<IConnectionFactory>(sp =>
{
    return new ConnectionFactory
    {
        Uri = new Uri(builder.Configuration.GetConnectionString("RabbitMQ") ?? "amqp://rabbitmq.korenet.svc.cluster.local:5672")
    };
});

builder.Services.AddStackExchangeRedisCache(options =>
{
    options.Configuration = builder.Configuration.GetConnectionString("Redis");
});

builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowAll", policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseCors("AllowAll");
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");

app.MapGrpcService<OmniversalOrchestratorGrpcService>();
app.MapGrpcReflectionService();

Log.Information("Kore Orchestrator v7.7.7 starting with Omniversal Integration...");
app.Run();
