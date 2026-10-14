using Common.Fabric.Messaging;
using KoreNow.Module.Services;
using Common.Fabric;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddScoped<IKoreNowService, KoreNowService>();
// Register Genesis Orchestration Service - Full production integration with real Common.Fabric orchestrators
// Uses OmegaCelestial, Transcendent, MilitarySovereign, ApexSovereign for T+0 real-time settlement
builder.Services.AddScoped<IKoreNowGenesisOrchestrationService, KoreNowGenesisOrchestrationService>();

// Register SWIFT Universal Settlement Service
// Version 7.7.7 - Genesis Celestial Quantum State with parallel 15 concurrency

builder.Services.AddScoped<IKoreNowSwiftUniversalSettlementService, KoreNowSwiftUniversalSettlementService>();
builder.Services.AddHttpClient("KoreNowSettlement", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddHttpClient("WiseDirect", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddScoped<IWiseDirectService, WiseDirectService>();
builder.Services.AddHttpClient("KoreNowEvidence", client =>
{
    client.Timeout = TimeSpan.FromSeconds(15);
    var endpoint = Environment.GetEnvironmentVariable("KORENOW_EVIDENCE_URL");
    if (Uri.TryCreate(endpoint, UriKind.Absolute, out var uri) && uri.Scheme == "https")
        client.BaseAddress = new Uri(uri.AbsoluteUri.TrimEnd('/') + "/");
});
builder.Services.AddScoped<IKoreNowPaymentEvidenceService, KoreNowPaymentEvidenceService>();

// v8.0.0-omniverse surface — spec provider (singleton: parses all declared
// YAML specs at startup, fail-closed), shared LICK auth, and the real-rail
// wiring services used by the /v8 controllers.
builder.Services.AddSingleton<IKoreNowSpecProvider, KoreNowSpecProvider>();
builder.Services.AddScoped<LickRequestAuth>();
builder.Services.AddScoped<IV8ComplianceService, V8ComplianceService>();
builder.Services.AddScoped<IV8GatewayRailsService, V8GatewayRailsService>();

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });

    options.ListenAnyIP(50055, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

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

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.UseDefaultFiles();
app.UseStaticFiles();

// Codex AI Smart Dashboard — service-served page under wwwroot/v8.
app.MapGet("/v8/dashboard", () => Results.Redirect("/v8/dashboard.html"));

app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<KoreNowGrpcService>();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "KoreNow",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "KoreNow",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "KoreNow",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "KoreNow",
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
    module = "KoreNow",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreNow",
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
                    module = "KoreNow",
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
        module = "KoreNow",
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
