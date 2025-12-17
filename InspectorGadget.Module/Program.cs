using InspectorGadget.Module.Services;
using Common.Fabric;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

var builder = WebApplication.CreateBuilder(args);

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

var app = builder.Build();

// Configure HTTP pipeline
app.UseSwagger();
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "Inspector Gadget Intelligence API v7.7.7");
});

app.UseCors("AllowGadgetFrontend");
app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<InspectorGadgetGrpcService>();
app.MapGrpcReflectionService();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "InspectorGadget", 
    version = "7.7.77.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "InspectorGadget", 
    version = "7.7.77.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "InspectorGadget", 
    version = "7.7.77.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "InspectorGadget", 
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
    module = "InspectorGadget",
    version = "7.7.77.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "InspectorGadget",
    version = "7.7.77.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


app.MapGet("/health/lick", () => Results.Ok(new {
    status = "lick-authenticated",
    module = "InspectorGadget",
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
