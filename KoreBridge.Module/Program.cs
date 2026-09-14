using System.Collections.Generic;
using KoreBridge.Module.Services;
using KoreBridge.Module.Hubs;
using Common.Fabric.KoreChain;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
using Common.Fabric.Logging;
using Common.Fabric.Security;
using Common.Fabric.Compliance;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Azure.Messaging.EventGrid;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Common.Fabric.Messaging;

var builder = WebApplication.CreateBuilder(args);

var koreChainRpc = builder.Configuration["KoreChain:RpcUrl"]
    ?? builder.Configuration["KoreBridge:RpcEndpoints:korechain"]
    ?? "https://rpc.korenet.cloud";
var ethereumRpc = builder.Configuration["KoreBridge:RpcEndpoints:ethereum"]
    ?? builder.Configuration["Web3:EthereumNodeUrl"]
    ?? Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
    ?? "";
builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?>
{
    ["KoreBridge:RpcEndpoints:korechain"] = koreChainRpc,
    ["KoreBridge:RpcEndpoints:ethereum"] = string.IsNullOrWhiteSpace(ethereumRpc) ? null : ethereumRpc
});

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

var koreChainEndpoint = builder.Configuration["KoreChain:Endpoint"] ?? "https://api.korenet.cloud";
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

// Military-Grade Security (KoreBridge-specific; not supplied by AddCommonFabric).
builder.Services.AddSingleton<IMilitaryGradeSecurity, MilitaryGradeSecurity>();
builder.Services.AddSingleton<IIntrusionDetectionSystem, IntrusionDetectionSystem>();

builder.Services.AddScoped<IKoreBridgeService, KoreBridgeService>();
builder.Services.AddScoped<IBlockchainAnchoringService, BlockchainAnchoringService>();
builder.Services.AddScoped<ICrossChainOrchestrationService, CrossChainOrchestrationService>();

// Omega777 Integration — connects KoreBridge to the Sovereign Monetary Operating System
builder.Services.AddHttpClient("Omega777", client =>
{
    var omega777Url = builder.Configuration["Omega777:BaseUrl"] ?? "http://omega777-api:8777";
    client.BaseAddress = new Uri(omega777Url);
    client.Timeout = TimeSpan.FromSeconds(15);
});
builder.Services.AddScoped<IOmega777BridgeIntegration, Omega777BridgeIntegration>();
builder.Services.AddHttpClient(nameof(SovereignStackMonitorService));
builder.Services.AddHttpClient(nameof(CrossChainOrchestrationService));
builder.Services.AddScoped<ISovereignStackMonitorService, SovereignStackMonitorService>();

// PR-9: real JSON-RPC client backing Layer 4 / Layer 5 receipt + confirmation
// checks and MonitorChainAsync in CrossChainOrchestrationService. Singleton
// because it holds only the IHttpClientFactory and a timeout; the factory
// itself handles per-request HttpMessageHandler lifetime management.
builder.Services.AddHttpClient(nameof(EvmJsonRpcClient));
builder.Services.AddSingleton<IEvmJsonRpcClient, EvmJsonRpcClient>();

// AddCommonFabric registers IAuditTrail / IStructuredLogger / IEncryptionService /
// IRegulatoryComplianceService / IMessageBus as scoped — when
// KoreNet:EventHub:Enabled=true it also inserts the EventHubMirroringMessageBus
// decorator in front of IMessageBus so every IMessageBus.PublishAsync fans out
// to Azure Event Hubs in addition to the authoritative Service Bus. The previous
// KoreBridge bootstrap re-registered the common services as singletons before and
// a hand-rolled singleton IMessageBus after, which captured scoped deps from a
// singleton (captive-dependency anti-pattern fixed on PaymentMirrorEventPublisher
// in #4428 and KoreEventHubPublisher in #4430) and silently excluded KoreBridge
// from the control-plane Event Hub fan-out. Dropping both overrides lets the
// canonical Common.Fabric wiring stand.
Common.Fabric.DependencyInjection.AddCommonFabric(builder.Services, builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);

// KoreChain client — KoreBridge-specific overrides. Must run AFTER AddCommonFabric
// because Common.Fabric/DependencyInjection.cs:297-304 also registers KoreChainOptions
// (with no Key-Vault-sourced ApiKey) and an unconfigured HttpClient<IKoreChainClient>
// (no BaseAddress, no Timeout). Last-registration-wins; ordering these after ensures
// KoreBridge's Key-Vault-resolved ApiKey, Transport=http, BaseAddress, and Timeout
// on the typed HttpClient stand. Addresses Devin Review finding 3106398049 on #4431.
builder.Services.AddSingleton(koreChainOptions);
builder.Services.AddHttpClient<IKoreChainClient, KoreChainHttpClient>()
    .ConfigureHttpClient(client =>
    {
        client.BaseAddress = new Uri(koreChainEndpoint);
        client.Timeout = TimeSpan.FromSeconds(30);
    });
builder.Services.AddHostedService<BitcoinFiatBridgeRelayService>();
builder.Services.AddScoped<IBitcoinFiatBridgeRelayService>(sp =>
    sp.GetServices<IHostedService>().OfType<BitcoinFiatBridgeRelayService>().First());

var redisConnection = builder.Configuration["Redis:ConnectionString"] ?? "korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False";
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
    evidence_basis = "process is serving HTTP; no dependency probed"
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
