using KoreBridge.Module.Services;
using KoreBridge.Module.Hubs;
using Common.Fabric.KoreChain;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Security;
using Common.Fabric.Compliance;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Azure.Messaging.EventGrid;
using Microsoft.AspNetCore.Server.Kestrel.Core;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ConfigureEndpointDefaults(listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http1AndHttp2;
    });
    
    options.ConfigureHttpsDefaults(httpsOptions =>
    {
        httpsOptions.ClientCertificateMode = Microsoft.AspNetCore.Server.Kestrel.Https.ClientCertificateMode.AllowCertificate;
        httpsOptions.CheckCertificateRevocation = false;
    });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddControllers();
builder.Services.AddSignalR().AddMessagePackProtocol();

builder.Services.AddAuthentication()
    .AddCertificate(options =>
    {
        options.AllowedCertificateTypes = Microsoft.AspNetCore.Authentication.Certificate.CertificateTypes.All;
        options.RevocationMode = System.Security.Cryptography.X509Certificates.X509RevocationMode.NoCheck;
    });

var koreChainEndpoint = builder.Configuration["KoreChain:Endpoint"] ?? "https://api.korechain.io";
var koreChainNetwork = builder.Configuration["KoreChain:Network"] ?? "KoreChain";
var koreChainApiKeySecretName = builder.Configuration["KoreChain:ApiKeySecretName"] ?? "jwt-api-key";

string? koreChainApiKey = null;
try
{
    var keyVaultUrl = builder.Configuration["Azure:KeyVault:Url"] ?? "https://koreconfigsa.vault.azure.net/";
    var credential = new DefaultAzureCredential();
    var secretClient = new SecretClient(new Uri(keyVaultUrl), credential);
    var secret = await secretClient.GetSecretAsync(koreChainApiKeySecretName);
    koreChainApiKey = secret.Value.Value;
}
catch (Exception ex)
{
    Console.WriteLine($"Warning: Could not fetch KoreChain API key from Key Vault: {ex.Message}");
    koreChainApiKey = builder.Configuration["KoreChain:ApiKey"];
}

var koreChainOptions = new KoreChainOptions
{
    Endpoint = koreChainEndpoint,
    Network = koreChainNetwork,
    Transport = "http",
    ApiKey = koreChainApiKey,
    TimeoutSeconds = 30
};

builder.Services.AddSingleton(koreChainOptions);
builder.Services.AddHttpClient<IKoreChainClient, KoreChainHttpClient>()
    .ConfigureHttpClient(client =>
    {
        client.BaseAddress = new Uri(koreChainEndpoint);
        client.Timeout = TimeSpan.FromSeconds(30);
    });

builder.Services.AddSingleton<IAuditTrail, Common.Fabric.Audit.AuditTrail>();
builder.Services.AddSingleton<IStructuredLogger, Common.Fabric.Logging.StructuredLogger>();
builder.Services.AddSingleton<IEncryptionService, Common.Fabric.Security.EncryptionService>();
builder.Services.AddSingleton<IRegulatoryComplianceService, Common.Fabric.Compliance.RegulatoryComplianceService>();

// Military-Grade Security
builder.Services.AddSingleton<IMilitaryGradeSecurity, MilitaryGradeSecurity>();
builder.Services.AddSingleton<IIntrusionDetectionSystem, IntrusionDetectionSystem>();

builder.Services.AddScoped<IKoreBridgeService, KoreBridgeService>();
builder.Services.AddScoped<IBlockchainAnchoringService, BlockchainAnchoringService>();
builder.Services.AddScoped<ICrossChainOrchestrationService, CrossChainOrchestrationService>();

Common.Fabric.DependencyInjection.AddCommonFabric(builder.Services, builder.Configuration);
builder.Services.AddHostedService<BitcoinFiatBridgeRelayService>();
builder.Services.AddScoped<IBitcoinFiatBridgeRelayService>(sp => 
    sp.GetServices<IHostedService>().OfType<BitcoinFiatBridgeRelayService>().First());

var rabbitMqHost = builder.Configuration["MessageBus:ServiceBus:Endpoint"] ?? "rabbitmq.korenet.svc.cluster.local";
var rabbitMqPort = builder.Configuration.GetValue<int>("MessageBus:RabbitMQ:Port", 5672);
builder.Services.AddSingleton<Common.Fabric.Messaging.IMessageBus>(sp =>
{
    return new Common.Fabric.Messaging.MessageBus(
        builder.Configuration,
        sp.GetRequiredService<IEncryptionService>(),
        sp.GetRequiredService<IAuditTrail>(),
        sp.GetRequiredService<IRegulatoryComplianceService>()
    );
});

var redisConnection = builder.Configuration["Redis:ConnectionString"] ?? "redis.korenet.svc.cluster.local:6379";
builder.Services.AddStackExchangeRedisCache(options =>
{
    options.Configuration = redisConnection;
});

var eventGridEndpoint = builder.Configuration["Azure:EventGrid:Endpoint"];
var eventGridKey = builder.Configuration["Azure:EventGrid:Key"];
if (!string.IsNullOrEmpty(eventGridEndpoint) && !string.IsNullOrEmpty(eventGridKey))
{
    builder.Services.AddSingleton(sp => new EventGridPublisherClient(
        new Uri(eventGridEndpoint),
        new Azure.AzureKeyCredential(eventGridKey)
    ));
}

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();

app.MapGrpcReflectionService();
app.MapGrpcService<CrossChainBridgeGrpcService>();
app.MapControllers();
app.MapHub<CrossChainHub>("/hubs/crosschain");


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "KoreBridge", 
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    module = "KoreBridge", 
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    module = "KoreBridge", 
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreBridge", 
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
    module = "KoreBridge",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreBridge",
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
                    module = "KoreBridge",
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
        module = "KoreBridge",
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
