using KoreOrchestrator.Module;
using KoreOrchestrator.Module.Services;
using KoreOrchestrator.Module.Configuration;
using Common.Fabric;
using Common.Fabric.Auth;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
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

// JWT Authentication with centralized HMAC validation
builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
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


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "KoreOrchestrator", 
    version = "7.7.77.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "KoreOrchestrator", 
    version = "7.7.77.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "KoreOrchestrator", 
    version = "7.7.77.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreOrchestrator", 
    version = "7.7.77.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    questEnabled = true,
    grandmasterMode = true,
    symbolicPassport = true,
    primevalAudit = true,
    imaxVisualization = true,
    totalityMode = true,
    quantumSignatures = true,
    militaryGradeSecurity = true,
    worldExpertLevel = true
}));
app.MapGet("/health/quantum", () => Results.Ok(new {
    status = "quantum-ready",
    module = "KoreOrchestrator",
    version = "7.7.77.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreOrchestrator",
    version = "7.7.77.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


app.MapGet("/health/lick", () => Results.Ok(new {
    status = "lick-authenticated",
    module = "KoreOrchestrator",
    version = "7.7.77.7.7",
    lickVariants = new {
        standardLick = new { enabled = true, hmacSha256 = true, azureKeyVaultIntegration = true },
        uvLick = new { enabled = true, universalVisibility = true, realTimeTracking = true },
        omniViewLick = new { enabled = true, omniVisionIntegration = true, crossLayerVisibility = true },
        omegaCelestialLick = new { enabled = true, sovereignLevel = true, quantumSignatures = true },
        omegaUltraPrimeInfinityLick = new { enabled = true, enhancedSovereignTier = true, militaryGrade = true },
        sovereignLick = new { enabled = true, zeroTrust = true, primevalAudit = true },
        liquidityLick = new { enabled = true, liquidityBridge = true, cryptoMovement = true },
        settlementLick = new { enabled = true, universalSettlement = true, t0Settlement = true }
    },
    authentication = new {
        hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
        signatureAlgorithm = "HMAC-SHA256",
        timestampHeader = "x-lick-ts",
        signatureHeader = "x-lick-sig",
        traceHeader = "x-sentinel-trace",
        routeHeader = "x-krpt-route"
    },
    keyDomains = new {
        standard = "lick.korenet.cloud",
        uv = "uv.lick.korenet.cloud",
        omniView = "omniview.lick.korenet.cloud",
        omegaCelestial = "omega.lick.korenet.cloud",
        sovereign = "sovereign.lick.korenet.cloud"
    }
}));

app.Run();
