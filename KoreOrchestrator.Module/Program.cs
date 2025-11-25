using KoreOrchestrator.Module;
using KoreOrchestrator.Module.Services;
using KoreOrchestrator.Module.Configuration;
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

builder.Services.AddComprehensiveSwagger();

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

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(80, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });
    
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI(options =>
{
    options.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet Orchestrator API v7.7.7");
    options.SwaggerEndpoint("/swagger/openbanking/swagger.json", "OpenBanking API v3.1");
    options.SwaggerEndpoint("/swagger/swift/swagger.json", "SWIFT Integration API");
    options.SwaggerEndpoint("/swagger/dashboards/swagger.json", "Dashboards & Monitoring API");
    options.SwaggerEndpoint("/swagger/reporting/swagger.json", "Reporting & Analytics API");
    
    options.RoutePrefix = "swagger";
    options.DocumentTitle = "KoreNet Orchestrator - Comprehensive API Documentation";
    options.DisplayRequestDuration();
    options.EnableDeepLinking();
    options.EnableFilter();
    options.ShowExtensions();
    options.EnableValidator();
    options.SupportedSubmitMethods(
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Get,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Post,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Put,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Delete,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Patch
    );
});

app.UseCors("AllowAll");
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");

app.MapGrpcService<OmniversalOrchestratorGrpcService>();
app.MapGrpcReflectionService();

Log.Information("Kore Orchestrator v7.7.7 starting with Omniversal Integration...");

// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreOrchestrator", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreOrchestrator", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreOrchestrator", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreOrchestrator", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
