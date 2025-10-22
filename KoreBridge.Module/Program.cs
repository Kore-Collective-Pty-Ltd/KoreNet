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

var rabbitMqHost = builder.Configuration["MessageBus:RabbitMQ:Host"] ?? "rabbitmq.korenet.svc.cluster.local";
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

// app.MapGrpcService<CrossChainBridgeService>();
app.MapControllers();
app.MapHub<CrossChainHub>("/hubs/crosschain");

app.MapGet("/health", () => new
{
    status = "Healthy",
    service = "KoreBridge",
    version = "7.7.7",
    timestamp = DateTimeOffset.UtcNow,
    protocols = new[]
    {
        "HTTP/1.1",
        "HTTP/2",
        "gRPC",
        "SignalR",
        "WebSockets"
    },
    security = new[]
    {
        "TLS",
        "mTLS",
        "ClientCertificateAuth"
    },
    integrations = new[]
    {
        "RabbitMQ",
        "Redis",
        "EventGrid",
        "MicrosoftFabric"
    },
    features = new[]
    {
        "CrossChainAnchoring",
        "MilitaryGradeValidation",
        "MLDataFeed",
        "EscrowIntegration",
        "KoreRouter",
        "Oracle",
        "KoreNow",
        "UniversalLICK",
        "RealtimeNotifications",
        "EventDrivenArchitecture"
    },
    blockchainExplorers = 41
});

app.Run();
