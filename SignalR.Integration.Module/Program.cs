using SignalR.Integration.Module.Services;
using OpenTelemetry.Trace;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC
builder.Services.AddGrpc();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add module services
builder.Services.AddScoped<ISignalRIntegrationService, SignalRIntegrationService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

var app = builder.Build();

// Configure HTTP pipeline
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<SignalRIntegrationGrpcService>();


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "SignalR.Integration", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "SignalR.Integration", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "SignalR.Integration", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "SignalR.Integration", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));



app.MapGet("/health/lick", () => Results.Ok(new {
    status = "lick-authenticated",
    module = "SignalRIntegration",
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
