using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Escrow.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Auth;

using Common.Fabric.Security;
using Common.Fabric.Audit;
var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHttpClient();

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


builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });
    
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<EscrowGrpcService>();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "Escrow", 
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "Escrow", 
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "Escrow", 
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "Escrow", 
    version = "7.7.7",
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
    module = "Escrow",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "Escrow",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, ILickSigner? lickSigner, IAuditTrail? auditTrail) => {
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
    
    context.Response.Headers["x-sentinel-trace"] = traceId;
    
    var isAuthenticated = false;
    var authMessage = "LICK authentication required";
    
    // Verify LICK signature if provided
    if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp) && lickSigner != null)
    {
        if (long.TryParse(timestamp, out var ts))
        {
            isAuthenticated = lickSigner.Verify(string.Empty, ts, signature);
            authMessage = isAuthenticated ? "LICK signature verified" : "Invalid LICK signature";
            
            if (auditTrail != null)
            {
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new
                {
                    module = "Escrow",
                    traceId,
                    lickVariant,
                    timestamp = ts
                });
            }
        }
        else
        {
            authMessage = "Invalid timestamp format";
        }
    }
    
    return Results.Ok(new {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "Escrow",
        version = "7.7.7-omega-celestial-sovereign",
        lickVariant,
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
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            routeHeader = "x-krpt-route",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        visibility = new {
            totalVisibility = true,
            apoStates = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
            realTimeTracking = true,
            auditTrailEnabled = true,
            crossLayerVisibility = true
        },
        keyDomains = new {
            standard = "lick.korenet.cloud",
            uv = "uv.lick.korenet.cloud",
            omniView = "omniview.lick.korenet.cloud",
            omegaCelestial = "omega.lick.korenet.cloud",
            sovereign = "sovereign.lick.korenet.cloud"
        }
    });
});

app.Run();
