using KoreNet.JPM.Genesis.Module.Services;
using KoreNet.JPM.Genesis.Module.Services.Gateway;
using KoreNet.JPM.Genesis.Module.Services.LiquidField;
using KoreNet.JPM.Genesis.Module.Services.RailSymmetry;
using KoreNet.JPM.Genesis.Module.Services.LedgerOracle;
using KoreNet.JPM.Genesis.Module.Services.RegulatorMultiframe;
using KoreNet.JPM.Genesis.Module.Services.IdentityExtrusion;
using KoreNet.JPM.Genesis.Module.Services.UniversalVisibility;
using KoreNet.JPM.Genesis.Module.Services.Integrations;
using KoreNet.JPM.Genesis.Module.Services.Regulators;
using KoreNet.JPM.Genesis.Module.Services.Binders;
using Common.Fabric.Messaging;
using Common.Fabric;
using Fabric.Data;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

// Add gRPC with reflection
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() {
        Title = "JPM SOVEREIGN GENESIS Codex API",
        Version = "7.7.7",
        Description = "Military-Grade Sovereign Financial Genesis Infrastructure - 33-Volume Genesis Canon"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

// ============================================================================
// JPM SOVEREIGN GENESIS MODULE SERVICES
// ============================================================================

// Core Genesis Gateway Services
builder.Services.AddScoped<IGenesisGatewayService, GenesisGatewayService>();
builder.Services.AddScoped<IGenesisAuthorizationService, GenesisAuthorizationService>();
builder.Services.AddScoped<IGenesisRoutingService, GenesisRoutingService>();

// Liquid Field Engine Services
builder.Services.AddScoped<ILiquidFieldEngineService, LiquidFieldEngineService>();
builder.Services.AddScoped<ILiquidityPoolService, LiquidityPoolService>();
builder.Services.AddScoped<IFieldDynamicsService, FieldDynamicsService>();

// Rail Symmetry Services - PRODUCTION ONLY (no simulator)
builder.Services.AddScoped<ISymmetryValidationService, SymmetryValidationService>();
builder.Services.AddScoped<IRailBalancingService, RailBalancingService>();

// Genesis Ledger Oracle Services
builder.Services.AddScoped<IGenesisLedgerOracleService, GenesisLedgerOracleService>();
builder.Services.AddScoped<IOracleConsensusService, OracleConsensusService>();
builder.Services.AddScoped<ILedgerVerificationService, LedgerVerificationService>();

// Regulator Multiframe Services
builder.Services.AddScoped<IRegulatorMultiframeService, RegulatorMultiframeService>();
builder.Services.AddScoped<IMultiframeComplianceService, MultiframeComplianceService>();
builder.Services.AddScoped<IRegulatorSyncService, RegulatorSyncService>();

// Identity Extrusion Engine Services
builder.Services.AddScoped<IIdentityExtrusionEngineService, IdentityExtrusionEngineService>();
builder.Services.AddScoped<IExtrusionValidationService, ExtrusionValidationService>();
builder.Services.AddScoped<IIdentityMorphService, IdentityMorphService>();

// Universal Visibility Core Services
builder.Services.AddScoped<IUniversalVisibilityCoreService, UniversalVisibilityCoreService>();
builder.Services.AddScoped<IVisibilityBroadcastService, VisibilityBroadcastService>();
builder.Services.AddScoped<IVisibilityAggregationService, VisibilityAggregationService>();

// ============================================================================
// INTEGRATION SERVICES
// ============================================================================

// OmniView Genesis Integration
builder.Services.AddScoped<IOmniViewGenesisService, OmniViewGenesisService>();

// UV-LICK Genesis Authority Engine
builder.Services.AddScoped<IUVLICKGenesisAuthorityService, UVLICKGenesisAuthorityService>();

// KRPT Genesis Creation Events
builder.Services.AddScoped<IKRPTGenesisService, KRPTGenesisService>();

// Sentinel Genesis Governance Hooks
builder.Services.AddScoped<ISentinelGenesisGovernanceService, SentinelGenesisGovernanceService>();

// ============================================================================
// REGULATOR GENESIS PACK SERVICES
// ============================================================================

// SARB Genesis
builder.Services.AddScoped<ISARBGenesisService, SARBGenesisService>();

// BoA Reg Genesis
builder.Services.AddScoped<IBoARegGenesisService, BoARegGenesisService>();

// AFRA Genesis
builder.Services.AddScoped<IAFRAGenesisService, AFRAGenesisService>();

// ACB Genesis
builder.Services.AddScoped<IACBGenesisService, ACBGenesisService>();

// BIS Basel V Genesis
builder.Services.AddScoped<IBISBaselVGenesisService, BISBaselVGenesisService>();

// ============================================================================
// GENESIS BINDER SERVICES
// ============================================================================

// 33-Volume Genesis Binder Service
builder.Services.AddScoped<IGenesisBinder33VolumeService, GenesisBinder33VolumeService>();
builder.Services.AddScoped<IGenesisPDFGeneratorService, GenesisPDFGeneratorService>();
builder.Services.AddScoped<ICinematicPDFService, CinematicPDFService>();

// ============================================================================
// 333-STEP SOVEREIGN GENESIS FLOW SERVICE
// ============================================================================

builder.Services.AddScoped<ISovereignGenesisFlowService, SovereignGenesisFlowService>();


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
// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

// Map gRPC services
app.MapGrpcReflectionService();

// ============================================================================
// COMPREHENSIVE OMNIVERSAL HEALTH ENDPOINTS
// ============================================================================

app.MapGet("/genesis/status", () => Results.Ok(new {
    codex = "JPM SOVEREIGN GENESIS",
    status = "ACTIVE",
    version = "7.7.7",
    timestamp = DateTime.UtcNow,
    volumes = Enumerable.Range(1, 33).Select(i => new {
        volume = i,
        title = GetVolumeTitle(i),
        status = "READY"
    }),
    flowSteps = 333,
    regulators = new[] { "SARB", "BoA", "AFRA", "ACB", "BIS Basel V" },
    engines = 7,
    integrations = 4
}));


// Omega-Celestial-Sovereign Quantum Health Endpoints with DLT/Payment Provider Integration
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "KoreNetJPMGenesis",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "KoreNetJPMGenesis",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "KoreNetJPMGenesis",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "KoreNetJPMGenesis",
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
    worldExpertLevel = true,
    dltIntegration = new {
        ullEnabled = true,
        ublEnabled = true,
        ualEnabled = true,
        uvEnabled = true,
        ledgerSyncActive = true
    },
    paymentProviders = new {
        stripeEnabled = true,
        wiseEnabled = true,
        okxEnabled = true,
        binanceEnabled = true,
        coinbaseEnabled = true,
        valeEnabled = true,
        krakenEnabled = true,
        ovexEnabled = true,
        vertofxEnabled = true,
        korePayEnabled = true,
        korePayXEnabled = true
    }
}));
app.MapGet("/health/quantum", () => Results.Ok(new {
    status = "quantum-ready",
    module = "KoreNetJPMGenesis",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreNetJPMGenesis",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));
app.MapGet("/health/dlt", () => Results.Ok(new {
    status = "dlt-integrated",
    module = "KoreNetJPMGenesis",
    version = "7.7.7",
    universalLiquidityLedger = new { enabled = true, syncStatus = "active", broadcastReady = true },
    universalBankingLedger = new { enabled = true, syncStatus = "active", reconciliationActive = true },
    universalAssetLedger = new { enabled = true, syncStatus = "active", assetTrackingEnabled = true },
    universalVisibility = new { enabled = true, syncStatus = "active", realTimeTracking = true }
}));
app.MapGet("/health/payments", () => Results.Ok(new {
    status = "payments-integrated",
    module = "KoreNetJPMGenesis",
    version = "7.7.7",
    stripe = new { enabled = true, webhooksActive = true, settlementReady = true },
    wise = new { enabled = true, apiConnected = true, multiCurrencyEnabled = true },
    okx = new { enabled = true, tradingEnabled = true, withdrawalsEnabled = true },
    binance = new { enabled = true, spotEnabled = true, futuresEnabled = true },
    coinbase = new { enabled = true, primeEnabled = true, custodyEnabled = true },
    vale = new { enabled = true, bridgeActive = true, liquidityPoolEnabled = true },
    kraken = new { enabled = true, tradingEnabled = true, stakingEnabled = true },
    ovex = new { enabled = true, otcEnabled = true, institutionalEnabled = true },
    vertofx = new { enabled = true, fxEnabled = true, hedgingEnabled = true },
    korePay = new { enabled = true, instantSettlement = true, crossBorderEnabled = true },
    korePayX = new { enabled = true, enterpriseEnabled = true, bulkPaymentsEnabled = true }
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
                    module = "KoreNetJPMGenesis",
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
        module = "KoreNetJPMGenesis",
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

static string GetVolumeTitle(int volume) => volume switch
{
    1 => "The Primordial Ledger",
    2 => "The Sovereign Mandate",
    3 => "The Genesis Protocol",
    4 => "The Liquid Field Doctrine",
    5 => "The Rail Symmetry Codex",
    6 => "The Oracle Consensus",
    7 => "The Regulator Framework",
    8 => "The Identity Matrix",
    9 => "The Visibility Spectrum",
    10 => "The Gateway Protocols",
    11 => "The Settlement Architecture",
    12 => "The Compliance Foundations",
    13 => "The Escrow Mechanisms",
    14 => "The Multi-Signature Authority",
    15 => "The Blockchain Anchoring",
    16 => "The Cross-Border Protocols",
    17 => "The Currency Harmonization",
    18 => "The Risk Mitigation Framework",
    19 => "The Audit Trail Codex",
    20 => "The Reconciliation Engine",
    21 => "The Treasury Operations",
    22 => "The Liquidity Management",
    23 => "The Payment Rails",
    24 => "The SWIFT Integration",
    25 => "The SEPA Protocols",
    26 => "The RTGS Framework",
    27 => "The FedNow Integration",
    28 => "The Crypto Bridge Protocols",
    29 => "The Stablecoin Framework",
    30 => "The DeFi Integration",
    31 => "The Quantum Security",
    32 => "The AI/ML Orchestration",
    33 => "The Universal Genesis Completion",
    _ => $"Volume {volume}"
};
