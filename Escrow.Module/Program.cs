using Grpc.Health.V1;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using Escrow.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Logging;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHttpClient();

// JWT Authentication
var jwtSecret = builder.Configuration["JWT:SecretKey"] ?? "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade";
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = "korenet.cloud",
            ValidAudience = "api.korenet.cloud",
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
        };
    });

// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();

builder.Services.AddSingleton<IAuditTrail, Common.Fabric.Audit.AuditTrail>();
builder.Services.AddSingleton<IStructuredLogger, Common.Fabric.Logging.StructuredLogger>();

builder.Services.AddScoped<IEnhancedEscrowOrchestrationService, EnhancedEscrowOrchestrationService>();
builder.Services.AddScoped<IKoreIDIntegration, KoreIDIntegrationService>();
builder.Services.AddScoped<IKorePulseIntegration, KorePulseIntegrationService>();
builder.Services.AddScoped<IKoreRouterIntegration, KoreRouterIntegrationService>();
builder.Services.AddScoped<INvidiaAIFoundryIntegration, NvidiaAIFoundryIntegrationService>();
builder.Services.AddScoped<IKoreAIIntegration, KoreAIIntegrationService>();
builder.Services.AddScoped<ISymbolicAIIntegration, SymbolicAIIntegrationService>();
builder.Services.AddScoped<IUniversalModuleOrchestrator, UniversalModuleOrchestratorService>();
builder.Services.AddScoped<IPersonaManager, PersonaManagerService>();
builder.Services.AddScoped<ISmartContractOrchestrator, SmartContractOrchestratorService>();

builder.Services.AddHttpClient("KoreID", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreID:BaseUrl"] ?? "https://koreid.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("KorePulse", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KorePulse:BaseUrl"] ?? "https://pulse.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("KoreRouter", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreRouter:BaseUrl"] ?? "https://router.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(30);
});

builder.Services.AddHttpClient("NvidiaAIFoundry", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["NvidiaAI:BaseUrl"] ?? "https://ai.nvidia.com");
    client.Timeout = TimeSpan.FromSeconds(60);
});

builder.Services.AddHttpClient("KoreAI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreAI:BaseUrl"] ?? "https://ai.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(45);
});

builder.Services.AddHttpClient("UniversalOrchestrator", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UniversalOrchestrator:BaseUrl"] ?? "https://orchestrator.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(60);
});

builder.Services.AddHttpClient("SmartContract", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SmartContract:BaseUrl"] ?? "https://contracts.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(45);
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<HealthService>();


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "Escrow", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "Escrow", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "Escrow", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "Escrow", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "Escrow", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "Escrow", version = "7.7.7" }));

app.Run();

// Health check service
public class HealthService : Grpc.Health.V1.Health.HealthBase
{
    public override Task<Grpc.Health.V1.HealthCheckResponse> Check(
        Grpc.Health.V1.HealthCheckRequest request,
        Grpc.Core.ServerCallContext context)
    {
        return Task.FromResult(new Grpc.Health.V1.HealthCheckResponse
        {
            Status = Grpc.Health.V1.HealthCheckResponse.Types.ServingStatus.Serving
        });
    }
}
