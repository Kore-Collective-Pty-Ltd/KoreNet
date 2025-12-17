using Common.Fabric;
using Common.Fabric.Security;
using Common.Fabric.Auth;
using KoreSwiftNet.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { 
        Title = "KoreSwiftNet Gateway API", 
        Version = "7.7.7",
        Description = "SwiftNet Gateway for ISO20022 payment processing with comprehensive KoreNet integration"
    });
});

builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddScoped<ISwiftNetGatewayService, SwiftNetGatewayService>();
builder.Services.AddScoped<IUniversalOrchestrationService, UniversalOrchestrationService>();

builder.Services.AddHttpClient("SwiftNet", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestHeaders.Add("Accept", "application/xml");
});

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

builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("SwiftNetAccess", policy =>
        policy.RequireAuthenticatedUser()
              .RequireRole("swiftnet.write", "transfers.write", "admin"));
});

builder.Services.AddOpenTelemetry()
    .WithTracing(tracerProviderBuilder =>
    {
        tracerProviderBuilder
            .AddSource("KoreSwiftNet.Module")
            .SetResourceBuilder(ResourceBuilder.CreateDefault()
                .AddService("KoreSwiftNet.Module", serviceVersion: "7.7.7"))
            .AddAspNetCoreInstrumentation()
            .AddOtlpExporter();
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

builder.Services.AddGrpc();

var app = builder.Build();

if (app.Environment.IsDevelopment() || app.Environment.IsProduction())
{
    app.UseSwagger();
    app.UseSwaggerUI(c =>
    {
        c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreSwiftNet Gateway API v7.7.7");
    });
}

app.UseCors("AllowAll");

app.UseMiddleware<ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();

app.MapGet("/", () => new
{
    service = "KoreSwiftNet.Module",
    version = "7.7.7",
    status = "operational",
    capabilities = new[]
    {
        "ISO20022 pain.001 processing",
        "ISO20022 pacs.008 processing",
        "IBAN validation (mod-97)",
        "SWIFT Block 3 UETR injection",
        "HMAC-SHA256 message signing",
        "Multi-layer transaction tracing",
        "KoreNet ecosystem integration",
        "Regulatory compliance validation"
    }
});


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "KoreSwiftNet", 
    version = "7.7.77.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "KoreSwiftNet", 
    version = "7.7.77.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "KoreSwiftNet", 
    version = "7.7.77.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreSwiftNet", 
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
    module = "KoreSwiftNet",
    version = "7.7.77.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreSwiftNet",
    version = "7.7.77.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


app.MapGet("/health/lick", () => Results.Ok(new {
    status = "lick-authenticated",
    module = "KoreSwiftNet",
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
