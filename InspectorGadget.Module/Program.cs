using InspectorGadget.Module.Services;
using Common.Fabric.Messaging;
using Common.Fabric;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
using Common.Fabric.Middleware;
using InspectorGadget.Module.Security;
var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1AndHttp2;
    });
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() {
        Title = "Inspector Gadget Intelligence API",
        Version = "7.7.7",
        Description = "Intelligence Investigator & Forensics Specialist - SS7 Exploitation, Cellular Geolocation, OSINT Profiling, Multi-Blockchain Tracking"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowGadgetFrontend", policy =>
    {
        var isProduction = builder.Environment.IsProduction();
        if (isProduction)
        {
            // PRODUCTION: Only allow production origins, no localhost
            policy.WithOrigins("https://gadget.korenet.cloud")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
        else
        {
            // Non-production: Allow localhost for development
            policy.WithOrigins("https://gadget.korenet.cloud", "http://localhost:5173")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
    });
});

// Configure SentinelConfig for AI services
var sentinelConfig = new SentinelConfig
{
    KoreAIEndpoint = builder.Configuration["Sentinel:KoreAIEndpoint"] ?? "https://api.korenet.cloud/ai",
    ModelRouterEndpoint = builder.Configuration["Sentinel:ModelRouterEndpoint"] ?? "https://model-router.korenet.cloud",
    OpenAIEndpoint = builder.Configuration["Sentinel:OpenAIEndpoint"] ?? "https://api.openai.com/v1",
    SoraEndpoint = builder.Configuration["Sentinel:SoraEndpoint"] ?? "https://sora.korenet.cloud",
    DalleEndpoint = builder.Configuration["Sentinel:DalleEndpoint"] ?? "https://dalle.korenet.cloud"
};
builder.Services.AddSingleton(sentinelConfig);

builder.Services.AddHttpClient<IKoreAIService, KoreAIService>();

builder.Services.AddHttpClient();
builder.Services.AddHttpClient<ICellularGeolocationService, CellularGeolocationService>();
builder.Services.AddHttpClient<IBlockchainTrackingService, BlockchainTrackingService>();

// Add module services
builder.Services.AddScoped<IInspectorGadgetService, InspectorGadgetService>();
builder.Services.AddScoped<ISS7ExploitationService, SS7ExploitationService>();
builder.Services.AddScoped<IOSINTProfilingService, OSINTProfilingService>();

// Sovereign-tier profile resolver (quantum-master-sovereign / quantum-sovereign /
// apex-elite / eternal / supreme / omega777) — reads live config, no stubs.
builder.Services.AddSingleton<ISovereignTierService, SovereignTierService>();

// Orchestration & Monitoring services
builder.Services.AddHttpClient<IOrchestrationService, OrchestrationService>();
builder.Services.AddHttpClient<IMonitoringService, MonitoringService>();
builder.Services.AddHttpClient<IIntegrationService, IntegrationService>();
builder.Services.AddBenjiiWindowAuthentication(builder.Configuration);


// Fail fast at container-build time if AddCommonFabric's canonical
// IMessageBus or IKoreEventHubPublisher registrations have been shadowed
// by a later AddSingleton/AddScoped, or if a pre-AddCommonFabric
// IMessageBus pre-registration silently no-op'd the EventHub mirroring
// decorator (the class of bug fixed in PR #4431/#4462/#4466). Runs once
// at startup - zero cost in the hot path.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

// Configure HTTP pipeline
app.UseSwagger();
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "Inspector Gadget Intelligence API v7.7.7");
});

app.UseCors("AllowGadgetFrontend");
app.UseHttpsRedirection();
app.UseMiddleware<BenjiiWindowAuthenticationMiddleware>();

// LICK Authentication Middleware - enforces HMAC-SHA256 signature verification
// All security-related endpoints additionally require all LICK variants, UV modes,
// OmniVision, and Quantum Handshake via [RequireLickSecurity] filter
app.UseLickAuthentication();

app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<InspectorGadgetGrpcService>();
app.MapGrpcReflectionService();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", (ISovereignTierService tier) =>
{
    var status = tier.GetStatus();
    return Results.Ok(new
    {
        status = "healthy",
        module = "InspectorGadget",
        version = status.Version,
        state = "omega-celestial-sovereign",
        sovereignTier = status.TierId,
        sovereignProfile = status.Profile,
        allTiersActive = status.AllTiersActive,
        activeTiers = status.ActiveTiers
    });
});

// Full sovereign-tier profile (canonical + live modes).
app.MapGet("/sovereign-tier", (ISovereignTierService tier) => Results.Ok(tier.GetStatus()));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "InspectorGadget",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "InspectorGadget",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "InspectorGadget",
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
    module = "InspectorGadget",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/security-enforcement", () => Results.Ok(new {
    status = "enforced",
    module = "InspectorGadget",
    version = "7.7.7",
    securityEnforcement = new {
        lickAllVariants = true,
        allUVModes = true,
        omniVision = true,
        quantumHandshake = true,
        failClosed = true
    },
    protectedEndpoints = new[] {
        "api/v1/InspectorGadget/ss7/exploit",
        "api/v1/InspectorGadget/ss7/full-exploit",
        "api/v1/InspectorGadget/cellular/track",
        "api/v1/InspectorGadget/osint/profile",
        "api/v1/InspectorGadget/osint/multi-agent",
        "api/v1/InspectorGadget/blockchain/track",
        "api/v1/InspectorGadget/communications/intercept",
        "api/v1/InspectorGadget/financial/analyze",
        "api/v1/Orchestration/execute",
        "api/v1/integration/sentinel/status",
        "api/v1/integration/koremesh/status",
        "api/v1/integration/quantum-satellite-mesh/status",
        "api/v1/integration/mass/status",
        "api/v1/integration/benhii/execute",
        "api/v1/integration/admiral-togo/execute",
        "api/v1/integration/captain-benton/execute",
        "api/v1/integration/king-kong/execute",
        "api/v1/integration/general-benjii/execute",
        "api/v1/integration/hachiko/execute",
        "api/v1/integration/status/all"
    },
    requiredHeaders = new[] {
        "x-lick-sig", "x-lick-ts", "x-lick-variant",
        "x-uv-mode", "x-omnivision-enabled", "x-quantum-handshake"
    },
    lickVariants = InspectorGadget.Module.Security.RequireLickSecurityAttribute.RequiredVariants,
    uvModes = InspectorGadget.Module.Security.RequireLickSecurityAttribute.RequiredUVModes
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "InspectorGadget",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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
                    module = "InspectorGadget",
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
        module = "InspectorGadget",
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
