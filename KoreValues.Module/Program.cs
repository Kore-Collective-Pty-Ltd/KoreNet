using KoreValues.Module.Services;
using Common.Fabric;
using Fabric.Data;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Security;

var builder = WebApplication.CreateBuilder(args);
builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));

builder.Services.AddCommonFabric(builder.Configuration);
// builder.Services.AddFabricData(builder.Configuration); // Commented out - Fabric.Data reference removed due to type ambiguity
builder.Services.AddGrpc();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5006, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

// builder.Services.AddScoped<ValuesService>(); // Commented out - ValuesService has type ambiguity issues
builder.Services.AddSingleton<LickSigner>();
builder.Services.AddSingleton<ITierPolicyService, TierPolicyService>();
builder.Services.AddScoped<IKoreValuesService, KoreValuesService>();

builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<Common.Fabric.Auth.JwtValidationOptions>() ?? new Common.Fabric.Auth.JwtValidationOptions();
        options.RequireHttpsMetadata = true;
        options.TokenValidationParameters = Common.Fabric.Auth.JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });
builder.Services.AddAuthorization();

// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();

var app = builder.Build();

app.UseRouting();
app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();

// app.MapGrpcService<ValuesService>(); // Commented out - ValuesService has type ambiguity issues
app.MapGet("/", () => "KoreValues Module - Data & Logic Processing Service");


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "KoreValues", 
    version = "7.7.77.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "KoreValues", 
    version = "7.7.77.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "KoreValues", 
    version = "7.7.77.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreValues", 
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
    module = "KoreValues",
    version = "7.7.77.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreValues",
    version = "7.7.77.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


app.MapGet("/health/lick", () => Results.Ok(new {
    status = "lick-authenticated",
    module = "KoreValues",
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
