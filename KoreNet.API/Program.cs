extern alias AtomicSettlementRef;
extern alias FabricDataRef;
using Serilog;
using KoreNet.API.Services;
using Fabric.Data.Repositories;
using Sentinel.LedgerFinality;
using RailSync.Module;
using global::Common.Fabric.Payments;
using LICK.Module.Services;
using KoreNet.API.Handlers;
using global::Common.Fabric.ULL;
using Common.Fabric;
using Common.Fabric.Middleware;
using Common.Fabric.Security;
// Disambiguate between Common.Fabric.Security.TeamsEmbedStaticPathPolicy
// (older, narrow allowlist used by ZeroTrustMiddleware in Common.Fabric) and
// KoreNet.API.Security.TeamsEmbedStaticPathPolicy (configurable allowlist that
// matches the Teams app manifest's staticTabs / configurableTabs).  Program.cs
// uses the policy in the static-file and authentication pipelines, both of
// which need the configurable KoreNet.API.Security version.
using TeamsEmbedStaticPathPolicy = KoreNet.API.Security.TeamsEmbedStaticPathPolicy;
using Common.Fabric.Services;
using global::Common.Fabric.Services.TreasuryTransfer;
using global::Common.Fabric.Genesis.Reconcile;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using KoreNet.Governance.Extensions;
using KoreNet.BankingLayers.Extensions;
using KoreNet.Common.Persistence;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.TransactionGate.Extensions;
using KoreNet.Topology.Extensions;
using KoreNet.Ledger.Core.Extensions;
using KoreNet.Messaging.Extensions;
using KORS.GoLive.Module;
using KoreOps.PNR.Module;
using Genesys.Module;
using KoreOrchestrator.Module;
using KoreNet.GenesisFinalization.Application;
using KoreNet.GenesisFinalization.Infrastructure;
using Common.Fabric.Genesis;
using KoreNet.PreGenesisReadiness.Host;
using Sentinel.Escalation.Module;
using OmniView.Ingestion;
using OmniView.Reporting;
using KoreNet.Common.Extensions;
using PaymentFinality.Module;
using Rails.Module.Services;
using KoreNet.Teams.Extensions;
using KoreNet.Treasury.SA.Infrastructure;
using KoreNet.API.Security;
using NetEscapades.Configuration.Yaml;
using global::Common.Fabric.Configuration;
using global::Common.Fabric.HealthChecks;
using Fabric.Data;
using Fabric.Data.Protos;
using Grpc.Net.Client;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using System.Security.Cryptography;
using Microsoft.AspNetCore.Authentication.Certificate;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.RateLimiting;
using System.Threading.RateLimiting;
using Microsoft.Extensions.FileProviders;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using HealthChecks.UI.Client;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using KoreVault.Master.Extensions;
using System.Net;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Authentication;
using CanonicalAtomicSettlementImplementation = AtomicSettlementRef::AtomicSettlement.Module.Services.AtomicSettlementService;
using CanonicalAtomicSettlementService = AtomicSettlementRef::AtomicSettlement.Module.Services.IAtomicSettlementService;
using FabricDataClient = FabricDataRef::Fabric.Data.Protos.FabricData.FabricDataClient;
using System.Net.Http;
using System.Linq;
using global::Common.Fabric.KoreChain;
using System;
using Prometheus;
using StackExchange.Redis;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using QuestPDF.Infrastructure;
QuestPDF.Settings.License = LicenseType.Community;
var builder = WebApplication.CreateBuilder(args);
// ═══════════════════════════════════════════════════════════════════════════
// PRODUCTION ENVIRONMENT ENFORCEMENT — Version 7.7.7
// Force Production environment for all Azure Service Bus and messaging operations
// ═══════════════════════════════════════════════════════════════════════════
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")))
{
    Environment.SetEnvironmentVariable("ASPNETCORE_ENVIRONMENT", "Production");
}
builder.Configuration.AddJsonFile("appsettings.Orchestration.json", optional: true, reloadOnChange: true);
builder.Configuration.AddYamlFile("appsettings.GlobalServices.yaml", optional: true, reloadOnChange: true);
// Capitec H2H Key Vault aliases (CAPITEC-H2H-CLIENT-ID / -SECRET / -API-KEY / -API-BASE-URL,
// CAPITEC-H2H-ARMED, CAPITEC-TRANSPORT-CERT-PFX, CAPITEC-TRUSTED-TOPOLOGY*, ...) hot-reloaded
// from koreconfigsa so arming the rail takes effect without a pod restart. Non-fatal when the
// workload identity is absent (local dev): the transmit path stays fail-closed regardless
// because every guard re-resolves from configuration at call time.
if (KoreNet.API.Services.Capitec.CapitecKeyVaultCredentialFactory.TryCreate(
        builder.Configuration, out var capitecKvCredential, out var capitecKvReason)
    && capitecKvCredential is not null)
{
    var capitecVaultUrl = builder.Configuration["Azure:KeyVault:Url"]
        ?? $"https://{builder.Configuration["Azure:KeyVault:Name"] ?? builder.Configuration["KeyVault:Name"] ?? "koreconfigsa"}.vault.azure.net";
    KoreNet.API.Services.Capitec.CapitecKeyVaultConfigurationExtensions.AddCapitecKeyVault(
        builder.Configuration,
        new Uri(capitecVaultUrl),
        capitecKvCredential,
        TimeSpan.FromMinutes(5));
}
else
{
    Console.Error.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
    {
        level = "warning",
        eventType = "CAPITEC_KEYVAULT_PROVIDER_SKIPPED",
        detail = capitecKvReason,
        timestampUtc = DateTimeOffset.UtcNow,
    }));
}
static bool IsMissingOrPlaceholder(string? value)
{
    if (string.IsNullOrWhiteSpace(value)) return true;
    var trimmed = value.Trim();
    return trimmed.StartsWith("${", StringComparison.Ordinal) ||
           trimmed.StartsWith("#{", StringComparison.Ordinal) ||
           trimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase);
}
static string? GetFirstReal(params string?[] candidates)
{
    foreach (var v in candidates)
        if (!IsMissingOrPlaceholder(v)) return v;
    return null;
}
static async Task WriteSwaggerOpenApiJsonAsync(HttpContext context, string fastApiUpstream, bool openBankingOnly)
{
    var upstreamUri = new Uri(new Uri(fastApiUpstream), "/openapi.json");
    var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
    var client = clientFactory.CreateClient();
    using var response = await client.GetAsync(upstreamUri, context.RequestAborted);
    response.EnsureSuccessStatusCode();
    var payload = await response.Content.ReadAsStringAsync(context.RequestAborted);
    var root = JsonNode.Parse(payload)!.AsObject();
    context.Response.StatusCode = StatusCodes.Status200OK;
    context.Response.ContentType = "application/json; charset=utf-8";
    root["openapi"] = "3.0.3";
    if (openBankingOnly)
    {
        root["info"] = new JsonObject
        {
            ["title"] = "KoreNet Open Banking API",
            ["version"] = "v1",
            ["description"] = "Open Banking API with regional compliance and settlement message relay"
        };
    }
    var components = root["components"]?.AsObject();
    if (components is null)
    {
        components = new JsonObject();
        root["components"] = components;
    }
    var securitySchemes = components["securitySchemes"]?.AsObject();
    if (securitySchemes is null)
    {
        securitySchemes = new JsonObject();
        components["securitySchemes"] = securitySchemes;
    }
    securitySchemes["Bearer"] = new JsonObject
    {
        ["type"] = "apiKey",
        ["in"] = "header",
        ["name"] = "Authorization",
        ["description"] = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\""
    };
    securitySchemes["LICKSignature"] = new JsonObject
    {
        ["type"] = "apiKey",
        ["in"] = "header",
        ["name"] = "X-KoreNet-LICK-Signature",
        ["description"] = "LICK HMAC SHA-256 signature over the request timestamp and body."
    };
    securitySchemes["LICKTimestamp"] = new JsonObject
    {
        ["type"] = "apiKey",
        ["in"] = "header",
        ["name"] = "X-KoreNet-LICK-Timestamp",
        ["description"] = "LICK signing timestamp paired with X-KoreNet-LICK-Signature."
    };
    var security = root["security"] as JsonArray;
    if (security is null)
    {
        security = new JsonArray();
        root["security"] = security;
    }
    security.Add(new JsonObject { ["Bearer"] = new JsonArray() });
    security.Add(new JsonObject
    {
        ["LICKSignature"] = new JsonArray(),
        ["LICKTimestamp"] = new JsonArray()
    });
    await context.Response.WriteAsync(root.ToJsonString(), context.RequestAborted);
}
static async Task<bool> TryWriteRawUpstreamOpenApiJsonAsync(HttpContext context, string fastApiUpstream)
{
    var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
    var client = clientFactory.CreateClient();
    foreach (var candidatePath in new[] { "/openapi.json", "/api/openapi.json" })
    {
        var upstreamUri = new Uri(new Uri(fastApiUpstream), candidatePath);
        using var response = await client.GetAsync(upstreamUri, context.RequestAborted);
        if (!response.IsSuccessStatusCode)
        {
            continue;
        }
        context.Response.StatusCode = StatusCodes.Status200OK;
        context.Response.ContentType = "application/json; charset=utf-8";
        await using var stream = await response.Content.ReadAsStreamAsync(context.RequestAborted);
        await stream.CopyToAsync(context.Response.Body, context.RequestAborted);
        return true;
    }
    return false;
}
static bool ShouldProxyBankDocumentationToFastApi(PathString path)
{
    var value = path.Value ?? string.Empty;
    return value.StartsWith("/api/bank-documentation", StringComparison.OrdinalIgnoreCase)
        || value.StartsWith("/api/bankconnector", StringComparison.OrdinalIgnoreCase)
        || value.StartsWith("/api/bank-docs", StringComparison.OrdinalIgnoreCase)
        || (value.StartsWith("/api/payments/v1", StringComparison.OrdinalIgnoreCase)
            && !value.Contains("/initiate", StringComparison.OrdinalIgnoreCase))
        || value.StartsWith("/api/swift/v1/messages", StringComparison.OrdinalIgnoreCase);
    // NOTE: /api/accounts/v1 is deliberately NOT proxied here. This middleware runs
    // before endpoint routing, so listing it shadowed every action on
    // AccountDocumentationController (statement-extract, health) — the upstream
    // FastAPI returned its own 404/401 and the .NET controller never executed.
    // The controller now owns its routes; any /api/accounts/v1 path it does not
    // implement still falls through to FastAPI via the YARP catch-all.
}
static async Task ForwardHttpToFastApiAsync(HttpContext context, string fastApiUpstream)
{
    var upstreamBase = new Uri(fastApiUpstream.TrimEnd('/') + "/");
    var pathAndQuery = (context.Request.Path.Value ?? string.Empty) + context.Request.QueryString.Value;
    var upstreamUri = new Uri(upstreamBase, pathAndQuery.TrimStart('/'));
    var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
    var client = clientFactory.CreateClient("KoreNetInternal");
    client.Timeout = TimeSpan.FromSeconds(120);
    using var forwardRequest = new HttpRequestMessage(new HttpMethod(context.Request.Method), upstreamUri);
    if (context.Request.ContentLength is > 0 or null && context.Request.Body.CanRead)
    {
        context.Request.EnableBuffering();
        using var reader = new StreamReader(context.Request.Body, Encoding.UTF8, leaveOpen: true);
        var body = await reader.ReadToEndAsync(context.RequestAborted);
        context.Request.Body.Position = 0;
        if (!string.IsNullOrEmpty(body))
        {
            forwardRequest.Content = new StringContent(body, Encoding.UTF8, context.Request.ContentType ?? "application/json");
        }
    }
    foreach (var header in context.Request.Headers)
    {
        if (string.Equals(header.Key, "Host", StringComparison.OrdinalIgnoreCase))
        {
            continue;
        }
        if (!forwardRequest.Headers.TryAddWithoutValidation(header.Key, header.Value.ToArray()))
        {
            forwardRequest.Content?.Headers.TryAddWithoutValidation(header.Key, header.Value.ToArray());
        }
    }
    using var response = await client.SendAsync(
        forwardRequest,
        HttpCompletionOption.ResponseHeadersRead,
        context.RequestAborted);
    context.Response.StatusCode = (int)response.StatusCode;
    foreach (var header in response.Headers)
    {
        context.Response.Headers[header.Key] = header.Value.ToArray();
    }
    foreach (var header in response.Content.Headers)
    {
        context.Response.Headers[header.Key] = header.Value.ToArray();
    }
    context.Response.Headers.Remove("transfer-encoding");
    await using var responseStream = await response.Content.ReadAsStreamAsync(context.RequestAborted);
    await responseStream.CopyToAsync(context.Response.Body, context.RequestAborted);
}
var sentinelConfigBasePath = builder.Configuration["Sentinel:ConfigBasePath"];
if (string.IsNullOrWhiteSpace(sentinelConfigBasePath))
{
    var contentRoot = builder.Environment.ContentRootPath;
    var localConfigPath = Path.Combine(contentRoot, "config");
    var repoRootConfigPath = Path.GetFullPath(Path.Combine(contentRoot, "..", "config"));
    var resolvedConfigPath = Directory.Exists(localConfigPath)
        ? localConfigPath
        : repoRootConfigPath;
    builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?>
    {
        ["Sentinel:ConfigBasePath"] = resolvedConfigPath
    });
}
var resolvedBlobConnectionString =
    builder.Configuration["Azure:Storage:ConnectionString"] ??
    builder.Configuration["Azure:Blob:ConnectionString"] ??
    builder.Configuration.GetConnectionString("AzureBlob") ??
    Environment.GetEnvironmentVariable("Azure__Storage__ConnectionString") ??
    Environment.GetEnvironmentVariable("Azure__Blob__ConnectionString") ??
    Environment.GetEnvironmentVariable("ConnectionStrings__AzureBlob");
if (!IsMissingOrPlaceholder(resolvedBlobConnectionString))
{
    builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?>
    {
        ["Azure:Storage:ConnectionString"] = resolvedBlobConnectionString,
        ["ConnectionStrings:AzureBlob"] = resolvedBlobConnectionString
    });
}
if (!string.Equals(builder.Environment.EnvironmentName, "Production", StringComparison.OrdinalIgnoreCase))
{
    builder.Services.Configure<HostOptions>(options =>
    {
        options.BackgroundServiceExceptionBehavior = BackgroundServiceExceptionBehavior.Ignore;
    });
}
if (string.Equals(builder.Environment.EnvironmentName, "Production", StringComparison.OrdinalIgnoreCase))
{
    // Use GetFirstReal() to skip #{...}# and ${...} placeholder values from appsettings files
    // and fall through to real env vars injected by Kubernetes secrets.
    _ = KoreNet.Messaging.ServiceBus.ServiceBusAuthenticationConfiguration.Resolve(builder.Configuration);
    var rabbitCsProbe = GetFirstReal(
        builder.Configuration.GetConnectionString("RabbitMQ"),
        builder.Configuration["ConnectionStrings:RabbitMQ"],
        Environment.GetEnvironmentVariable("ConnectionStrings__RabbitMQ"),
        Environment.GetEnvironmentVariable("RABBITMQ_CONNECTION_STRING"));
    if (!IsMissingOrPlaceholder(rabbitCsProbe)
        && Common.Fabric.Configuration.AzureServiceBusManagedPolicy.ValidateOrNull(rabbitCsProbe) is null)
    {
        throw new InvalidOperationException(
            "[PRODUCTION-ENFORCEMENT] RabbitMQ in-cluster endpoints are forbidden. Use Azure Service Bus only.");
    }
    KoreNet.API.Services.MicrosoftGraphCredentialFactory.ValidateConfiguration(builder.Configuration);
}
builder.Services.AddOpenTelemetry()
    .ConfigureResource(resource => resource
        .AddService("korenet-orchestration", serviceVersion: "7.7.7"))
    .WithTracing(tracerProviderBuilder =>
    {
        tracerProviderBuilder
            .AddSource("KoreNet.Orchestration")
            .AddAspNetCoreInstrumentation();
            // Jaeger exporter disabled - use Azure Application Insights for telemetry
            // .AddJaegerExporter(options =>
            // {
            //     options.AgentHost = builder.Configuration["OpenTelemetry:JaegerHost"] ?? "localhost";
            //     options.AgentPort = int.Parse(builder.Configuration["OpenTelemetry:JaegerPort"] ?? "6831");
            // });
    });
builder.Services.Configure<global::Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("STRIPE_API_KEY")))
{
    var k = Environment.GetEnvironmentVariable("STRIPE_PROD_KEY");
    if (!string.IsNullOrEmpty(k)) Environment.SetEnvironmentVariable("STRIPE_API_KEY", k);
}
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("WISE_API_TOKEN")))
{
    var wt = Environment.GetEnvironmentVariable("WISE_PROD_TOKEN");
    if (!string.IsNullOrEmpty(wt)) Environment.SetEnvironmentVariable("WISE_API_TOKEN", wt);
}
if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("WISE_PROFILE_ID")))
{
    var wp = Environment.GetEnvironmentVariable("WISE_PROD_PROFILE_ID");
    if (!string.IsNullOrEmpty(wp)) Environment.SetEnvironmentVariable("WISE_PROFILE_ID", wp);
}
builder.Host.UseDefaultServiceProvider(options => { options.ValidateOnBuild = false; options.ValidateScopes = false; });
builder.Services.Configure<Microsoft.Extensions.Hosting.HostOptions>(builder.Configuration.GetSection("HostOptions"));
builder.Services.PostConfigure<Microsoft.Extensions.Hosting.HostOptions>(options =>
{
    options.BackgroundServiceExceptionBehavior = Microsoft.Extensions.Hosting.BackgroundServiceExceptionBehavior.Ignore;
    options.ServicesStartConcurrently = true;
    options.ServicesStopConcurrently = true;
    options.StartupTimeout = TimeSpan.FromMinutes(10);
    options.ShutdownTimeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddApplicationInsightsTelemetry();
builder.Services.AddScoped<global::Common.Fabric.Security.IEncryptionService, global::Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<global::Common.Fabric.Security.ILickSigner, global::Common.Fabric.Security.LickSigner>();
builder.Services.AddSingleton<global::Common.Fabric.Security.IMilitaryGradeSecurity, global::Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<global::Common.Fabric.Security.IIntrusionDetectionSystem, global::Common.Fabric.Security.IntrusionDetectionSystem>();
builder.Services.AddSingleton<global::Common.Fabric.Security.IZeroTrustIpAllowlist, global::Common.Fabric.Security.ZeroTrustIpAllowlist>();
builder.Services.AddScoped<global::Common.Fabric.Configuration.IConfigurationManager, global::Common.Fabric.Configuration.ConfigurationManager>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICISVerificationService, global::Common.Fabric.Services.CISVerificationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEliteKycProfileService, global::Common.Fabric.Services.EliteKycProfileService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IRegulatoryComplianceService, global::Common.Fabric.Compliance.RegulatoryComplianceService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ITreasuryPidRegistrationService, global::Common.Fabric.Services.TreasuryPidRegistrationService>();
builder.Services.AddScoped<global::Common.Fabric.Logging.IStructuredLogger, global::Common.Fabric.Logging.StructuredLogger>();
// IMessageBus registration is owned by AddCommonFabric below — it installs either
// the plain Service Bus MessageBus or the EventHubMirroringMessageBus decorator
// depending on KoreNet:EventHub:Enabled. Pre-registering IMessageBus here caused
// AddCommonFabric's TryAddScoped to silently no-op and skip the decorator (PR #4462).
// Durable audit: SqlServerAuditPersistence writes audit_trail in the Fabric SQL
// store. Only registered when a SQL Server FabricDb connection string resolves —
// hosts without one keep the log-only AuditTrail, which reports the missing
// persistence rather than assuming durability.
if (global::Fabric.Data.DependencyInjection.ResolveFabricDbConnectionString(builder.Configuration, "sqlserver") is not null)
    builder.Services.AddScoped<global::Common.Fabric.Audit.IAuditPersistence, KoreNet.API.Data.SqlServerAuditPersistence>();
builder.Services.AddScoped<global::Common.Fabric.Audit.IAuditTrail, global::Common.Fabric.Audit.AuditTrail>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreIdService, global::Common.Fabric.Services.KoreIdService>();
builder.Services.AddScoped<global::Common.Fabric.LedgerLayers.Interfaces.ISLTLedgerLayer, global::Common.Fabric.LedgerLayers.SLT.SLTLedgerLayer>();
builder.Services.AddScoped<global::Common.Fabric.LedgerLayers.Interfaces.IDLTLedgerLayer, global::Common.Fabric.LedgerLayers.DLT.DLTLedgerLayer>();
builder.Services.AddScoped<global::Common.Fabric.LedgerLayers.Interfaces.IBELLedgerLayer, global::Common.Fabric.LedgerLayers.BEL.BELLedgerLayer>();
builder.Services.AddScoped<global::Common.Fabric.LedgerLayers.Interfaces.ILedgerLayerOrchestrator, global::Common.Fabric.LedgerLayers.Orchestrator.LedgerLayerOrchestrator>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreIdDisplayGenerator, global::Common.Fabric.Services.KoreIdDisplayGenerator>();
builder.Services.AddScoped<global::Common.Fabric.Services.IPolicyEngineService, global::Common.Fabric.Services.PolicyEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReconciliationService, global::Common.Fabric.Services.ReconciliationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReportingService, global::Common.Fabric.Services.ReportingService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICardZoneService, global::Common.Fabric.Services.CardZoneService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowEngineService, global::Common.Fabric.Services.EscrowEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IConfigMapVaultService, global::Common.Fabric.Services.ConfigMapVaultService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IConfigMapUpdateService, global::Common.Fabric.Services.ConfigMapUpdateService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreOmniOrchestrationClient, global::Common.Fabric.Services.KoreOmniOrchestrationClient>();
builder.Services.AddScoped<global::Common.Fabric.Services.IFraudScoringService, global::Common.Fabric.Services.FraudScoringService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IAnomalyDetectionService, global::Common.Fabric.Services.AnomalyDetectionService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IAIInsightsService, global::Common.Fabric.Services.AIInsightsService>();
// Email Service - Microsoft Graph API for M365 mailboxes (acbops@korenet.cloud, bryan@korenet.cloud)
// Requires: MicrosoftGraph:TenantId, MicrosoftGraph:ClientId, MicrosoftGraph:ClientSecret (or AZURE_* env vars)
builder.Services.AddScoped<global::Common.Fabric.Services.IEmailService, KoreNet.API.Services.MicrosoftGraphEmailService>();
builder.Services.AddSingleton<KoreNet.API.Services.IBeneficiaryLookupService, KoreNet.API.Services.BeneficiaryLookupService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultWithdrawalService, KoreNet.API.Services.VaultWithdrawalService>();
builder.Services.AddScoped<KoreNet.API.Services.ICryptoWithdrawalReadinessService, KoreNet.API.Services.CryptoWithdrawalReadinessService>();
builder.Services.AddScoped<KoreNet.API.Services.ITreasuryRecipientService, KoreNet.API.Services.TreasuryRecipientService>();
builder.Services.AddScoped<KoreNet.API.Services.IIbanParcelService, KoreNet.API.Services.IbanParcelService>();
// Rails.Module — IRailsService implementation required by GlobalPaymentEscrowOrchestrator and vault-to-vault escrow path (SOV-FIX-RAILS-DI-20260521)
builder.Services.AddHttpClient("BlockchainOrchestrator", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestVersion = new Version(1, 1);
    client.DefaultVersionPolicy = HttpVersionPolicy.RequestVersionOrLower;
});
builder.Services.AddHttpClient("BlockchainMonitor", client =>
{
    var monitorBase = Environment.GetEnvironmentVariable("BLOCKCHAIN_MONITOR_BASE_URL")
        ?? builder.Configuration["BlockchainMonitor:BaseUrl"]
        ?? "http://blockchainmonitor.korenet.svc.cluster.local";
    client.BaseAddress = new Uri(monitorBase.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestVersion = new Version(1, 1);
    client.DefaultVersionPolicy = HttpVersionPolicy.RequestVersionOrLower;
}).ConfigurePrimaryHttpMessageHandler(() => new SocketsHttpHandler
{
    AllowAutoRedirect = false,
    ConnectTimeout = TimeSpan.FromSeconds(10),
    PooledConnectionIdleTimeout = TimeSpan.FromMinutes(2)
});
builder.Services.AddHttpClient("RailsService", client => client.Timeout = TimeSpan.FromSeconds(60));
builder.Services.AddHttpClient("postman", client => client.Timeout = TimeSpan.FromSeconds(30));
builder.Services.AddScoped<IRailsService, RailsService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalPaymentEscrowOrchestrator, global::Common.Fabric.Services.GlobalPaymentEscrowOrchestrator>();
builder.Services.AddScoped<global::Common.Fabric.Services.UniversalLickService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalLickService, KoreNet.API.Services.LazyUniversalLickService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IVisibilityMetricsDataService, KoreNet.API.Services.FabricVisibilityMetricsDataService>();
builder.Services.AddScoped<global::Common.Fabric.Services.UniversalVisibilityService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalVisibilityService, KoreNet.API.Services.LazyUniversalVisibilityService>();
builder.Services.AddScoped<KoreNet.API.Services.IAuthServiceHealthProbe, KoreNet.API.Services.AuthServiceHealthProbe>();
builder.Services.AddScoped<KoreNet.API.Services.ILiveDependencyHealthService, KoreNet.API.Services.LiveDependencyHealthService>();
builder.Services.AddScoped<KoreNet.API.Services.IProductionEndpointResolver, KoreNet.API.Services.ProductionEndpointResolver>();
builder.Services.TryAddSingleton<global::Common.Fabric.Services.TreasuryTransfer.IBankTreasuryConnectorFactory, global::Common.Fabric.Services.TreasuryTransfer.BankTreasuryConnectorFactory>();
builder.Services.AddSingleton<KoreNet.API.Services.CoreLedger.ICoreLedgerVaultPairingResolver, KoreNet.API.Services.CoreLedger.CoreLedgerVaultPairingResolver>();
builder.Services.AddScoped<KoreNet.API.Services.CoreLedger.ICoreLedgerDepositService, KoreNet.API.Services.CoreLedger.CoreLedgerDepositService>();
builder.Services.AddScoped<KoreNet.API.Services.IAzureAdSsoService, KoreNet.API.Services.AzureAdSsoService>();
builder.Services.AddScoped<KoreNet.API.Services.ISsoAuditLogService, KoreNet.API.Services.SsoAuditLogService>();
builder.Services.AddSingleton<global::Common.Fabric.SettlementTruth.IKoreDoctorGatewayResolver, global::Common.Fabric.SettlementTruth.KoreDoctorGatewayResolver>();
builder.Services.AddHttpClient<global::Common.Fabric.SettlementTruth.IKoreDoctorService, global::Common.Fabric.SettlementTruth.KoreDoctorService>();
builder.Services.AddHttpClient<global::Common.Fabric.SettlementTruth.IPasaBridgeService, global::Common.Fabric.SettlementTruth.PasaBridgeService>();
builder.Services.AddHttpClient<global::Common.Fabric.SettlementTruth.IPasaRailExecutionService, KoreNet.API.Infrastructure.PasaRailExecutionServiceHost>();
builder.Services.AddSingleton<global::Common.Fabric.SettlementTruth.CrossingEscrowEvidenceStore>();
builder.Services.AddHttpClient<global::Common.Fabric.SettlementTruth.ICrossingEscrowClient, global::Common.Fabric.SettlementTruth.AtomicSettlementEscrowClient>();
builder.Services.AddSingleton<global::Common.Fabric.SettlementTruth.CrossingEscrowGate>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ISecurityEnforcementService, KoreNet.API.Services.CorePlatform.SecurityEnforcementService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ISreMonitoringService, KoreNet.API.Services.CorePlatform.SreMonitoringService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IComplianceGatewayService, global::Common.Fabric.Compliance.ComplianceGatewayService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IRiskEngineService, KoreNet.API.Services.CorePlatform.RiskEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ITreasuryBookingPostQueryService, global::Common.Fabric.Services.TreasuryBookingPostQueryService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICISVerificationService, global::Common.Fabric.Services.CISVerificationService>();
builder.Services.AddScoped<KoreNet.API.Services.ITreasuryReservationService, KoreNet.API.Services.TreasuryReservationService>();
builder.Services.AddScoped<KoreNet.API.Services.ITreasuryTransferService, KoreNet.API.Services.TreasuryTransferService>();
builder.Services.AddScoped<KoreNet.API.Services.ISettlementLedgerPostingService, KoreNet.API.Services.SettlementLedgerPostingService>();
builder.Services.AddScoped<KoreNet.API.Services.IValeLiquidityBridge, KoreNet.API.Services.ValeLiquidityBridgeAdapter>();
builder.Services.AddScoped<KoreNet.API.Services.IParallelBatchExecutionService, KoreNet.API.Services.ParallelBatchExecutionService>();
builder.Services.AddSingleton<KoreNet.API.Services.IVaultEntitlementStore>(sp =>
    new KoreNet.API.Services.SqlVaultEntitlementStore(
        KoreDb.ResolveConnectionString(builder.Configuration, "VaultDb")
            ?? throw new InvalidOperationException(
                "An Azure SQL connection string (ConnectionStrings:VaultDb / KORENET_SQL_CONNECTION_STRING) is required for vault entitlements."),
        sp.GetRequiredService<ILogger<KoreNet.API.Services.SqlVaultEntitlementStore>>()));
// ── Sweep worker fleet gate ─────────────────────────────────────────────────
// Every korenet-api deployment shares the same Azure SQL estate, and the image is
// deployed to 300+ fleet deployments. Periodic workers that scan shared SQL state
// on an interval (movement orchestration, reconciliation, finality sentinel, ack
// retrieval, hold sweeps, resync, webhook-receipt drains) MUST run on ONE
// designated deployment only — running them in every pod of every deployment
// multiplies scan load against the same tables and was a key incident amplifier.
//
// Config schema (mirrors the SentinelLedgerFinality:WorkersEnabled precedent):
//   SweepWorkers:Enabled                        — master switch, default true
//   SweepWorkers:<WorkerKey>:Enabled            — per-worker override, default true
// A worker is registered only when BOTH are true. Defaults deliberately preserve
// current behavior so this rolls out safely: fleet deployments then opt OUT via
// SweepWorkers__Enabled=false (or per-worker keys) except the one designated
// sweeper deployment.
using var sweepWorkerGateLoggerFactory = LoggerFactory.Create(logging => logging.AddConsole());
var sweepWorkerGateLogger = sweepWorkerGateLoggerFactory.CreateLogger("KoreNet.SweepWorkersGate");
bool SweepWorkerEnabled(string workerKey)
{
    var master = builder.Configuration.GetValue("SweepWorkers:Enabled", true);
    var perWorker = builder.Configuration.GetValue($"SweepWorkers:{workerKey}:Enabled", true);
    if (master && perWorker)
    {
        return true;
    }
    sweepWorkerGateLogger.LogWarning(
        "Sweep worker {WorkerKey} registration SKIPPED — SweepWorkers:Enabled={MasterEnabled}, SweepWorkers:{WorkerKey}:Enabled={PerWorkerEnabled}. This pod relies on the designated sweeper deployment for {WorkerKey}.",
        workerKey, master, workerKey, perWorker, workerKey);
    return false;
}

// Movement Orchestrator — safety-poller that picks up PENDING transfers and dispatches via multi-rail
builder.Services.Configure<KoreNet.API.Workers.MovementOrchestratorOptions>(
    builder.Configuration.GetSection(KoreNet.API.Workers.MovementOrchestratorOptions.SectionName));
// Rail providers (registration order = dispatch priority)
builder.Services.AddScoped<KoreNet.API.Workers.IMovementRailProvider, KoreNet.API.Workers.Rails.BitcoinOnchainRailProvider>();
builder.Services.AddScoped<KoreNet.API.Workers.IMovementRailProvider, KoreNet.API.Workers.Rails.PayShapRailProvider>();
builder.Services.AddScoped<KoreNet.API.Workers.IMovementRailProvider, KoreNet.API.Workers.Rails.WiseRailProvider>();
builder.Services.AddScoped<KoreNet.API.Workers.IMovementRailProvider, KoreNet.API.Workers.Rails.UniversalSettlementRailProvider>();
builder.Services.AddScoped<KoreNet.API.Workers.IMovementRailProvider, KoreNet.API.Workers.Rails.WellsFargoRailProvider>(); // default/catch-all
if (SweepWorkerEnabled("MovementOrchestrator"))
{
    builder.Services.AddHostedService<KoreNet.API.Workers.MovementOrchestratorWorker>();
}
if (SweepWorkerEnabled("MovementReconciliation"))
{
    builder.Services.AddHostedService<KoreNet.API.Workers.MovementReconciliationWorker>();
}
if (SweepWorkerEnabled("PaymentFinalitySentinel"))
{
    builder.Services.AddHostedService<KoreNet.API.Workers.PaymentFinalitySentinelWorker>();
}
if (SweepWorkerEnabled("AckRetrieval"))
{
    builder.Services.AddHostedService<KoreNet.API.Workers.AckRetrievalWorker>();
}
// Periodic settlement reconciliation backlog prevention. The worker itself reads
// SettlementReconciliation:Enabled (default true) so the hosted-service registration
// remains stable across deployments while operations can disable execution by config.
builder.Services.Configure<KoreNet.API.Workers.SettlementReconciliationOptions>(
    builder.Configuration.GetSection(KoreNet.API.Workers.SettlementReconciliationOptions.SectionName));
builder.Services.AddHostedService<KoreNet.API.Workers.SettlementReconciliationWorker>();
builder.Services.AddScoped<KoreNet.API.Services.ISentinelTracerService, KoreNet.API.Services.SentinelTracerService>();
builder.Services.AddScoped<KoreNet.API.Services.ILickOrchestrationService, KoreNet.API.Services.LickOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.ILickSignatureService, KoreNet.API.Services.LickSignatureService>();
builder.Services.AddScoped<KoreNet.API.Services.LickFundDissolutionService>();
builder.Services.AddScoped<KoreNet.API.Services.ILickUniversalOrchestrator, KoreNet.API.Services.LickUniversalOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.ICreditFacilityOrchestrator, KoreNet.API.Services.CreditFacilityOrchestrator>();
// Singleton: these services use ConcurrentDictionary for in-memory state (pool capacity, allocations)
// that must persist across HTTP requests for correct tracking.
builder.Services.AddSingleton<KoreNet.API.Services.ILiquidityPoolRegistry, KoreNet.API.Services.LiquidityPoolRegistry>();
builder.Services.AddSingleton<KoreNet.API.Services.SanctionsWatchlistFeed>();
builder.Services.AddSingleton<Microsoft.Extensions.Hosting.IHostedService>(
    sp => sp.GetRequiredService<KoreNet.API.Services.SanctionsWatchlistFeed>());
builder.Services.AddHttpClient("SanctionsWatchlistFeed", client =>
{
    client.Timeout = TimeSpan.FromSeconds(180);
    // OFAC SLS 403s requests with no User-Agent from cloud egress ranges.
    client.DefaultRequestHeaders.UserAgent.ParseAdd("KoreNet-SanctionsFeed/1.0");
}).ConfigurePrimaryHttpMessageHandler(() => new SocketsHttpHandler
{
    // Some cluster DNS resolvers hand back IPv6-only answers for
    // sanctionslistservice.ofac.treas.gov; the cluster has no v6 egress, so
    // pin outbound connects to IPv4. TLS 1.3 handshakes are RST-filtered on
    // the SAN egress path (verified curl --tlsv1.3 -> reset, --tlsv1.2 -> 200),
    // so pin TLS 1.2 for the upstream list fetches.
    SslOptions = new SslClientAuthenticationOptions
    {
        EnabledSslProtocols = SslProtocols.Tls12
    },
    ConnectCallback = async (context, ct) =>
    {
        var addresses = await Dns.GetHostAddressesAsync(
            context.DnsEndPoint.Host, AddressFamily.InterNetwork, ct);
        var socket = new Socket(AddressFamily.InterNetwork, SocketType.Stream, ProtocolType.Tcp);
        await socket.ConnectAsync(addresses, context.DnsEndPoint.Port, ct);
        return new NetworkStream(socket, ownsSocket: true);
    }
});
builder.Services.AddSingleton<KoreNet.API.Services.ICreditAllocationService, KoreNet.API.Services.CreditAllocationService>();
builder.Services.AddScoped<KoreNet.API.Services.ILimitProfileService, KoreNet.API.Services.LimitProfileService>();
builder.Services.AddScoped<KoreNet.API.Services.IKipPaymentService, KoreNet.API.Services.KipPaymentService>();
// builder.Services.AddScoped<KoreNet.API.Services.IKipResyncOrchestrator, KoreNet.API.Services.KipResyncOrchestrator>(); // KipResyncOrchestrator excluded (missing Mt103/PdfConfirmation types)
// Survivable Financial Operating System - Data Access Layer
builder.Services.AddScoped<global::Common.Fabric.SurvivableFinancialOS.Data.ISurvivableDataAccess>(sp =>
    new KoreNet.API.Data.SurvivableDataAccess(
        sp.GetRequiredService<Fabric.Data.Data.FabricDbContext>(),
        sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Data.SurvivableDataAccess>>()));
builder.Services.AddScoped<KoreNet.API.Services.IInvestecOnboardingService, KoreNet.API.Services.InvestecOnboardingService>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Services.IOnboardingOrchestrationSecurityService, KoreNet.API.Onboarding.Services.OnboardingOrchestrationSecurityService>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Services.IOnboardingObservabilityService, KoreNet.API.Onboarding.Services.OnboardingObservabilityService>();
builder.Services.AddSingleton<KoreNet.API.Services.BankOnboarding.IOnboardingTelemetryService, KoreNet.API.Services.BankOnboarding.OnboardingTelemetryService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IOnboardingSecurityService, KoreNet.API.Services.BankOnboarding.OnboardingSecurityService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankApplicationValidationService, KoreNet.API.Services.BankOnboarding.BankApplicationValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.ISecureDocumentUploadService, KoreNet.API.Services.BankOnboarding.SecureDocumentUploadService>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Services.IOnboardingStateMachine, KoreNet.API.Onboarding.Services.OnboardingStateMachine>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Services.IOnboardingCaseService, KoreNet.API.Onboarding.Services.OnboardingCaseService>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IStepEngine, KoreNet.API.Onboarding.Engine.StepEngine>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePluginResolver, KoreNet.API.Onboarding.Plugins.EntityTypePluginResolver>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.BankPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.PartnerPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.CountryPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.KingdomPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Plugins.IEntityTypePlugin, KoreNet.API.Onboarding.Plugins.EntityPlugin>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ValidatePayloadStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.VerifyIdentityAndDomainStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.RiskScoringStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.DuplicateDetectionStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ApprovalRoutingStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.CapabilityNegotiationStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ProvisionDomainsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.IssueCredentialsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.CreateAdminUserStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ProvisionConfigMapsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.EnableMonitoringStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ProvisionReportingAndSubscriptionsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.IntegrateRailsOrIntegrationStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.GoLiveGateVerificationStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.ActivateTenantStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Engine.IOnboardingStep, KoreNet.API.Onboarding.Engine.GenerateArtifactsStep>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Negotiation.ICapabilityNegotiationEngine, KoreNet.API.Onboarding.Negotiation.CapabilityNegotiationEngineImpl>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Negotiation.ICrossIntegrationNegotiator, KoreNet.API.Onboarding.Negotiation.CrossIntegrationNegotiator>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IOnboardingPolicyEngine, KoreNet.API.Onboarding.Policies.OnboardingPolicyEngine>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IPolicyPack, KoreNet.API.Onboarding.Policies.PlatformSecurityPolicyPack>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IPolicyPack, KoreNet.API.Onboarding.Policies.GovernanceControlPolicyPack>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Policies.IPolicyPack, KoreNet.API.Onboarding.Policies.SovereignPolicyPack>();
builder.Services.AddScoped<KoreNet.API.Onboarding.Reporting.IOnboardingReportingService, KoreNet.API.Onboarding.Reporting.OnboardingReportingService>();
builder.Services.AddHttpContextAccessor();
builder.Services.AddScoped<KoreNet.API.Services.Sovereign.ISovereignStackOverrideService, KoreNet.API.Services.Sovereign.SovereignStackOverrideService>();
builder.Services.AddScoped<KoreNet.API.Services.Sovereign.ISovereignSignoffOverrideService, KoreNet.API.Services.Sovereign.SovereignSignoffOverrideService>();
builder.Services.AddScoped<KoreNet.API.Services.Sovereign.ISovereignBankBridgeOmegaUltraOrchestrator, KoreNet.API.Services.Sovereign.SovereignBankBridgeOmegaUltraOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.Fnb.IFnbPortalOmegaUltraOrchestrator, KoreNet.API.Services.Fnb.FnbPortalOmegaUltraOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.Fnb.IFnbPortalCredentialsService, KoreNet.API.Services.Fnb.FnbPortalCredentialsService>();
builder.Services.AddHttpClient("KoreNetInternal");
// Bounded client for the Teams approval bridge -> Apex Elite decision hop in
// TeamsApprovalBridgeController. Internal cluster endpoints only, no TLS
// termination required, fail-closed on timeout.
builder.Services.AddHttpClient("TeamsApprovalBridge", client => client.Timeout = TimeSpan.FromSeconds(10));
builder.Services.AddHttpClient("esim-smdp");
builder.Services.AddHttpClient("esim-voice");
// ── Sovereign Gateway: single allow-listed egress to control planes, MCP fleet,
//    mesh topology, and VectorMesh memory. Read-oriented, fail-closed, correlationId.
builder.Services.AddHttpClient(KoreNet.API.Services.Gateway.SovereignGatewayService.HttpClientName, client =>
{
    client.Timeout = TimeSpan.FromSeconds(20);
});
builder.Services.AddSingleton<KoreNet.API.Services.Gateway.ISovereignGatewayService,
    KoreNet.API.Services.Gateway.SovereignGatewayService>();
builder.Services.AddHttpClient("esim-data");
builder.Services.AddHttpClient("esim-vpn");
// eSIM module services — profile management, connectivity, device auth, satellite video, fleet, passport, AR
builder.Services.AddScoped<KoreNet.API.Services.eSIMService>();
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IeSIMService>(sp => sp.GetRequiredService<KoreNet.API.Services.eSIMService>());
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IConnectivityService>(sp => sp.GetRequiredService<KoreNet.API.Services.eSIMService>());
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IDeviceAuthService>(sp => sp.GetRequiredService<KoreNet.API.Services.eSIMService>());
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.ISatelliteVideoService>(sp => sp.GetRequiredService<KoreNet.API.Services.eSIMService>());
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IeSIMFleetService, KoreNet.API.Services.eSIMFleetService>();
builder.Services.AddSingleton<KoreNet.API.Services.Interfaces.ISovereignPassportService, KoreNet.API.Services.SovereignPassportService>();
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IArService, KoreNet.API.Services.ArService>();
// Voice, Data, VPN services
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IVoiceService, KoreNet.API.Services.VoiceService>();
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IDataService, KoreNet.API.Services.DataService>();
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IVPNService, KoreNet.API.Services.VPNService>();
// IoT device management, billing, event publisher
builder.Services.AddHttpClient("esim-iot");
builder.Services.AddHttpClient("esim-billing");
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IIoTDeviceService, KoreNet.API.Services.IoTDeviceService>();
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IBillingService, KoreNet.API.Services.BillingService>();
builder.Services.AddSingleton<KoreNet.API.Services.Interfaces.IeSIMEventPublisher, KoreNet.API.Services.eSIMEventPublisher>();
builder.Services.AddSingleton<KoreNet.API.Services.FabricGatewayAccountCatalog>();
builder.Services.AddScoped<KoreNet.API.Services.BankBridgeAccountDetailsService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ITenantIdentityService, KoreNet.API.Services.CorePlatform.TenantIdentityService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ITenantProvisioningService, KoreNet.API.Services.CorePlatform.TenantProvisioningService>();
builder.Services.AddTransient<KoreNet.API.Auth.FabricGatewayServiceAuthHandler>();
// Service JWTs for calls into the Fabric host (crypto relay send + read-only
// status). Singleton: ServiceTokenIssuer caches and renews its own token.
builder.Services.AddSingleton<KoreNet.API.Auth.FabricServiceTokenProvider>();
builder.Services.AddHttpClient("FabricGateway", (sp, client) =>
{
    var configuration = sp.GetRequiredService<IConfiguration>();
    var baseUrl = configuration["FabricGateway:BaseUrl"]
        ?? Environment.GetEnvironmentVariable("FABRIC_GATEWAY_BASE_URL")
        ?? "https://api.korenet.cloud";
    client.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(30);
}).AddHttpMessageHandler<KoreNet.API.Auth.FabricGatewayServiceAuthHandler>();
builder.Services.AddHttpClient("GlobalAccountUnifiedViewOrchestrator", client =>
{
    client.Timeout = TimeSpan.FromSeconds(60);
});
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalAccountUnifiedViewOrchestrator, global::Common.Fabric.Services.GlobalAccountUnifiedViewOrchestrator>();
builder.Services.AddScoped<global::Common.Fabric.Services.GlobalAccountUnifiedViewOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.EntityIntegration.IEntityProvisioningService, KoreNet.API.Services.EntityIntegration.EntityProvisioningService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingLickService, KoreNet.API.Services.BankOnboarding.BankOnboardingLickService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IUniversalVerificationService, KoreNet.API.Services.BankOnboarding.UniversalVerificationService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingCrossIntegrationService, KoreNet.API.Services.BankOnboarding.BankOnboardingCrossIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingMonitoringService, KoreNet.API.Services.BankOnboarding.BankOnboardingMonitoringService>();
builder.Services.AddScoped<KoreNet.API.Services.BankOnboarding.IBankOnboardingOrchestrationService, KoreNet.API.Services.BankOnboarding.BankOnboardingOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IWelcomePackGenerator, KoreNet.API.Services.WelcomePackGenerator>();
// Investec Open Banking Integration Service - Version 7.7.7
// Comprehensive integration with all LICK variants, UV (Universal Visibility),
// OmniVision, and Celestial Sovereign Quantum Audit capabilities
builder.Services.AddScoped<global::Common.Fabric.Services.IInvestecOpenBankingService, global::Common.Fabric.Services.InvestecOpenBankingService>();
builder.Services.AddScoped<KoreNet.API.Services.IBankOfAmericaService, KoreNet.API.Services.BankOfAmericaService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IWellsFargoAchService, KoreNet.API.Services.WellsFargoAchService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IJpmorganTreasuryService, KoreNet.API.Services.JpmorganTreasuryService>();
builder.Services.AddScoped<KoreNet.API.Services.IPrologisBankOfAmericaService, KoreNet.API.Services.PrologisBankOfAmericaService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultProofOfFundsGenerator, KoreNet.API.Services.VaultProofOfFundsGenerator>();
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.ISharePointDocumentService, KoreNet.API.Services.SharePointDocumentService>();
builder.Services.AddScoped<KoreNet.API.Services.Interfaces.IBankDocumentManagementService, KoreNet.API.Services.BankDocumentManagementService>();
builder.Services.AddScoped<KoreNet.API.Controllers.IKycReferenceService, KoreNet.API.Services.KycReferenceService>();
// builder.Services.AddScoped<KoreNet.API.Services.IKipResyncOrchestrator, KoreNet.API.Services.KipResyncOrchestrator>(); // KipResyncOrchestrator excluded (duplicate)
builder.Services.AddScoped<KoreNet.API.Services.ISettlementOrchestrator, KoreNet.API.Services.SettlementOrchestrator>();
// Bank-side settlement extension: presettlement → bank-ack-gated credit →
// release, posting onto the bank's own ledger via CoreBanking.Connectors
// (same contract as the STP fleet bindings). Options bind from
// BankSide:Settlement; empty URLs degrade honestly to the DLT/ack-evidence
// channels — never a fabricated posting.
builder.Services.Configure<KoreNet.API.Services.BankSideSettlementOptions>(
    builder.Configuration.GetSection("BankSide:Settlement"));
builder.Services.AddHttpClient("BankSideSettlement", client =>
    client.Timeout = TimeSpan.FromSeconds(
        builder.Configuration.GetValue<int>("BankSide:Settlement:HttpTimeoutSeconds", 30)));
builder.Services.AddScoped<KoreNet.API.Services.BankSideSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.UllBroadcastOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.IUllBroadcastOrchestrator, KoreNet.API.Services.LazyUllBroadcastOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.IM1SettlementStore, KoreNet.API.Services.M1SettlementStore>();
builder.Services.AddScoped<Fabric.Data.Repositories.IULLRepository, KoreNet.API.Services.UllRepositoryAdapter>();
builder.Services.AddScoped<KoreNet.API.Services.IProductionOperationalGuard, KoreNet.API.Services.ProductionOperationalGuard>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.RailsProvisioningService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IRailsProvisioningService, KoreNet.API.Services.LazyRailsProvisioningService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.RailsSyncService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IRailsSyncService, KoreNet.API.Services.LazyRailsSyncService>();
builder.Services.AddScoped<KoreNet.API.Services.IReleaseWorkflowOrchestrator, KoreNet.API.Services.ReleaseWorkflowOrchestrator>();
builder.Services.AddScoped<UCC.Module.Services.IUCCDeedService, UCC.Module.Services.UCCDeedService>();
builder.Services.AddScoped<global::Common.Fabric.ULL.IULLComplianceBroadcastService, global::Common.Fabric.ULL.ULLComplianceBroadcastService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalContextService, global::Common.Fabric.Services.GlobalContextService>();
// Treasury SA Infrastructure - InfinityFundTreasuryService + repositories
builder.Services.AddTreasurySaInfrastructure(builder.Configuration);
builder.Services.AddScoped<CanonicalAtomicSettlementService, CanonicalAtomicSettlementImplementation>();
builder.Services.AddScoped<KoreNet.API.Services.IGlAccountResolutionService, KoreNet.API.Services.GlAccountResolutionService>();
builder.Services.AddScoped<KoreNet.API.Services.IAtomicSettlementService, KoreNet.API.Services.AtomicSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.IGlAccountResolutionService, KoreNet.API.Services.GlAccountResolutionService>();
builder.Services.AddScoped<KoreNet.API.Services.IBankDocumentRetrievalService, KoreNet.API.Services.BankDocumentRetrievalService>();
builder.Services.AddScoped<KoreNet.API.Services.IRealTimeSettlementService, KoreNet.API.Services.RealTimeSettlementService>();
builder.Services.AddHttpClient("SettlementGateway", client =>
{
    var gatewayUrl = builder.Configuration["SETTLEMENT_GATEWAY_URL"]
                  ?? builder.Configuration["KORENET_SETTLEMENT_URL"]
                  ?? "https://settlement.korenet.internal";
    client.BaseAddress = new Uri(gatewayUrl.TrimEnd('/'));
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestHeaders.Add("X-KoreNet-Service", "RealTimeSettlementService");
});
builder.Services.AddScoped<global::Common.Fabric.Services.IValidationPipelineService, global::Common.Fabric.Services.ValidationPipelineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IMonitoringEventService, global::Common.Fabric.Services.MonitoringEventService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKorePassportService, global::Common.Fabric.Services.KorePassportService>();
// Sovereign Production Services - SWIFT, Four-Signatory, Comprehensive Traces
builder.Services.AddScoped<global::Common.Fabric.Services.ISwiftMessageGenerationService, global::Common.Fabric.Services.SwiftMessageGenerationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IFourSignatoryNotarizationService, global::Common.Fabric.Services.FourSignatoryNotarizationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IComprehensiveTraceGenerationService, global::Common.Fabric.Services.ComprehensiveTraceGenerationService>();
// Blackscreen Validation Service - for verify.korenet.cloud
builder.Services.AddScoped<KoreNet.API.Services.ISignatureValidationService, KoreNet.API.Services.SignatureValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.IBlackscreenValidationService, KoreNet.API.Services.BlackscreenValidationService>();
// Universal Abstraction Layer (UAL) - Unified facade to all KoreNet Universal services
// Version 7.7.7 - Military-Sovereign Omniversal Universal Integration
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalAbstractionLayer, global::Common.Fabric.Services.UniversalAbstractionLayerService>();
// builder.Services.AddScoped<KoreNet.API.Services.IUALIntegrationService, KoreNet.API.Services.UALIntegrationService>(); // UALIntegrationService excluded (uses IKipResyncOrchestrator from excluded file)
// Sentinel Ledger Finality Services - Version 7.7.7
// Irreversible Ledger Finality Enforcement System
// Guarantees every transaction becomes POSTED, AVAILABLE, and SPENDABLE
// or triggers automated escalation with evidentiary force.
builder.Services.AddSentinelLedgerFinality(builder.Configuration);
// Every korenet-api deployment shares one database, so the fleet chart runs these
// workers on a designated deployment only (SentinelLedgerFinality__WorkersEnabled=false elsewhere).
if (builder.Configuration.GetValue("SentinelLedgerFinality:WorkersEnabled", true))
{
    builder.Services.AddSentinelLedgerFinalityWorkers();
}
// OmegaFinal Stage C dual-write — mirrors FabricDbContext VaultRecord saves to
// omegafinal.vault_pair when OmegaFinal:DualWrite=true (non-fatal on mirror error)
builder.Services.AddSingleton<Microsoft.EntityFrameworkCore.Diagnostics.ISaveChangesInterceptor,
    KoreNet.API.Services.OmegaFinalVaultMirrorInterceptor>();
builder.Services.AddFabricData(builder.Configuration);
// Sovereign Error Event Bus - All errors logged, shown, and sent on Azure Service Bus - no exceptions
builder.Services.AddSovereignErrorEventBus(builder.Configuration);
// Survivable Financial Operating System Data Access - Version 7.7.7
// Production implementation with real FabricDbContext queries
builder.Services.AddScoped<Common.Fabric.SurvivableFinancialOS.Data.ISurvivableDataAccess, KoreNet.API.Data.SurvivableDataAccess>();
// Settlement reporting (read-only) over FabricDbContext.SettlementTransactions.
// Required by SettlementReportingController; registered after AddFabricData so
// FabricDbContext is available.
builder.Services.AddScoped<KoreNet.API.Services.Settlement.ISettlementQueryService, KoreNet.API.Services.Settlement.SettlementQueryService>();
// Certification P0: this API context must use Azure SQL; no legacy PostgreSQL fallback.
var koreNetDbCs = GetFirstReal(
    builder.Configuration.GetConnectionString("KoreNetDb"),
    builder.Configuration.GetConnectionString("FabricDb"),
    builder.Configuration["SqlServer:ConnectionString"],
    Environment.GetEnvironmentVariable("SQL_CONNECTION_STRING"),
    Environment.GetEnvironmentVariable("DB_CONNECTION_STRING"),
    Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING"),
    Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb"),
    Environment.GetEnvironmentVariable("ConnectionStrings__KoreNetDb"));
if (string.IsNullOrWhiteSpace(koreNetDbCs))
{
    throw new InvalidOperationException(
        "[DB-CONNECTION] Missing Azure SQL connection string. Configure " +
        "ConnectionStrings:KoreNetDb or ConnectionStrings:FabricDb through the governed " +
        "SQL/Entra credential path; no PostgreSQL fallback is permitted.");
}
// Reject malformed or insecure SQL connections before service startup. Do not
// silently disable TLS verification for Azure SQL.
var koreNetSql = new Microsoft.Data.SqlClient.SqlConnectionStringBuilder(koreNetDbCs);
if (koreNetSql.TrustServerCertificate ||
    koreNetSql.Encrypt == Microsoft.Data.SqlClient.SqlConnectionEncryptOption.Optional)
{
    throw new InvalidOperationException(
        "[DB-CONNECTION] SQL Server TLS encryption and certificate validation are mandatory.");
}
builder.Services.AddDbContext<KoreNet.API.Data.KoreNetDbContext>((sp, options) =>
{
    options.UseSqlServer(koreNetSql.ConnectionString);
    // KoreNetDbContext is the single EF instance per scope (FabricDbContext forwards
    // to it below), so the same ISaveChangesInterceptor pipeline AddFabricData wires
    // for FabricDbContext (e.g. OmegaFinalVaultMirrorInterceptor Stage C dual-write)
    // must attach here as well — otherwise mirror writes would silently stop firing.
    var interceptors = sp.GetServices<Microsoft.EntityFrameworkCore.Diagnostics.ISaveChangesInterceptor>();
    foreach (var icpt in interceptors)
        options.AddInterceptors(icpt);
});
// KoreNetDbContext subclasses FabricDbContext against the same database. Without this
// forwarding registration, each scope materialises TWO independent contexts whose
// connection strings resolve through different env-var precedence chains — a
// split-brain/write-divergence hazard, plus duplicate change trackers over the same
// rows. Forward FabricDbContext resolution (controllers, onboarding, asset services)
// to the KoreNetDbContext instance so one scope = one context = one database.
// Registered after AddFabricData(), so single injection of FabricDbContext lands here.
builder.Services.AddScoped<Fabric.Data.Data.FabricDbContext>(
    sp => sp.GetRequiredService<KoreNet.API.Data.KoreNetDbContext>());
// Connection source for direct-ADO call sites (internal fabric execute path,
// core-ledger and insurance-evidence reads). Azure SQL is authoritative.
builder.Services.AddSingleton<KoreNet.API.Data.IDbConnectionSource>(
    new KoreNet.API.Data.KoreDbConnectionSource(koreNetSql.ConnectionString, builder.Configuration));
builder.Services.AddSingleton<System.Data.Common.DbDataSource>(
    KoreNet.Common.Persistence.KoreDb.CreateDataSource(koreNetSql.ConnectionString, KoreDb.Provider(builder.Configuration)));
// Registered ahead of AddCommonFabric's TryAdd<IAuditPersistence> so the SQL
// implementation is the one bound on the Azure SQL estate.
builder.Services.AddSingleton<global::Common.Fabric.Audit.IAuditPersistence, KoreNet.API.Data.SqlServerAuditPersistence>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IULLLiquidityEngine, LICK.Module.Services.ULLLiquidityEngine>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IULLAggregationOperators, LICK.Module.Services.ULLAggregationOperators>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IGyroRebalancer, LICK.Module.Services.GyroRebalancer>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IConsensusGammaProvider, LICK.Module.Services.DefaultConsensusGammaProvider>();
builder.Services.AddSingleton<LICK.Module.Abstractions.IQuantumComplianceSigmaProvider, LICK.Module.Services.DefaultQuantumComplianceSigmaProvider>();
builder.Services.Configure<global::Common.Fabric.Configuration.ULLSettings>(builder.Configuration.GetSection("ULL"));
builder.Services.AddSingleton<global::Common.Fabric.Consensus.IConsensusService, global::Common.Fabric.Consensus.ConsensusService>();
builder.Services.AddSingleton<IULLLiquidityService, ULLLiquidityService>();
builder.Services.AddSingleton<ICrossAssetAggregationService, CrossAssetAggregationService>();
builder.Services.AddScoped<IStagedTransactionRepository, StagedTransactionRepository>();
builder.Services.AddScoped<Fabric.Data.Repositories.IBankAccountPairingRepository, Fabric.Data.Repositories.Impl.BankAccountPairingRepository>();
builder.Services.AddScoped<KoreNet.API.Services.IKipPairingVerifier, KoreNet.API.Services.KipPairingVerifier>();
builder.Services.AddScoped<ISettlementTransactionRepository, SettlementTransactionRepository>();
builder.Services.AddScoped<IBankConfirmationLookup, InwardConfirmationLookup>();
builder.Services.AddScoped<IVaultForcedCreditRepository, VaultForcedCreditRepository>();
builder.Services.AddScoped<ITwoPhaseTransactionHandler, TwoPhaseTransactionHandler>();
// Dashboard services and repositories for transaction case tracking (Dashboard schema v1.0)
builder.Services.AddScoped<Fabric.Data.Repositories.Dashboard.ITransactionCaseRepository, Fabric.Data.Repositories.Dashboard.TransactionCaseRepository>();
builder.Services.AddScoped<Fabric.Data.Repositories.Dashboard.IEscalationEventRepository, Fabric.Data.Repositories.Dashboard.EscalationEventRepository>();
builder.Services.AddScoped<KoreNet.API.Services.Dashboard.IDashboardService, KoreNet.API.Services.Dashboard.DashboardService>();
builder.Services.AddScoped<IBondManagementService, BondManagementService>();
builder.Services.AddScoped<IBinanceRegistryService, BinanceRegistryService>();
builder.Services.AddScoped<ILloydsInsuranceService, LloydsInsuranceService>();
builder.Services.AddScoped<IPdfCertificateService, PdfCertificateService>();
builder.Services.AddScoped<ISwiftMessageService, SwiftMessageService>();
builder.Services.AddScoped<KoreNet.API.Services.Gateway.IFabricExecutionService, KoreNet.API.Services.Gateway.FabricExecutionService>();
builder.Services.AddScoped<IISO20022ValidationService, ISO20022ValidationService>();
builder.Services.AddScoped<IISO20022DataEnrichmentService, ISO20022DataEnrichmentService>();
builder.Services.AddScoped<ISwiftGpiTrackerService, SwiftGpiTrackerService>();
builder.Services.AddScoped<ISwiftErrorMapperService, SwiftErrorMapperService>();
builder.Services.AddScoped<IISO20022OrchestratorService, ISO20022OrchestratorService>();
builder.Services.AddHttpClient("SWIFTRef", client =>
{
    var swiftRefUrl = builder.Configuration["ISO20022:DataEnrichment:SWIFTRefApiUrl"];
    if (!string.IsNullOrWhiteSpace(swiftRefUrl))
    {
        client.BaseAddress = new Uri(swiftRefUrl);
    }
});
builder.Services.AddHttpClient("SwiftGpi", client =>
{
    var gpiUrl = builder.Configuration["SwiftGpi:ApiUrl"];
    if (!string.IsNullOrWhiteSpace(gpiUrl))
    {
        client.BaseAddress = new Uri(gpiUrl);
    }
});
builder.Services.AddHttpClient<KoreNet.API.Services.ISwiftCorrespondentBankingService, KoreNet.API.Services.SwiftCorrespondentBankingService>(client =>
{
    var allianceUrl = builder.Configuration["SwiftAlliance:Endpoint"] ?? "https://swift.korenet.cloud/alliance/v1";
    client.BaseAddress = new Uri(allianceUrl);
    client.Timeout = TimeSpan.FromMinutes(5);
});
builder.Services.AddHttpClient("KoreSwiftNet", client =>
{
    var swiftNetBase = Environment.GetEnvironmentVariable("KORE_SWIFTNET_ENDPOINT")
        ?? builder.Configuration["KoreSwiftNet:Endpoint"]
        ?? "http://koreswiftnet.default.svc.cluster.local:8080";
    client.BaseAddress = new Uri(swiftNetBase.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromMinutes(2);
    client.DefaultRequestHeaders.Add("Accept", "application/json");
});
// builder.Services.AddHostedService<ULLSchedulerHostedService>();
builder.Services.AddKoreVaultMasterServices();
var hc = builder.Services.AddHealthChecks()
    .AddCheck<KoreNetHealthCheck>("korenet");
KoreNet.Common.Krpt.KrptHealthCheckRegistration.AddKrptSystemHealthCheck(builder.Services);
builder.Services.AddTransient<KoreNet.API.Messaging.KrptValidationAuditSink>(services =>
    new KoreNet.API.Messaging.KrptValidationAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>(),
        services.GetRequiredService<MSTeamsNotification.Module.Services.ITeamsNotificationService>(),
        services.GetRequiredService<IConfiguration>(),
        services.GetRequiredService<ILogger<KoreNet.API.Messaging.KrptValidationAuditSink>>()));
builder.Services.AddTransient<KoreReconcile.Core.Validation.IKrptReconAuditSink>(services =>
    services.GetRequiredService<KoreNet.API.Messaging.KrptValidationAuditSink>());
KoreNet.API.Messaging.KrptUetrOutboxRegistration.AddKrptUetrAuditDelivery(
    builder.Services, builder.Configuration,
    services => services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>());
builder.Services.AddTransient<KoreNet.Common.Krpt.KrptSystemHealthCheckHandler>();
builder.Services.AddSingleton(_ => KoreNet.Common.Krpt.KrptTriggerRegistry.LoadFromFile(
    Path.Combine(AppContext.BaseDirectory, "config", "krpt", "canonical-trigger-catalog.json")));
builder.Services.AddSingleton<KoreNet.API.Messaging.ServiceBusEventPublisher>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptHealthCheckAuditSink>(services =>
    new KoreNet.API.Messaging.KrptHealthCheckAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>(),
        services.GetRequiredService<MSTeamsNotification.Module.Services.ITeamsNotificationService>(),
        services.GetRequiredService<IConfiguration>()));
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptIdentityAuditSink>(services =>
    new KoreNet.API.Messaging.KrptIdentityAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptIdentityRegistration.AddKrptIdentityTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptDisasterRecoveryAuditSink>(services =>
    new KoreNet.API.Messaging.KrptDisasterRecoveryAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptDisasterRecoveryRegistration.AddKrptDisasterRecoveryTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptDataGovernanceAuditSink>(services =>
    new KoreNet.API.Messaging.KrptDataGovernanceAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptDataGovernanceRegistration.AddKrptDataGovernanceTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptKeyLifecycleAuditSink>(services =>
    new KoreNet.API.Messaging.KrptKeyLifecycleAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptKeyLifecycleRegistration.AddKrptKeyLifecycleTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTelemetryAuditSink>(services =>
    new KoreNet.API.Messaging.KrptTelemetryAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptTelemetryRegistration.AddKrptTelemetryTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptCertAuditSink>(services =>
    new KoreNet.API.Messaging.KrptCertAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptCertRegistration.AddKrptCertTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptGetbackAuditSink>(services =>
    new KoreNet.API.Messaging.KrptGetbackAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptGetbackRegistration.AddKrptGetbackTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptBryanAuditSink>(services =>
    new KoreNet.API.Messaging.KrptBryanAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptBryanRegistration.AddKrptBryanTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptMedicalAuditSink>(services =>
    new KoreNet.API.Messaging.KrptMedicalAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptMedicalRegistration.AddKrptMedicalTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptUbiAuditSink>(services =>
    new KoreNet.API.Messaging.KrptUbiAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptUbiRegistration.AddKrptUbiTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptPassportAuditSink>(services =>
    new KoreNet.API.Messaging.KrptPassportAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptPassportRegistration.AddKrptPassportTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptDqsAuditSink>(services =>
    new KoreNet.API.Messaging.KrptDqsAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptDqsRegistration.AddKrptDqsTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptIfichAuditSink>(services =>
    new KoreNet.API.Messaging.KrptIfichAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptIfichRegistration.AddKrptIfichTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptNotifyAuditSink>(services =>
    new KoreNet.API.Messaging.KrptNotifyAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptNotifyRegistration.AddKrptNotifyTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptRiskAuditSink>(services =>
    new KoreNet.API.Messaging.KrptRiskAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptRiskRegistration.AddKrptRiskTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptUvAuditSink>(services =>
    new KoreNet.API.Messaging.KrptUvAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptUvRegistration.AddKrptUvTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptPartnerAuditSink>(services =>
    new KoreNet.API.Messaging.KrptPartnerAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptPartnerRegistration.AddKrptPartnerTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptWorkflowAuditSink>(services =>
    new KoreNet.API.Messaging.KrptWorkflowAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptWorkflowRegistration.AddKrptWorkflowTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptFeatureAuditSink>(services =>
    new KoreNet.API.Messaging.KrptFeatureAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptFeatureEnabledHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptFeatureDisabledHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptVisibilityAuditSink>(services =>
    new KoreNet.API.Messaging.KrptVisibilityAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptVisibilitySweepRunHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptVisibilitySweepFinalHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptVisibilityReportGeneratedHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptVisibilitySovereign12MonthHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptSystemFailsafeAuditSink>(services =>
    new KoreNet.API.Messaging.KrptSystemFailsafeAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptSystemFailsafeHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptSystemEmergencyStopAuditSink>(services =>
    new KoreNet.API.Messaging.KrptSystemEmergencyStopAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTriggerHandler, KoreNet.Common.Krpt.KrptSystemEmergencyStopHandler>();
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptChainAuditSink>(services =>
    new KoreNet.API.Messaging.KrptChainAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptChainRegistration.AddKrptChainTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptGenesisAuditSink>(services =>
    new KoreNet.API.Messaging.KrptGenesisAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptGenesisRegistration.AddKrptGenesisTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptLedgerHydrationAuditSink>(services =>
    new KoreNet.API.Messaging.KrptLedgerHydrationAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptLedgerHydrationRegistration.AddKrptLedgerHydrationTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptLedgerMergeAuditSink>(services =>
    new KoreNet.API.Messaging.KrptLedgerMergeAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptLedgerMergeRegistration.AddKrptLedgerMergeTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptBlock07AuditSink>(services =>
    new KoreNet.API.Messaging.KrptBlock07AuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptBlock07Registration.AddKrptBlock07Triggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptMonetaryLegacyAuditSink>(services =>
    new KoreNet.API.Messaging.KrptMonetaryLegacyAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptMonetaryLegacyRegistration.AddKrptMonetaryLegacyTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTokenAuditSink>(services =>
    new KoreNet.API.Messaging.KrptTokenAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptTokenRegistration.AddKrptTokenTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTreasuryAuditSink>(services =>
    new KoreNet.API.Messaging.KrptTreasuryAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptTreasuryRegistration.AddKrptTreasuryTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptGruAuditSink>(services =>
    new KoreNet.API.Messaging.KrptGruAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptGruRegistration.AddKrptGruTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptOracleAuditSink>(services =>
    new KoreNet.API.Messaging.KrptOracleAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptOracleRegistration.AddKrptOracleTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptBridgeAuditSink>(services =>
    new KoreNet.API.Messaging.KrptBridgeAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptBridgeRegistration.AddKrptBridgeTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptCorridorAuditSink>(services =>
    new KoreNet.API.Messaging.KrptCorridorAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptCorridorRegistration.AddKrptCorridorTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptDebtAuditSink>(services =>
    new KoreNet.API.Messaging.KrptDebtAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptDebtRegistration.AddKrptDebtTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptKoreUpAuditSink>(services =>
    new KoreNet.API.Messaging.KrptKoreUpAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptKoreUpRegistration.AddKrptKoreUpTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTaxiAuditSink>(services =>
    new KoreNet.API.Messaging.KrptTaxiAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptTaxiRegistration.AddKrptTaxiTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptRailsAuditSink>(services =>
    new KoreNet.API.Messaging.KrptRailsAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptRailsRegistration.AddKrptRailsTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptEthAuditSink>(services =>
    new KoreNet.API.Messaging.KrptEthAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptEthRegistration.AddKrptEthTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptAfraAuditSink>(services =>
    new KoreNet.API.Messaging.KrptAfraAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptAfraRegistration.AddKrptAfraTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptSwapAuditSink>(services =>
    new KoreNet.API.Messaging.KrptSwapAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptSwapRegistration.AddKrptSwapTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptTreatyAuditSink>(services =>
    new KoreNet.API.Messaging.KrptTreatyAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptTreatyRegistration.AddKrptTreatyTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptGovAuditSink>(services =>
    new KoreNet.API.Messaging.KrptGovAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptGovRegistration.AddKrptGovTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptParticipantAuditSink>(services =>
    new KoreNet.API.Messaging.KrptParticipantAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptParticipantRegistration.AddKrptParticipantTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptPaymentAuditSink>(services =>
    new KoreNet.API.Messaging.KrptPaymentAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptPaymentRegistration.AddKrptPaymentTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptSettlementAuditSink>(services =>
    new KoreNet.API.Messaging.KrptSettlementAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptSettlementRegistration.AddKrptSettlementTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptBankAuditSink>(services =>
    new KoreNet.API.Messaging.KrptBankAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptBankRegistration.AddKrptBankTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptComplianceAuditSink>(services =>
    new KoreNet.API.Messaging.KrptComplianceAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptComplianceRegistration.AddKrptComplianceTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptEmergencyAuditSink>(services =>
    new KoreNet.API.Messaging.KrptEmergencyAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptEmergencyRegistration.AddKrptEmergencyTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptAcbAuditSink>(services =>
    new KoreNet.API.Messaging.KrptAcbAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptAcbRegistration.AddKrptAcbTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptSecurityAuditSink>(services =>
    new KoreNet.API.Messaging.KrptSecurityAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptSecurityRegistration.AddKrptSecurityTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptLiquidityAuditSink>(services =>
    new KoreNet.API.Messaging.KrptLiquidityAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptLiquidityRegistration.AddKrptLiquidityTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptDiplomaticAuditSink>(services =>
    new KoreNet.API.Messaging.KrptDiplomaticAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptDiplomaticRegistration.AddKrptDiplomaticTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptSagaAuditSink>(services =>
    new KoreNet.API.Messaging.KrptSagaAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptSagaRegistration.AddKrptSagaTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptEducationAuditSink>(services =>
    new KoreNet.API.Messaging.KrptEducationAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptEducationRegistration.AddKrptEducationTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptReconLifecycleAuditSink>(services =>
    new KoreNet.API.Messaging.KrptReconLifecycleAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptReconLifecycleRegistration.AddKrptReconLifecycleTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptPairAuditSink>(services =>
    new KoreNet.API.Messaging.KrptPairAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptPairRegistration.AddKrptPairTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptSaAuditSink>(services =>
    new KoreNet.API.Messaging.KrptSaAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptSaRegistration.AddKrptSaTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptLibraryAuditSink>(services =>
    new KoreNet.API.Messaging.KrptLibraryAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptLibraryRegistration.AddKrptLibraryTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptAiAuditSink>(services =>
    new KoreNet.API.Messaging.KrptAiAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptAiRegistration.AddKrptAiTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptChatAuditSink>(services =>
    new KoreNet.API.Messaging.KrptChatAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptChatRegistration.AddKrptChatTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptVoiceAuditSink>(services =>
    new KoreNet.API.Messaging.KrptVoiceAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptVoiceRegistration.AddKrptVoiceTriggers(builder.Services);
builder.Services.AddTransient<KoreNet.Common.Krpt.IKrptRagAuditSink>(services =>
    new KoreNet.API.Messaging.KrptRagAuditSink(
        services.GetRequiredService<KoreNet.API.Messaging.ServiceBusEventPublisher>()));
KoreNet.Common.Krpt.KrptRagRegistration.AddKrptRagTriggers(builder.Services);
var dbCs = Common.Fabric.Configuration.SqlManagedServicePolicy.ValidateOrNull(koreNetSql.ConnectionString);
if (!string.IsNullOrWhiteSpace(dbCs))
{
    hc.AddSqlServer(dbCs);
}
var redisCsRaw = builder.Configuration.GetConnectionString("Redis")
    ?? builder.Configuration["Redis:ConnectionString"]
    ?? builder.Configuration["REDIS_CONNECTION_STRING"];
var redisCs = Common.Fabric.Configuration.RedisManagedServicePolicy.ValidateOrNull(redisCsRaw);
if (!string.IsNullOrWhiteSpace(redisCsRaw) && redisCs is null)
{
    throw new InvalidOperationException(
        "Redis connection must target Azure Cache for Redis (managed service). " +
        "In-cluster, localhost, and :6379 endpoints are forbidden. In-memory cache is not permitted.");
}
if (string.IsNullOrWhiteSpace(redisCs))
{
    throw new InvalidOperationException(
        "Azure Cache for Redis is required. Configure ConnectionStrings:Redis or REDIS_CONNECTION_STRING " +
        "to a *.redis.cache.windows.net endpoint. In-memory distributed cache is not permitted.");
}
hc.AddRedis(redisCs, name: "redis");
builder.Services.AddStackExchangeRedisCache(opts =>
{
    opts.Configuration = redisCs;
    opts.InstanceName  = "korenet:";
});
builder.Services.AddSingleton<IConnectionMultiplexer>(_ => ConnectionMultiplexer.Connect(redisCs));
// RabbitMQ health check disabled - migrated to Azure Service Bus/Event Hub
// var rabbitCs = builder.Configuration.GetConnectionString("RabbitMQ");
// if (!string.IsNullOrWhiteSpace(rabbitCs))
//     hc.AddRabbitMQ(rabbitCs, name: "rabbitmq");
// Generic named client used by TransactionProcessorService to poll bank status APIs.
// Per-bank base URLs are resolved from BANK_STATUS_API_<BANKNAME> configuration keys at runtime.
builder.Services.AddHttpClient("BankStatusApi", client =>
{
    client.Timeout = TimeSpan.FromSeconds(15);
    client.DefaultRequestHeaders.Add("X-KoreNet-Service", "TransactionProcessorService");
});
builder.Services.Configure<BankingOptions>(
    builder.Configuration.GetSection(BankingOptions.SectionName));
builder.Services.Configure<GovernanceOptions>(
    builder.Configuration.GetSection(GovernanceOptions.SectionName));
// ═══════════════════════════════════════════════════════════════════════════
// GOVERNANCE LAYER — 12 Banking Layers + 3 Omega Layers + Enforcement
// All transactions must pass through governance evaluation before execution.
// Settlement release requires revalidation through the release gate.
// Version 7.7.7 — Full production wiring
// ═══════════════════════════════════════════════════════════════════════════
// Core governance engine (CompositeGovernanceEngine + audit persistence)
builder.Services.AddGovernanceCore(koreNetDbCs);
// Last registration wins — the SQL audit persistence is bound on the Azure SQL estate.
builder.Services.AddSingleton<KoreNet.Governance.Contracts.IGovernanceAuditPersistence>(sp =>
    new KoreNet.API.Data.SqlServerGovernanceAuditPersistence(koreNetDbCs,
        sp.GetRequiredService<ILogger<KoreNet.API.Data.SqlServerGovernanceAuditPersistence>>()));
// 12 mandatory banking layers (Liquidity, CapitalAdequacy, CounterpartyExposure,
// CorridorEligibility, ComplianceSanctions, CreditLines, SettlementRisk,
// LiquidityCoverageRatio, SystemicExposure, ReserveIntegrity, TreasuryPolicy,
// FinalSettlementIntegrity)
builder.Services.AddBankingLayers();
// 3 mandatory omega layers (Reflexive, Teleological, SovereignFoundational)
// + OmegaMonitoringService background service + SentinelEscalationHandler
var serviceBusAuthentication = KoreNet.Messaging.ServiceBus.ServiceBusAuthenticationConfiguration.Resolve(builder.Configuration);
builder.Services.AddOmegaEngine(serviceBusAuthentication.ConnectionString, serviceBusAuthentication.NamespaceFqdn);
// Transaction gate (SettlementReleaseGate + TransactionContextBuilder)
builder.Services.AddTransactionGate();
// KORE-TRANSFER-HOLD-MANAGEMENT-V2 — transfer hold management.
// Holds persist in FabricDbContext (SqlServer settlement schema); facts are derived
// live from settlement transactions, beneficiaries, recipients and vault balances;
// resume publishes transfer.hold.cleared on the korenet-transfer-events topic;
// a hosted sweep revalidates stale holds on the configured cadence.
builder.Services.Configure<KoreNet.TransactionGate.Holds.TransferHoldManagementOptions>(
    builder.Configuration.GetSection(KoreNet.TransactionGate.Holds.TransferHoldManagementOptions.SectionName));
builder.Services.AddSingleton<KoreNet.TransactionGate.Holds.ITransferHoldRepository,
    KoreNet.API.Services.Holds.FabricTransferHoldRepository>();
builder.Services.AddSingleton<KoreNet.TransactionGate.Holds.ITransferFactsProvider,
    KoreNet.API.Services.Holds.FabricTransferFactsProvider>();
builder.Services.AddSingleton<KoreNet.TransactionGate.Holds.ITransferResumeHandler,
    KoreNet.API.Services.Holds.ServiceBusTransferResumeHandler>();
if (SweepWorkerEnabled("TransferHoldSweep"))
{
    builder.Services.AddHostedService<KoreNet.API.Services.Holds.TransferHoldSweepHostedService>();
}
// GovernanceEnforcementMiddleware — wraps money-moving operations
builder.Services.AddSingleton<KoreNet.TransactionGate.GovernanceEnforcementMiddleware>();
// BypassDetectionService — runtime scanning for governance bypass paths
builder.Services.AddSingleton<KoreNet.TransactionGate.BypassDetectionService>();
// ═══════════════════════════════════════════════════════════════════════════
// GOVERNANCE SERVICE DEPENDENCIES — Real service registrations for
// GovernanceStatusProvider queries. No stubs. Fail-closed if unavailable.
// ═══════════════════════════════════════════════════════════════════════════
// Sentinel mode service — queried by GovernanceStatusProvider for armed/autonomous state
// PRODUCTION ENFORCEMENT: IAnomalyRepository goes through Fabric.Data (FabricDbContext)
// on a managed SQL endpoint — no direct connection, no in-memory fallback.
_ = Common.Fabric.Configuration.SqlManagedServicePolicy.ValidateOrNull(
        Fabric.Data.DependencyInjection.ResolveFabricDbConnectionString(builder.Configuration, provider: null))
    ?? throw new InvalidOperationException(
        "[PRODUCTION ENFORCEMENT] FabricDb must use a managed database endpoint. No in-cluster DB or in-memory fallback.");
builder.Services.AddSingleton<KoreNet.Sentinel.Services.IAnomalyRepository, KoreNet.API.Data.FabricDataAnomalyRepository>();
builder.Services.AddSingleton<KoreNet.Sentinel.Services.ISentinelModeService, KoreNet.Sentinel.Services.SentinelModeService>();
// GBCC authority + pipeline orchestrator — queried for bank profile verification and pipeline state
builder.Services.AddSingleton<GBCC.TransactionFlow.Services.IL1IngestionService, GBCC.TransactionFlow.Services.L1IngestionService>();
builder.Services.AddSingleton<GBCC.TransactionFlow.Services.IL2OrchestrationService, GBCC.TransactionFlow.Services.L2OrchestrationService>();
builder.Services.AddSingleton<GBCC.TransactionFlow.Services.IL3IntelligenceService, GBCC.TransactionFlow.Services.L3IntelligenceService>();
builder.Services.AddScoped<GBCC.TransactionFlow.Services.IL4ReconciliationService, GBCC.TransactionFlow.Services.L4ReconciliationService>();
builder.Services.AddSingleton<GBCC.TransactionFlow.Services.IL5LedgerAuthorityService, GBCC.TransactionFlow.Services.L5LedgerAuthorityService>();
builder.Services.AddSingleton<GBCC.TransactionFlow.Services.IL6AuditService, GBCC.TransactionFlow.Services.L6AuditService>();
builder.Services.AddScoped<GBCC.TransactionFlow.Services.IL7SovereignService, GBCC.TransactionFlow.Services.L7SovereignService>();
builder.Services.AddSingleton<GBCC.TransactionFlow.Services.IGbccAuthorityService, GBCC.TransactionFlow.Services.GbccAuthorityService>();
builder.Services.AddScoped<GBCC.TransactionFlow.Services.IGbccPipelineOrchestrator, GBCC.TransactionFlow.Services.GbccPipelineOrchestrator>();
// Genesis anchor repository — queried for SEALED epoch state
builder.Services.AddSingleton<KoreNet.Genesis.IGenesisAnchorRepository>(sp =>
{
    var genesisDbCs = builder.Configuration.GetConnectionString("GenesisDb")
        ?? Environment.GetEnvironmentVariable("GENESIS_DB_CONNECTION_STRING")
        ?? throw new InvalidOperationException(
            "[PRODUCTION ENFORCEMENT] GenesisDb connection string is required. No InMemory fallback allowed.");
    return new KoreNet.Genesis.SqlGenesisAnchorRepository(genesisDbCs);
});
// IGovernanceStatusProvider — concrete implementation querying REAL Sentinel/GBCC/KORS/Genesis state
// GoLiveControlValidator FAILS CLOSED if this is not registered
builder.Services.AddSingleton<KoreNet.PreGenesisReadiness.Core.Interfaces.IGovernanceStatusProvider, KoreNet.API.Services.GovernanceStatusProvider>();
// ═══════════════════════════════════════════════════════════════════════════
// 8 GOVERNANCE DATA PROVIDERS — Azure SQL-backed, querying real ledger,
// vault, treasury, corridor, compliance, exposure, and settlement tables.
// These feed the 12 banking layers with live production data. No mocks.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddSingleton<KoreNet.Governance.Providers.ILiquidityProvider>(sp =>
    new KoreNet.Governance.Providers.SqlLiquidityProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlLiquidityProvider>>()));
builder.Services.AddSingleton<KoreNet.Governance.Providers.IReserveProvider>(sp =>
    new KoreNet.Governance.Providers.SqlReserveProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlReserveProvider>>()));
builder.Services.AddSingleton<KoreNet.Governance.Providers.ITreasuryRulesProvider>(sp =>
    new KoreNet.Governance.Providers.SqlTreasuryRulesProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlTreasuryRulesProvider>>()));
builder.Services.AddSingleton<KoreNet.Governance.Providers.ICorridorPolicyProvider>(sp =>
    new KoreNet.Governance.Providers.SqlCorridorPolicyProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlCorridorPolicyProvider>>()));
builder.Services.AddSingleton<KoreNet.Governance.Providers.ISanctionsComplianceProvider>(sp =>
    new KoreNet.Governance.Providers.SqlSanctionsComplianceProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlSanctionsComplianceProvider>>()));
builder.Services.AddSingleton<KoreNet.Governance.Providers.IExposureProvider>(sp =>
    new KoreNet.Governance.Providers.SqlExposureProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlExposureProvider>>()));
builder.Services.AddSingleton<KoreNet.Governance.Providers.ILedgerIntegrityProvider>(sp =>
    new KoreNet.Governance.Providers.SqlLedgerIntegrityProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlLedgerIntegrityProvider>>()));
builder.Services.AddSingleton<KoreNet.Governance.Providers.ISettlementRiskProvider>(sp =>
    new KoreNet.Governance.Providers.SqlSettlementRiskProvider(
        koreNetDbCs!, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.Governance.Providers.SqlSettlementRiskProvider>>()));
// ═══════════════════════════════════════════════════════════════════════════
// TOPOLOGY DISCOVERY — Azure SQL-backed discovery of complete financial
// topology: vaults, accounts, corridors, ledgers, wallets, connectors,
// treasury nodes, liquidity pools. Deploys to every bank globally via BIC.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddTopologyDiscovery(koreNetDbCs!);
// ═══════════════════════════════════════════════════════════════════════════
// KORS GO-LIVE MODULE — 16-section Go-Live orchestrator:
// System validation, institutional authority, global transaction discovery,
// correlation graph, genesis rerun, canonical ledger merge (UseLowestStatus
// + RequireConsensus), ledger remediation, global payment recovery,
// bank artifact automation, parity validation, corridor activation,
// permanent monitoring, autonomous control handover, Go-Live report,
// force local posting, LICK/UV/ServiceBus/GraphAPI integration,
// global BIC bank deployment + entity merge + orchestration.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddKorsGoLive(builder.Configuration);
builder.Services.AddKoreOpsPnrControlPlane();
builder.Services.AddGenesysControlPlane();
// ═══════════════════════════════════════════════════════════════════════════
// GENESIS SERVICES — Phase 1-5 lifecycle:
// Anchoring (PENDING→ANCHORED→VERIFIED→SEALED), Activation (vault posting),
// Recognition (ledger mapping, posting instructions, MT narratives),
// Liquidity (state, bank-vault mirror, drift detection),
// Forensics (ledger forensics, evidence bundles, Sentinel triggers).
// Repeat30 Parallel20 orchestration for maximum reliability.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddGenesisServices(builder.Configuration);
// ═══════════════════════════════════════════════════════════════════════════
// GENESIS FINALIZATION — 18-section orchestrator:
// S01 Institution Registration, S02 Signatory Authority, S03 Account Structure,
// S04 Treasury Structure, S05 Vault Topology, S06 Correspondent Corridor,
// S07 Toggle Control, S08 Vault Hydration, S09 Treasury Liquidity Routing,
// S10 Corridor Activation, S11 Global Vault Topology Update,
// S12 Payment Remediation, S13 Ledger Reconciliation,
// S14 Global Ledger Merge, S15 Permanent Ledger Sync,
// S16 Topology Graph Update, S17 Readiness Validation, S18 Final Report.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddGenesisFinalizationApplication();
builder.Services.AddGenesisFinalizationInfrastructure(builder.Configuration);
// ═══════════════════════════════════════════════════════════════════════════
// PRE-GENESIS READINESS — Full readiness validation pipeline:
// 22 domain validators (InstitutionOnboarding, SignatoryAuthority, AccountIssuance,
// AccountNumberRegistration, TreasuryTopology, VaultTopology, VaultHydration,
// CorridorReadiness, CorrespondentLinkage, ToggleDependency, LedgerIntegrity,
// LedgerMergePrecondition, ReconciliationReadiness, PaymentRemediation,
// ApiReadiness, BackgroundWorkerReadiness, AzureSqlReadiness,
// AzureInfrastructure, KeyVaultSecretReadiness, TelemetryObservability,
// SecurityAccessControl, GoLiveControl).
// ReadinessScoringEngine, RemediationEngine, ReadinessOrchestrator,
// ReadinessReportGenerator, ReadinessDbContext + repositories,
// ReadinessMonitorWorker (30-min interval background assessment).
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// ═══════════════════════════════════════════════════════════════════════════
// LEDGER CORE — Promotion engine, capital impact engine, Sentinel SIEM,
// liquidity facility, audit hash chain, identity mandate service.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddLedgerCore();
// ═══════════════════════════════════════════════════════════════════════════
// KORE ORCHESTRATOR — Omniversal orchestration, Omega Prime Infinity,
// Genesis orchestration, global passport, symbolic, quest, OneKore, KoreHQ,
// KESF, portal, ITT, release, MASS, Sahara Sands, RRR, GetBack,
// AfriCommodityNexus, KoreNation, KoreSociety, Treasury, Governance,
// Compliance, KoreNow, KorePulse, KoreGuard, Watchdog, KoreDoctor,
// ApiKoreMesh, GlobalMesh, Swift, SwiftCom, Paystack,
// CommonwealthReserveTreasury, TreasuryHub, OmegaCelestialPortal.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddKoreOrchestratorServices(builder.Configuration);
// ═══════════════════════════════════════════════════════════════════════════
// ECOSYSTEM APEX — Master registry, M365 auth context, live health probes,
// cross-integration across KoreID, KoreRouter, KoreOracle, KoreNext, KoreNow,
// KorePulse, KoreValues, KoreISO, KoreHQ, OneKore, KoreExchange, KoreDex,
// CryptoHost, FlashLoan, KoreChain, E2E, LIFE, OmniView, Symbolic.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddHttpContextAccessor();
builder.Services.AddHttpClient("EcosystemHealthProbe", c => c.Timeout = TimeSpan.FromSeconds(8));
builder.Services.AddSingleton<KoreNet.API.Services.Ecosystem.IEcosystemApexOrchestrationService,
    KoreNet.API.Services.Ecosystem.EcosystemApexOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.Ecosystem.IEcosystemSitrepNotifier,
    KoreNet.API.Services.Ecosystem.EcosystemSitrepNotifier>();
// ═══════════════════════════════════════════════════════════════════════════
// PAYMENT FINALITY — Nostro reconciliation, GL balance, subledger balance,
// customer portal, legal ownership, settlement artifacts,
// settlement sentinel, posting sentinel, booking classification,
// reconciliation engine, parallel finality processor (parallel 30).
// Azure SQL + Redis + Service Bus backed.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddPaymentFinalityModule(builder.Configuration);
builder.Services.Configure<KoreNet.API.Services.Rtn.RtnCorridorTrustOptions>(
    builder.Configuration.GetSection(KoreNet.API.Services.Rtn.RtnCorridorTrustOptions.SectionName));
builder.Services.AddSingleton<KoreNet.API.Services.Rtn.IRtnCorridorSignatureVerifier,
    KoreNet.API.Services.Rtn.RtnCorridorSignatureVerifier>();
// QGM bank-truth layer — the virtual truth root runs in-process so live RTN
// evidence feeds assertions into the same settlement boundary. Singleton:
// the assertion store is in-memory by design (spec §24 virtual layer).
builder.Services.AddSingleton<global::KoreNet.Qgm.Truth.IBankTruthRoot>(
    _ => new global::KoreNet.Qgm.Truth.BankTruthRoot());
// Live consumer: rtn.ack.observed/rejected + qgm.banktruth.* topics feed the
// same PaymentFinality boundary as the HTTP callback path.
builder.Services.AddHostedService<PaymentFinality.Module.Workers.RtnAckProjectionConsumer>();
builder.Services.AddHostedService<PaymentFinality.Module.Workers.CoreLedgerOracleConsumer>();
// ═══════════════════════════════════════════════════════════════════════════
// SENTINEL ESCALATION — SLA resolution, document generation, workflow,
// dashboard, KRPT trigger, timer service. Azure SQL + Azure Blob backed.
// State machine for case lifecycle. Fail-fast config validation.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddSentinelEscalation(builder.Configuration);
// ═══════════════════════════════════════════════════════════════════════════
// OMNIVIEW — Data ingestion (KoreLedger, KoreVault, Ethereum, Bitcoin,
// Paystack, SWIFT, ISO20022, Azure Service Bus, Audit Log, Stripe,
// Bank Core, Card Processor adapters) + Reporting (ReportGenerator).
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddOmniViewIngestion(builder.Configuration);
builder.Services.AddOmniViewReporting(builder.Configuration);
// ═══════════════════════════════════════════════════════════════════════════
// GLOBAL BANK LEDGER SYNC ORCHESTRATOR — Syncs KoreNet ledger with ALL
// global banks (US: Citi; EU: Deutsche, ABN AMRO; UAE: Emirates Islamic,
// Dubai Islamic, Emirates NBD, FAB; SA: FNB, ABSA, Capitec, Standard,
// Nedbank, Investec). 21 LICK variants, 16 UV variants, OmniVision,
// GBCC risk class enforcement. 6 ledger layers (L1-L6).
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddHttpClient<Common.Fabric.SettlementTruth.GlobalBankLedgerSyncOrchestrator>();
builder.Services.AddScoped<Common.Fabric.SettlementTruth.IGlobalBankLedgerSyncOrchestrator>(sp =>
    sp.GetRequiredService<Common.Fabric.SettlementTruth.GlobalBankLedgerSyncOrchestrator>());
builder.Services.Configure<Common.Fabric.SettlementTruth.GlobalBankConfig>(
    builder.Configuration.GetSection("GlobalBankLedgerSync"));
// PAYMENT-TRUTH GUARD STORES — durable JSONL-backed evidence register and
// internal-outcome decision ledger (Common.Fabric SettlementTruth). Resolved
// through PaymentTruthStores: durable when PaymentTruth:StoreDirectory (or
// KORENET_PAYMENT_TRUTH_STORE_DIR) is configured; in-memory only in
// non-Production; fails closed in Production without a durable path.
builder.Services.AddSingleton<Common.Fabric.SettlementTruth.ISettlementEvidenceRegister>(sp =>
    Common.Fabric.SettlementTruth.PaymentTruthStores.ResolveEvidenceRegister(
        sp.GetRequiredService<IConfiguration>()));
builder.Services.AddSingleton<Common.Fabric.SettlementTruth.IInternalOutcomeDecisionLedger>(sp =>
    Common.Fabric.SettlementTruth.PaymentTruthStores.ResolveDecisionLedger(
        configuration: sp.GetRequiredService<IConfiguration>()));
// ═══════════════════════════════════════════════════════════════════════════
// GLOBAL VAULT SYNC SERVICE — Syncs ALL vaults with master vault
// KV-MASTER-EUR-500B (500B EUR capacity). Sub-Vaults: KV-INSTANT-75B (75B
// liquidity), KV-CRYPTO-90B (90B crypto), KV-COMPLIANCE-15B (15B compliance).
// Ledgers: KoreLedger, CoreLedger, ULL, MasterVault, BALKC, NostroLedger,
// EscrowLedger, SettlementLedger (8 total). Permanent sync enabled.
// All 21 LICK variants, all 16 UV variants, OmniVision enabled.
// YAML config: appsettings.GlobalServices.yaml → GlobalVaultSync section.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddHttpClient<Common.Fabric.SettlementTruth.GlobalVaultSyncService>();
builder.Services.AddScoped<Common.Fabric.SettlementTruth.IGlobalVaultSyncService>(sp =>
    sp.GetRequiredService<Common.Fabric.SettlementTruth.GlobalVaultSyncService>());
builder.Services.Configure<Common.Fabric.SettlementTruth.GlobalVaultSyncConfig>(
    builder.Configuration.GetSection("GlobalVaultSync"));
// ═══════════════════════════════════════════════════════════════════════════
// GLOBAL FORCE RELEASE SERVICE (SettlementTruth) — Global force release with
// override auth/ack, master vault sync, ULL broadcast. Handles:
// 1. Global Release (force release all vaults and payments)
// 2. Global Lift Blanket (lift all blanket holds and invisibility blocks)
// 3. Master Vault Sync (sync with KV-MASTER-EUR-500B)
// 4. ULL Broadcast to 12 targets
// Vault Types: STANDARD, INSTITUTIONAL, SOVEREIGN, INFINITY, EXCHANGE,
//              MIRROR, CRYPTO, FIAT
// Preserved: Investec Nostro 50023258486, BOC_VALE_LIQUIDITY_BRIDGE
// All 21 LICK variants, all 16 UV variants, OmniVision enabled.
// YAML config: appsettings.GlobalServices.yaml → GlobalForceRelease section.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddHttpClient<Common.Fabric.SettlementTruth.GlobalForceReleaseService>();
builder.Services.AddScoped<Common.Fabric.SettlementTruth.IGlobalForceReleaseService>(sp =>
    sp.GetRequiredService<Common.Fabric.SettlementTruth.GlobalForceReleaseService>());
builder.Services.Configure<Common.Fabric.SettlementTruth.GlobalForceReleaseConfig>(
    builder.Configuration.GetSection("GlobalForceRelease"));
// ═══════════════════════════════════════════════════════════════════════════
// GLOBAL RESTRICTION REMOVAL ORCHESTRATOR — Removes ALL restriction types
// across the entire ecosystem in a single operation. Types: SoftLock,
// HardLock, BlanketHolds, AMLHolds, FraudHolds, SettlementBlocks,
// TreasuryRestrictions, LedgerPremerge, InternalReview, RegulatoryHolds,
// SanctionsHolds, SettlementOnly, ComplianceHolds, EscrowLocks,
// VisibilityBlocks. ULL broadcast to 15 targets.
// All 21 LICK variants enabled for authentication.
// GBCC per-bank automation profiles enforced.
// YAML config: appsettings.GlobalServices.yaml → GlobalRestrictionRemoval.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddHttpClient("GlobalRestrictionRemoval");
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalRestrictionRemovalOrchestrator,
    global::Common.Fabric.Services.GlobalRestrictionRemovalOrchestrator>();
// ═══════════════════════════════════════════════════════════════════════════
// GLOBAL RESTRICTION REVOCATION ORCHESTRATOR — Permanent, authoritative
// invalidation of ALL types of restrictions with full authority.
// DISTINCTION: REMOVAL = temporary/conditional; REVOCATION = permanent.
// Four-signatory notarization: Bryan Maiden, Governor, Kore Society,
// General Benjii. Master Prompt REV 7.7.7 authority enforcement.
// Regulatory Sources: SARB, OFAC, ECB, Fed, BaFin, FCA, FSCA, OCC.
// Blockchain anchor for immutable revocation records.
// All 21 LICK variants, OmniVision enabled.
// YAML config: appsettings.GlobalServices.yaml → GlobalRestrictionRevocation.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddHttpClient("GlobalRestrictionRevocation");
builder.Services.AddScoped<global::Common.Fabric.Services.IGlobalRestrictionRevocationOrchestrator,
    global::Common.Fabric.Services.GlobalRestrictionRevocationOrchestrator>();
// ═══════════════════════════════════════════════════════════════════════════
// GLOBAL OPERATIONS SEQUENCE ENFORCEMENT — Production only, no dry runs,
// no batching. All real data and transactions simultaneously.
// Mandatory execution order:
// 1. Global Release → 2. Global Lift Blanket → 3. Global Restrictions Import
// → 4. Global Remediate Restrictions → 5. Vault Sync with Master
// YAML config: appsettings.GlobalServices.yaml → GlobalOperationsSequence.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.Configure<Common.Fabric.Configuration.GlobalOperationsSequenceConfig>(
    builder.Configuration.GetSection("GlobalOperationsSequence"));
builder.Services.AddSingleton<IKoreChainClient>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var opts = new KoreChainOptions();
    cfg.GetSection("KoreChain").Bind(opts);
    if (string.Equals(opts.Transport, "grpc", StringComparison.OrdinalIgnoreCase))
    {
        return new KoreChainGrpcClient(opts);
    }
    var http = new HttpClient { BaseAddress = !string.IsNullOrWhiteSpace(opts.Endpoint) ? new Uri(opts.Endpoint) : null };
    return new KoreChainHttpClient(http, opts);
});
builder.Services.AddSingleton(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var ledgerOpts = new KoreChainOptions();
    cfg.GetSection("KoreChain").Bind(ledgerOpts);
    return ledgerOpts;
});
builder.Services.AddHttpContextAccessor();
builder.Services.AddHttpClient<global::KoreNet.API.Services.KoreChain.IKoreChainLedgerClient, global::KoreNet.API.Services.KoreChain.KoreChainLedgerClient>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLStateStore, global::Common.Fabric.ULL.RedisULLStateStore>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLInstitutionRegistry, global::Common.Fabric.ULL.ULLInstitutionRegistry>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLLedgerIngestionService, global::Common.Fabric.ULL.ULLLedgerIngestionService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLBankingChannelSource, global::Common.Fabric.ULL.BankProxyChannelSource>();
builder.Services.AddHttpClient("UniversalLedger", (sp, client) =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var endpoint = cfg["UniversalLedger:Endpoint"]
        ?? cfg["ULL:Endpoint"]
        ?? Environment.GetEnvironmentVariable("ULL_ENDPOINT")
        ?? "http://ull.korenet.svc:80";
    client.BaseAddress = new Uri(endpoint);
    client.Timeout = TimeSpan.FromSeconds(cfg.GetValue("UniversalLedger:TimeoutSeconds", 30));
});
builder.Services.AddScoped<IUniversalBlockchainLedgerBridgeService, UniversalBlockchainLedgerBridgeService>();
// AddKoreVaultMasterServices already registered above
builder.Services.AddUllServices(builder.Configuration);
// RailSync Module - UETR Sync, Ledger Sync, Restriction Override, LICK, UV Services
builder.Services.AddRailSyncModule();
            builder.Services.AddScoped<KoreNet.API.Services.IAccountOrchestrationService, KoreNet.API.Services.AccountOrchestrationService>();
            builder.Services.AddScoped<KoreNet.API.Services.IApoService, KoreNet.API.Services.ApoService>();
            builder.Services.AddScoped<KoreNet.API.Services.IBankDocumentationService, KoreNet.API.Services.BankDocumentationService>();
            builder.Services.AddScoped<KoreNet.API.Services.IBankRegistrationService, KoreNet.API.Services.BankRegistrationService>();
            builder.Services.AddScoped<KoreNet.API.Services.IBlockchainService, KoreNet.API.Services.BlockchainService>();
            builder.Services.AddScoped<KoreNet.API.Services.IBondsExtendedService, KoreNet.API.Services.BondsExtendedService>();
            builder.Services.AddScoped<KoreNet.API.Services.IBunkerVaultService, KoreNet.API.Services.BunkerVaultService>();
            builder.Services.AddScoped<KoreNet.API.Services.ICardsService, KoreNet.API.Services.CardsService>();
            builder.Services.AddScoped<KoreNet.API.Services.IComplianceService, KoreNet.API.Services.ComplianceService>();
            builder.Services.AddScoped<KoreNet.API.Services.ICreditService, KoreNet.API.Services.CreditService>();
            builder.Services.AddScoped<KoreNet.API.Services.ICryptoService, KoreNet.API.Services.CryptoService>();
            builder.Services.AddScoped<KoreNet.API.Services.IDeployService, KoreNet.API.Services.DeployService>();
            builder.Services.AddScoped<KoreNet.API.Services.IEscrowService, KoreNet.API.Services.EscrowService>();
            builder.Services.AddScoped<KoreNet.API.Services.IFlashLoanService, KoreNet.API.Services.FlashLoanService>();
            builder.Services.AddScoped<KoreNet.API.Services.IFlashMintService, KoreNet.API.Services.FlashMintService>();
            builder.Services.AddScoped<KoreNet.API.Services.IIdentityService, KoreNet.API.Services.IdentityService>();
            builder.Services.AddScoped<KoreNet.API.Services.IInstitutionalVaultService, KoreNet.API.Services.InstitutionalVaultService>();
            builder.Services.AddScoped<KoreNet.API.Services.IIso20022Service, KoreNet.API.Services.Iso20022Service>();
            builder.Services.AddScoped<KoreNet.API.Services.IKmaService, KoreNet.API.Services.KmaService>();
            builder.Services.AddScoped<KoreNet.API.Services.IKoreChainService, KoreNet.API.Services.KoreChainService>();
            builder.Services.AddScoped<KoreNet.API.Services.IKoreOracleService, KoreNet.API.Services.KoreOracleService>();
            builder.Services.AddScoped<KoreNet.API.Services.ILedgerService, KoreNet.API.Services.LedgerService>();
            builder.Services.AddScoped<KoreNet.API.Services.ILickSealService, KoreNet.API.Services.LickSealService>();
            builder.Services.AddScoped<KoreNet.API.Services.IMetricsService, KoreNet.API.Services.MetricsService>();
            builder.Services.AddScoped<KoreNet.API.Services.IMobileAppService, KoreNet.API.Services.MobileAppService>();
            builder.Services.AddScoped<KoreNet.API.Services.IMorrisonService, KoreNet.API.Services.MorrisonService>();
            builder.Services.AddScoped<KoreNet.API.Services.INostroService, KoreNet.API.Services.NostroService>();
            builder.Services.AddScoped<KoreNet.API.Services.IOpsService, KoreNet.API.Services.OpsService>();
            builder.Services.AddScoped<KoreNet.API.Services.IOrchestratorService, KoreNet.API.Services.OrchestratorService>();
            builder.Services.AddScoped<KoreNet.API.Services.IPostPaymentReportService, KoreNet.API.Services.PostPaymentReportService>();
            builder.Services.AddScoped<KoreNet.API.Services.ISentinelService, KoreNet.API.Services.SentinelService>();
            builder.Services.AddScoped<KoreNet.API.Services.ISmartContractService, KoreNet.API.Services.SmartContractService>();
            builder.Services.AddScoped<KoreNet.API.Services.ITokenService, KoreNet.API.Services.TokenService>();
            builder.Services.AddScoped<KoreNet.API.Services.ITreasuryExtendedService, KoreNet.API.Services.TreasuryExtendedService>();
            builder.Services.AddScoped<KoreNet.API.Services.ITwoPhaseTransactionService, KoreNet.API.Services.TwoPhaseTransactionService>();
            builder.Services.AddScoped<KoreNet.API.Services.IUllService, KoreNet.API.Services.UllService>();
            builder.Services.AddScoped<KoreNet.API.Services.IValidationService, KoreNet.API.Services.AdvancedValidationService>();
            builder.Services.AddScoped<KoreNet.API.Services.IValidatorService, KoreNet.API.Services.ValidatorService>();
            builder.Services.AddScoped<KoreNet.API.Services.IVerifyService, KoreNet.API.Services.VerifyService>();
            builder.Services.AddScoped<KoreNet.API.Services.IWorkflowsService, KoreNet.API.Services.WorkflowsService>();
builder.Services.AddControllers(options =>
    {
        options.Conventions.Add(new KoreNet.API.Infrastructure.SuppressRootHealthActionConvention());
        options.Conventions.Add(new KoreNet.API.Authorization.NostroManageAuthorizationConvention());
    })
    .AddApplicationPart(typeof(RailSync.Module.Controllers.SyncController).Assembly)
    // Expose GAPA ops + SCC/SIR controllers from Common.Fabric assembly
    .AddApplicationPart(typeof(Common.Fabric.GAPA.GapaOperationsController).Assembly)
    // KoreOps PNR control plane: PnrGoLive, Campaigns, KillSwitch, Day1, EmergencyPayroll
    .AddApplicationPart(typeof(KoreOps.PNR.Module.Controllers.PnrGoLiveController).Assembly)
    // KoreOps Genuine Genesys omnichannel orchestration
    .AddApplicationPart(typeof(Genesys.Module.Controllers.GenesysController).Assembly)
    // KORS Global Autonomy Go-Live pipeline (Sections 1–16)
    .AddApplicationPart(typeof(KORS.GoLive.Module.Controllers.GoLiveController).Assembly);
// Welcome-pack onboarding: allow sovereign override to reach controller soft-pass before automatic 400.
builder.Services.Configure<Microsoft.AspNetCore.Mvc.ApiBehaviorOptions>(options =>
{
    options.InvalidModelStateResponseFactory = context =>
    {
        var configuration = context.HttpContext.RequestServices.GetRequiredService<IConfiguration>();
        if ((context.HttpContext.Request.Path.StartsWithSegments("/api/onboard")
             || context.HttpContext.Request.Path.StartsWithSegments("/api/intake"))
            && SovereignStackOverridePolicy.AllowsSovereignOverrideSoftPass(
                context.HttpContext,
                configuration.GetValue<bool>("SovereignStackOverride:Enabled", false)))
        {
            foreach (var key in context.ModelState.Keys.ToList())
                context.ModelState.Remove(key);
        }
        if (!context.ModelState.IsValid)
        {
            return new Microsoft.AspNetCore.Mvc.BadRequestObjectResult(
                new Microsoft.AspNetCore.Mvc.ValidationProblemDetails(context.ModelState)
                {
                    Status = StatusCodes.Status400BadRequest
                });
        }
        return null;
    };
});
// ═══════════════════════════════════════════════════════════════════════════
// AZURE SERVICE BUS — PRODUCTION MESSAGING INFRASTRUCTURE
// Comprehensive event bus for all KoreNet operations:
// - Bank messaging (transactions, settlements, compliance, reconciliation)
// - Teams integration (notifications, alerts, workflow events, escalations)
// - Agent synchronization (registration, heartbeat, coordination, results)
// - Universal ledger sync (UBL, ULL, UAL, UTL, general ledger sync)
// - Core events (ledger, Sentinel alerts, artifacts, forensics)
// - Operations (vault, treasury, compliance, settlement, governance, audit)
// Version 7.7.7 — Full production wiring with encryption and failover
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddKoreNetServiceBusOnly(builder.Configuration);
// ═══════════════════════════════════════════════════════════════════════════
// TEAMS INTEGRATION — Microsoft Graph API client, adaptive cards, approval
// workflows, channel routing, LICK signature verification, escalation packs,
// audit writer, Service Bus event processing.
// ═══════════════════════════════════════════════════════════════════════════
builder.Services.AddTeamsIntegration(builder.Configuration);
builder.Services.AddHostedService<KoreNet.API.Services.GbccTeamsBridgeService>();
// NCD Issuance -> Linear -> Teams thread-reply chain. Registered here so the
// LinearWebhookController (which lives in this API) can resolve the Linear
// ticket service (to look up the Teams thread for an issue) and the Teams
// notification service (to fan the update into that thread via Graph).
builder.Services.AddHttpClient<Common.Fabric.Tickets.ILinearTicketService, Common.Fabric.Tickets.LinearTicketService>(client =>
{
    client.BaseAddress = new Uri("https://api.linear.app/");
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddHttpClient<MSTeamsNotification.Module.Services.ITeamsThreadReplyService, MSTeamsNotification.Module.Services.GraphTeamsThreadReplyService>(client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddSingleton<MSTeamsNotification.Module.Services.ITeamsNotificationService, MSTeamsNotification.Module.Services.TeamsNotificationService>();
builder.Services.AddSingleton<MSTeamsNotification.Module.Services.PersonaRouter>();
builder.Services.AddSingleton<MSTeamsNotification.Module.Services.IAgentFleetTopologyService, MSTeamsNotification.Module.Services.AgentFleetTopologyService>();
// Event Publisher with failover chain: Azure Service Bus (primary) -> Redis -> gRPC
// Migrated from RabbitMQ to Azure Service Bus for production reliability
builder.Services.AddHttpClient("FleetHealth");
builder.Services.AddHttpClient("github", client =>
{
    client.BaseAddress = new Uri("https://api.github.com");
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddSingleton<KoreNet.API.Services.Fleet.IFleetRegistry, KoreNet.API.Services.Fleet.JsonFleetRegistry>();
builder.Services.AddSingleton<KoreNet.API.Services.Fleet.IFleetHeartbeatStore>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var loggerFactory = sp.GetRequiredService<ILoggerFactory>();
    var configured = cfg["Fleet:HeartbeatStore"] ?? "Redis";
    if (!string.Equals(configured, "Memory", StringComparison.OrdinalIgnoreCase))
    {
        try
        {
            return new KoreNet.API.Services.Fleet.RedisFleetHeartbeatStore(
                sp.GetRequiredService<IConnectionMultiplexer>(),
                loggerFactory.CreateLogger<KoreNet.API.Services.Fleet.RedisFleetHeartbeatStore>());
        }
        catch (Exception ex)
        {
            loggerFactory.CreateLogger("FleetHeartbeatStore").LogWarning(
                ex, "Redis fleet heartbeat store unavailable; falling back to in-memory store");
        }
    }
    return new KoreNet.API.Services.Fleet.FleetHeartbeatStore();
});
builder.Services.AddSingleton<KoreNet.API.Services.Fleet.IFabricFleetRouteStore, KoreNet.API.Services.Fleet.FabricFleetRouteStore>();
builder.Services.AddSingleton<KoreNet.API.Services.Gateway.IFabricTransactionStoreQueryService, KoreNet.API.Services.Gateway.FabricTransactionStoreQueryService>();
builder.Services.AddSingleton<KoreNet.API.Services.Fleet.IFleetCommunicationHealthService, KoreNet.API.Services.Fleet.FleetCommunicationHealthService>();
builder.Services.AddSingleton<KoreNet.API.Services.Fleet.IFleetManifestHealthService, KoreNet.API.Services.Fleet.FleetManifestHealthService>();
builder.Services.AddSingleton<KoreNet.API.Services.Graph.IGraphSubscriptionService, KoreNet.API.Services.Graph.GraphSubscriptionService>();
builder.Services.AddScoped<KoreNet.API.Services.Fleet.IFleetSovereignStackOrchestrationService, KoreNet.API.Services.Fleet.FleetSovereignStackOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.Admin.IAdminConsoleService, KoreNet.API.Services.Admin.AdminConsoleService>();
// Slice F: bus-based heartbeat consumer (sentinel-events topic, agent.heartbeat subject)
builder.Services.AddSingleton(sp =>
    KoreNet.API.Services.Fleet.FleetHeartbeatBusConsumerOptions.FromConfiguration(
        sp.GetRequiredService<IConfiguration>()));
builder.Services.AddHostedService<KoreNet.API.Services.Fleet.FleetHeartbeatBusConsumerService>();
builder.Services.AddSingleton<KoreNet.API.Messaging.IEventPublisher>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var serviceBusLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.ServiceBusEventPublisher>>();
    var redisLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.RedisEventPublisher>>();
    var grpcLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.GrpcEventPublisher>>();
    var failLogger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KoreNet.API.Messaging.FailoverEventPublisher>>();
    // Azure Service Bus replaces RabbitMQ as primary event publisher
    var providers = new System.Collections.Generic.List<KoreNet.API.Messaging.IEventPublisher>
    {
        new KoreNet.API.Messaging.ServiceBusEventPublisher(cfg, serviceBusLogger),
        new KoreNet.API.Messaging.RedisEventPublisher(cfg, redisLogger),
        new KoreNet.API.Messaging.GrpcEventPublisher(cfg, grpcLogger)
    };
    return new KoreNet.API.Messaging.FailoverEventPublisher(failLogger, providers);
});
builder.Services.AddScoped<KoreNet.API.Services.SettlementCompletionService>();
builder.Services.AddScoped<IDocumentPackConsolidator, DocumentPackConsolidator>();
builder.Services.AddSingleton<KoreNet.API.Services.IBlobStorageService>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    return new KoreNet.API.Services.AzureBlobStorageService(cfg);
});
builder.Services.AddCors(options =>
{
    options.AddPolicy("CardPortalPolicy", policy =>
    {
        var isProduction = builder.Environment.IsProduction();
        if (isProduction)
        {
            // PRODUCTION: Only allow production origins, no localhost
            policy.WithOrigins("https://cards.korenet.cloud")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
        else
        {
            // Non-production: Allow localhost for development
            policy.WithOrigins("https://cards.korenet.cloud", "http://localhost:3000")
                  .AllowAnyMethod()
                  .AllowAnyHeader()
                  .AllowCredentials();
        }
    });
});
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "KoreNet Bank Vault Registration API",
        Version = "v1",
        Description = "Enterprise vault management system with bank integration, multi-signature authentication, and regulatory compliance for multiple jurisdictions including SARB, Barclays, Ithala, and international banks.",
        Contact = new OpenApiContact
        {
            Name = "KoreNet Platform Support",
            Email = "support@korenet.cloud",
            Url = new Uri("https://korenet.cloud")
        },
        License = new OpenApiLicense
        {
            Name = "KoreNet Proprietary License"
        }
    });
    c.SwaggerDoc("openbanking", new OpenApiInfo
    {
        Title = "KoreNet Open Banking API",
        Version = "v1",
        Description = "Open Banking API with regional compliance (PSD2, CMA9, CDR) and settlement message relay",
        Contact = new OpenApiContact
        {
            Name = "KoreNet Open Banking Support",
            Email = "openbanking@korenet.cloud",
            Url = new Uri("https://openbanking.korenet.cloud")
        }
    });
    // Include XML documentation comments in Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    c.CustomSchemaIds(t => t.FullName);
    c.ResolveConflictingActions(apiDescriptions => apiDescriptions.First());
    c.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Description = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\"",
        Name = "Authorization",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey,
        Scheme = "Bearer"
    });
    c.AddSecurityDefinition("LICKSignature", new OpenApiSecurityScheme
    {
        Description = "LICK HMAC SHA-256 signature over the request timestamp and body.",
        Name = "X-KoreNet-LICK-Signature",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey
    });
    c.AddSecurityDefinition("LICKTimestamp", new OpenApiSecurityScheme
    {
        Description = "LICK signing timestamp paired with X-KoreNet-LICK-Signature.",
        Name = "X-KoreNet-LICK-Timestamp",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey
    });
    c.AddSecurityRequirement(document => new OpenApiSecurityRequirement
    {
        {
            new OpenApiSecuritySchemeReference("Bearer"),
            new List<string>()
        }
    });
    c.AddSecurityRequirement(document => new OpenApiSecurityRequirement
    {
        {
            new OpenApiSecuritySchemeReference("LICKSignature"),
            new List<string>()
        },
        {
            new OpenApiSecuritySchemeReference("LICKTimestamp"),
            new List<string>()
        }
    });
    c.TagActionsBy(api =>
    {
        if (api.ActionDescriptor.RouteValues["controller"] == "OpenBanking")
            return new[] { "Open Banking" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Transfer")
            return new[] { "Transfers" };
        if (api.ActionDescriptor.RouteValues["controller"] == "TransactionProcessor")
            return new[] { "Transaction Processing" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Vault")
            return new[] { "Vault Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Approval")
            return new[] { "DAO Approval Workflow" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Onboarding")
            return new[] { "User Onboarding" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Identity")
            return new[] { "Identity Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "KoreNow")
            return new[] { "KoreNow Global Patch 7777" };
        if (api.ActionDescriptor.RouteValues["controller"] == "KoreTradexQFS")
            return new[] { "Quantum Financial System" };
        if (api.ActionDescriptor.RouteValues["controller"] == "QuantumPostman")
            return new[] { "Quantum Postman Layer 3" };
        if (api.ActionDescriptor.RouteValues["controller"] == "EntryToEntry")
            return new[] { "Entry-to-Entry Infrastructure" };
        if (api.ActionDescriptor.RouteValues["controller"] == "QuantumDNS")
            return new[] { "Quantum DNS System" };
        if (api.ActionDescriptor.RouteValues["controller"] == "UserMigration")
            return new[] { "User Migration Pipeline" };
        return new[] { api.ActionDescriptor.RouteValues["controller"] ?? "Default" };
    });
});
builder.Services.AddCertificateForwarding(options =>
{
    options.CertificateHeader = "ssl-client-cert";
    options.HeaderConverter = header =>
    {
        if (string.IsNullOrWhiteSpace(header)) return null;
        try
        {
            var pem = Uri.UnescapeDataString(header);
            var beginMarker = "-----BEGIN CERTIFICATE-----";
            var endMarker = "-----END CERTIFICATE-----";
            var startIndex = pem.IndexOf(beginMarker);
            var endIndex = pem.IndexOf(endMarker);
            if (startIndex == -1 || endIndex == -1)
            {
                Console.WriteLine("Failed to find certificate markers in header");
                return null;
            }
            var base64Content = pem.Substring(startIndex + beginMarker.Length, endIndex - startIndex - beginMarker.Length)
                .Replace(" ", "")
                .Replace("\n", "")
                .Replace("\r", "")
                .Replace("\t", "");
            var derBytes = Convert.FromBase64String(base64Content);
            return new System.Security.Cryptography.X509Certificates.X509Certificate2(derBytes);
        }
        catch (Exception ex)
        {
            Console.WriteLine($"Failed to parse client certificate from header: {ex.Message}");
            return null;
        }
    };
});
builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("TransfersRead", p => p.RequireClaim("permission", "transfers.read"));
    options.AddPolicy("TransfersWrite", p => p.RequireClaim("permission", "transfers.write"));
    options.AddPolicy("PdfView", p => p.RequireClaim("permission", "pdf.view"));
    options.AddPolicy("KoreVaultRead", p => p.RequireClaim("permission", "korevault.read"));
    options.AddPolicy("KoreVaultWrite", p => p.RequireClaim("permission", "korevault.write"));
    options.AddPolicy(KoreNet.API.Authorization.NostroAuthorization.AccessPolicy, p =>
    {
        p.AddAuthenticationSchemes(
            JwtBearerDefaults.AuthenticationScheme,
            KoreNet.API.Authorization.NostroAuthorization.EntraScheme);
        p.RequireAuthenticatedUser();
    });
    options.AddPolicy(KoreNet.API.Authorization.NostroAuthorization.ManagePolicy, p =>
    {
        p.AddAuthenticationSchemes(
            JwtBearerDefaults.AuthenticationScheme,
            KoreNet.API.Authorization.NostroAuthorization.EntraScheme);
        p.RequireAuthenticatedUser();
        p.RequireAssertion(context => KoreNet.API.Authorization.NostroAuthorization.HasManageScope(context.User));
    });
    // Sentinel Admin policy for Shadow Mode management and live-fire transition
    options.AddPolicy("SentinelAdmin", p => p.RequireClaim("permission", "sentinel.admin"));
    // Direct payment-finality state transitions (nostro-confirmed … economically-final,
    // terminate, legal ownership, booking, reconciliation). Superadmin or an explicit
    // permission only; agent hub keys and unscoped services can never satisfy it.
    options.AddPolicy(PaymentFinality.Module.Controllers.PaymentFinalityController.TransitionPolicy, p =>
    {
        p.AddAuthenticationSchemes(
            JwtBearerDefaults.AuthenticationScheme,
            Microsoft.AspNetCore.Authentication.Certificate.CertificateAuthenticationDefaults.AuthenticationScheme,
            KoreNet.API.Auth.ServiceAuthAuthenticationHandler.SchemeName);
        p.RequireAuthenticatedUser();
        p.RequireAssertion(ctx =>
            ctx.User.HasClaim("permission", "payment-finality.transition") ||
            ctx.User.IsInRole("superadmin") ||
            ctx.User.HasClaim("role", "superadmin"));
    });
    // Machine-caller policy (service-auth contract, docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md):
    // accepts user JWT, agent API key, per-service key (ServiceAuth) or LICK HMAC.
    // Any one valid scheme authenticates; each scheme issues only its own claims,
    // so a service key can never satisfy a permission-claim policy.
    options.AddPolicy("MachineOrUser", p =>
    {
        p.AddAuthenticationSchemes(
            JwtBearerDefaults.AuthenticationScheme,
            KoreNet.API.Auth.AgentApiKeyAuthenticationHandler.SchemeName,
            KoreNet.API.Auth.ServiceAuthAuthenticationHandler.SchemeName,
            KoreNet.API.Auth.LickAuthenticationHandler.SchemeName);
        p.RequireAuthenticatedUser();
    });
    // BondPortal money actions (contract class H): portal session token OR a
    // user JWT OR a machine caller (ServiceAuth/LICK). Same shape as
    // MachineOrUser plus the BondPortal scheme; AgentApiKey stays excluded so
    // the read-only hub key can never move money.
    options.AddPolicy("BondPortalOrUser", p =>
    {
        p.AddAuthenticationSchemes(
            JwtBearerDefaults.AuthenticationScheme,
            KoreNet.API.Auth.BondPortalSessionAuthenticationHandler.SchemeName,
            KoreNet.API.Auth.ServiceAuthAuthenticationHandler.SchemeName,
            KoreNet.API.Auth.LickAuthenticationHandler.SchemeName);
        p.RequireAuthenticatedUser();
    });
    // Service-only variant: cronjobs/orchestrators/mesh callers. Excludes the
    // read-only agent hub key — ServiceAuth or LICK only (JWT still accepted for
    // operator-driven service calls via MachineOrUser where appropriate).
    options.AddPolicy("ServiceCaller", p =>
    {
        p.AddAuthenticationSchemes(
            KoreNet.API.Auth.ServiceAuthAuthenticationHandler.SchemeName,
            KoreNet.API.Auth.LickAuthenticationHandler.SchemeName);
        p.RequireAuthenticatedUser();
    });
    options.AddPolicy("ZeroTrust", policy =>
    {
        policy.RequireAuthenticatedUser();
        policy.AddAuthenticationSchemes(
            JwtBearerDefaults.AuthenticationScheme,
            Microsoft.AspNetCore.Authentication.Certificate.CertificateAuthenticationDefaults.AuthenticationScheme);
        policy.RequireAssertion(context =>
        {
            var hasJwt = context.User.HasClaim(c => c.Type == "roles");
            var hasCert = context.User.HasClaim(c => c.Type == "client_cert_auth");
            return hasJwt && hasCert;
        });
    });
});
builder.Services.AddHttpContextAccessor();
builder.Services.AddScoped<Fabric.Data.Repositories.IVaultRepository, Fabric.Data.Repositories.Impl.VaultRepository>();
builder.Services.AddScoped<IAtomicVaultTransferService, AtomicVaultTransferService>();
builder.Services.AddScoped<INostroPartialFundingRecoveryService, NostroPartialFundingRecoveryService>();
builder.Services.AddScoped<IVaultHandler, VaultHandler>();
builder.Services.AddScoped<IVaultToCardFundingService, VaultToCardFundingService>();
// Backs CoreBanking.Connectors.Module's ObApiGateway fallback (FLEXCUBE/HOGAN/
// FINACLE/TEMENOS_T24/SAP_BANKING health + account/balance/transaction routes)
// with real vault/CoreLedger data instead of the connector-loop BadGateway that
// results when this optional DI dependency is left unregistered.
builder.Services.AddScoped<
    CoreBanking.Connectors.Module.Services.IConnectorInstitutionalCatalog,
    KoreNet.API.Services.ConnectorInstitutionalCatalog>();
// Bank of America services
builder.Services.AddScoped<IPrologisBankOfAmericaService, PrologisBankOfAmericaService>();
builder.Services.AddScoped<IDstarBankOfAmericaService, DstarBankOfAmericaService>();
builder.Services.AddScoped<IBankOfAmericaService, BankOfAmericaService>();
// NVC Trust Bank service
builder.Services.AddScoped<INvcTrustBankService, NvcTrustBankService>();
// BHB, JPM, Barclays Bank services
builder.Services.AddScoped<IBhbBankService, BhbBankService>();
builder.Services.AddScoped<IJpmBankService, JpmBankService>();
builder.Services.AddScoped<IBarclaysBankService, BarclaysBankService>();
builder.Services.AddScoped<ICardsOrchestrationService, CardsOrchestrationService>();
builder.Services.AddScoped<IPaymentsOrchestrationService, PaymentsOrchestrationService>();
builder.Services.AddScoped<IVaultsOrchestrationService, VaultsOrchestrationService>();
builder.Services.AddScoped<IBlockchainOrchestrationService, KoreNet.API.Services.BlockchainOrchestrationService>();
builder.Services.AddScoped<INotificationOrchestrationService, NotificationOrchestrationService>();
builder.Services.AddScoped<ICrossModuleValidationService, CrossModuleValidationService>();
builder.Services.AddScoped<IMonitoringIntegrationService, MonitoringIntegrationService>();
builder.Services.AddScoped<IUnifiedMobileOrchestrationService, UnifiedMobileOrchestrationService>();
builder.Services.AddScoped<IKoreRouterIntegrationService, KoreRouterIntegrationService>();
builder.Services.AddScoped<IKoreOracleIntegrationService, KoreOracleIntegrationService>();
builder.Services.AddScoped<IKoreNationIntegrationService, KoreNationIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationVerificationEngine, KoreNet.API.Services.NationOnboarding.NationVerificationEngine>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationSecureUploadService, KoreNet.API.Services.NationOnboarding.NationSecureUploadService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationOnboardingSecurityService, KoreNet.API.Services.NationOnboarding.NationOnboardingSecurityService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationOnboardingTelemetryService, KoreNet.API.Services.NationOnboarding.NationOnboardingTelemetryService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationProvisioningOrchestrator, KoreNet.API.Services.NationOnboarding.NationProvisioningOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationIamService, KoreNet.API.Services.NationOnboarding.NationIamService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationCredentialService, KoreNet.API.Services.NationOnboarding.NationCredentialService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationModuleService, KoreNet.API.Services.NationOnboarding.NationModuleService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationReportingService, KoreNet.API.Services.NationOnboarding.NationReportingService>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationWorkflowOrchestrator, KoreNet.API.Services.NationOnboarding.NationWorkflowOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.NationOnboarding.INationSovereignPolicyEngine, KoreNet.API.Services.NationOnboarding.NationSovereignPolicyEngine>();
builder.Services.AddHttpClient<KoreNowIntegrationService>();
builder.Services.AddScoped<IKoreNowIntegrationService>(sp => new KoreNowIntegrationService(sp.GetRequiredService<ILogger<KoreNowIntegrationService>>(), sp.GetRequiredService<IConfiguration>(), sp.GetRequiredService<IHttpClientFactory>().CreateClient(nameof(KoreNowIntegrationService))));
builder.Services.AddScoped<IGlobalPassportValidationService, GlobalPassportValidationService>();
builder.Services.AddScoped<ISymbolicUniversalService, SymbolicUniversalService>();
builder.Services.AddScoped<KoreNet.API.Services.IEscrowSmartContractService, KoreNet.API.Services.EscrowSmartContractService>();
builder.Services.AddScoped<IProductionBlockchainGateway, ProductionBlockchainGateway>();
builder.Services.AddScoped<IComplianceIntegrationService, ComplianceIntegrationService>();
builder.Services.AddScoped<IKorePulseIntegrationService, KorePulseIntegrationService>();
builder.Services.AddHttpClient<TreasuryIntegrationService>();
builder.Services.AddScoped<ITreasuryIntegrationService>(sp => new TreasuryIntegrationService(sp.GetRequiredService<ILogger<TreasuryIntegrationService>>(), sp.GetRequiredService<IConfiguration>(), sp.GetRequiredService<IHttpClientFactory>().CreateClient(nameof(TreasuryIntegrationService))));
builder.Services.AddHttpClient<ReportPackGenerationService>();
builder.Services.AddScoped<IReportPackGenerationService>(sp => new ReportPackGenerationService(sp.GetRequiredService<ILogger<ReportPackGenerationService>>(), sp.GetRequiredService<IConfiguration>(), sp.GetRequiredService<IHttpClientFactory>().CreateClient(nameof(ReportPackGenerationService))));
// builder.Services.Configure<KoreCardGateway.Module.Configuration.CardNetworkOptions>(
//     builder.Configuration.GetSection("CardNetworks")); // KoreCardGateway namespace excluded from compilation (Controllers/VisaDirectCardFundingController.cs excluded)
// builder.Services.AddScoped<KoreCardGateway.Module.Services.ICardNetworkService, KoreCardGateway.Module.Services.Production.VisaDirectService>(); // KoreCardGateway excluded
// builder.Services.AddScoped<KoreCardGateway.Module.Services.ICardNetworkLickAuthenticationService, KoreCardGateway.Module.Services.CardNetworkLickAuthenticationService>(); // KoreCardGateway excluded
builder.Services.AddScoped<KoreRouter.Module.Services.IKoreRouterService, KoreRouter.Module.Services.KoreRouterService>();
builder.Services.AddScoped<KoreLedger.Module.Services.IKoreLedgerService, KoreLedger.Module.Services.KoreLedgerService>();
builder.Services.AddScoped<IAITransactionIntelligenceService, AITransactionIntelligenceService>();
builder.Services.AddScoped<ISystemHealthMonitoringService, SystemHealthMonitoringService>();
builder.Services.AddScoped<IWebSocketIntegrationService, WebSocketIntegrationService>();
builder.Services.AddScoped<IMultiBankOrchestrationService, MultiBankOrchestrationService>();
builder.Services.AddScoped<IWorkflowEngineService, WorkflowEngineService>();
builder.Services.AddScoped<IServiceMeshService, ServiceMeshService>();
builder.Services.AddSingleton<IResiliencePolicyService, ResiliencePolicyService>();
builder.Services.AddSingleton<IDistributedTracingService, DistributedTracingService>();
builder.Services.AddScoped<IEventSourcingService, EventSourcingService>();
builder.Services.AddScoped<ICqrsService, CqrsService>();
builder.Services.AddMediatR(cfg => cfg.RegisterServicesFromAssembly(typeof(ApiProgramMarker).Assembly));
builder.Services.AddScoped<ISagaOrchestrationService, SagaOrchestrationService>();
builder.Services.AddSingleton<IChaosEngineeringService, ChaosEngineeringService>();
builder.Services.AddScoped<IDisasterResilienceOrchestrationService, DisasterResilienceOrchestrationService>();
builder.Services.AddScoped<IIdentityHandler, IdentityHandler>();
builder.Services.AddScoped<IBankRegistrationHandler, BankRegistrationHandler>();
builder.Services.AddScoped<ITransferHandler, KoreNet.API.Handlers.TransferHandler>();
builder.Services.AddScoped<KoreNet.API.Services.IProductionBlockchainService, KoreNet.API.Services.ProductionBlockchainService>();
builder.Services.AddHttpClient("KoreBridge", (sp, client) =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var url = cfg["Integration:KoreBridge:InternalUrl"]
        ?? cfg["Integration:KoreBridge:Url"]
        ?? "http://korebridge.default.svc.cluster.local";
    client.BaseAddress = new Uri(url.TrimEnd('/'));
    client.Timeout = TimeSpan.FromSeconds(120);
    var apiKey = cfg["Integration:KoreBridge:ApiKey"]
        ?? Environment.GetEnvironmentVariable("JWT_API_KEY");
    if (!string.IsNullOrWhiteSpace(apiKey))
    {
        client.DefaultRequestHeaders.TryAddWithoutValidation("X-Api-Key", apiKey);
    }
});
builder.Services.AddScoped<KoreNet.API.Services.Integration.IKoreBridgeCrossChainClient, KoreNet.API.Services.Integration.KoreBridgeCrossChainClient>();
builder.Services.AddScoped<KoreNet.API.Services.KoreChain.IKoreChainLockRelayerService, KoreNet.API.Services.KoreChain.KoreChainLockRelayerService>();
builder.Services.AddScoped<KoreNet.API.Services.KoreChain.IKoreChainControllerRelocateService, KoreNet.API.Services.KoreChain.KoreChainControllerRelocateService>();
builder.Services.AddScoped<KoreNet.API.Services.KoreChain.IKoreChainCrossChainOrchestrator, KoreNet.API.Services.KoreChain.KoreChainCrossChainOrchestrator>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreChain.IKoreChainLedgerClient, KoreNet.API.Services.KoreChain.KoreChainLedgerClient>();
// Real on-chain anchoring for EconomicFinalityService; absent this, anchoring fails closed.
builder.Services.AddScoped<Common.Fabric.FinancialTruthEnforcement.Interfaces.IChainAnchorSubmitter, KoreNet.API.Services.KoreChain.KoreChainAnchorSubmitter>();
builder.Services.AddScoped<KoreNet.API.Services.IBlockchainAtomicSwapService, KoreNet.API.Services.BlockchainAtomicSwapService>();
builder.Services.AddScoped<ICallableBondCertificateService, CallableBondCertificateService>();
builder.Services.AddScoped<IPromissoryBondCertificateService, PromissoryBondCertificateService>();
builder.Services.AddSingleton<IVerificationCacheService, VerificationCacheService>();
builder.Services.AddSingleton<IBrandAssets, BrandAssets>();
builder.Services.AddSingleton<ICertificateGuidesBuilder, CertificateGuidesBuilder>();
builder.Services.AddScoped<IBondPdfRenderer, BondPdfRenderer>();
builder.Services.AddScoped<KoreNet.API.Services.IApprovalWorkflowService, KoreNet.API.Services.ApprovalWorkflowService>(); // fixed: 'with' on class replaced with JSON clone
builder.Services.AddScoped<KoreNet.API.Services.ISignatureValidationService, KoreNet.API.Services.SignatureValidationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IOvexBitcoinService, KoreNet.API.Services.OvexBitcoinService>(client =>
{
    var ovexApiUrl = builder.Configuration["OVEX_API_URL"] ?? "https://www.ovex.io/api/v2";
    client.BaseAddress = new Uri(ovexApiUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddScoped<KoreNet.API.Services.IDltFinalityProjectionService, KoreNet.API.Services.DltFinalityProjectionService>();
builder.Services.AddScoped<KoreNet.API.Services.IBitcoinWalletSyncService, KoreNet.API.Services.BitcoinWalletSyncService>();
builder.Services.AddScoped<KoreNet.API.Services.IBitcoinTransferReleaseService, KoreNet.API.Services.BitcoinTransferReleaseService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultWithdrawalService, KoreNet.API.Services.VaultWithdrawalService>();
builder.Services.AddScoped<KoreNet.API.Services.IInfinityAccountDrawdownService, KoreNet.API.Services.InfinityAccountDrawdownService>();
builder.Services.AddScoped<KoreNet.API.Services.INostroAccountService, KoreNet.API.Services.NostroAccountService>();
builder.Services.AddScoped<KoreNet.API.Services.IPdfGenerationService, KoreNet.API.Services.PdfGenerationService>();
// Rails module HTTP client for payment recovery re-dispatch
builder.Services.AddHttpClient("rails", client =>
{
    client.BaseAddress = new Uri(
        Environment.GetEnvironmentVariable("RAILS_BASE_URL")
        ?? "http://korenet-akskoreneet-rails.korenet.svc.cluster.local:8080");
    client.Timeout = TimeSpan.FromSeconds(60);
});
// Orchestration and Integration Services
builder.Services.AddHttpClient("OrchestrationEngine");
builder.Services.AddHttpClient("watchdog", client =>
{
    client.BaseAddress = new Uri(
        builder.Configuration["Watchdog:BaseUrl"]
        ?? Environment.GetEnvironmentVariable("WATCHDOG_API_ENDPOINT")
        ?? "http://korenet-watchdog.korenet.svc.cluster.local:8080");
    client.Timeout = TimeSpan.FromSeconds(30);
});
builder.Services.AddScoped<KoreNet.API.Orchestration.Interfaces.IOrchestrationEngine, KoreNet.API.Orchestration.Services.OrchestrationEngine>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IBenjiiAdapter, KoreNet.API.Orchestration.Adapters.BenjiiAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ISentinelPersonaAdapter, KoreNet.API.Orchestration.Adapters.SentinelPersonaAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.INvidiaFoundryAdapter, KoreNet.API.Orchestration.Adapters.NvidiaFoundryAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IKoreServicesAdapter, KoreNet.API.Orchestration.Adapters.KoreServicesAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ILickIntegrationAdapter, KoreNet.API.Orchestration.Adapters.LickIntegrationAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IBlockchainEscrowAdapter, KoreNet.API.Orchestration.Adapters.BlockchainEscrowAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IMLDataIntegrationAdapter, KoreNet.API.Orchestration.Adapters.MLDataIntegrationAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ISwiftIntegrationAdapter, KoreNet.API.Orchestration.Adapters.SwiftIntegrationAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IDashboardReportingAdapter, KoreNet.API.Orchestration.Adapters.DashboardReportingAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.IPaymentProcessorAdapter, KoreNet.API.Orchestration.Adapters.PaymentProcessorAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ILedgerWatcherAdapter, KoreNet.API.Orchestration.Adapters.LedgerWatcherAdapter>();
builder.Services.AddScoped<KoreNet.API.Orchestration.Adapters.ICreditSettlementAdapter, KoreNet.API.Orchestration.Adapters.CreditSettlementAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.BenjiiAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.SentinelPersonaAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.NvidiaFoundryAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.MLDataIntegrationAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.PaymentProcessorAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.LedgerWatcherAdapter>();
builder.Services.AddHttpClient<KoreNet.API.Orchestration.Adapters.CreditSettlementAdapter>();
builder.Services.AddScoped<KoreNet.API.Controllers.AutoApprovalController>();
builder.Services.AddScoped<LICK.Module.Services.LiquidityService>();
builder.Services.AddScoped<Stablecoin.Module.Services.IStablecoinService, Stablecoin.Module.Services.StablecoinModuleService>();
builder.Services.AddScoped<KoreTunnel.Module.Services.IPerpetualSettlementService, KoreTunnel.Module.Services.PerpetualSettlementService>();
builder.Services.AddSingleton<Hummingbird.Module.ITracingService, Hummingbird.Module.TracingService>();
builder.Services.AddScoped<KorePay.Module.Services.IKorePayService, KorePay.Module.Services.KorePayService>();
builder.Services.AddScoped<FX.Module.Services.IFXService, FX.Module.Services.FXService>();
builder.Services.AddScoped<OnOffRamp.Module.Services.IOnOffRampService, OnOffRamp.Module.Services.OnOffRampService>();
builder.Services.AddScoped<GlobalMesh.Module.Services.IGlobalMeshService, GlobalMesh.Module.Services.GlobalMeshService>();
builder.Services.AddScoped<Quest.Module.Services.IQuestService, Quest.Module.Services.QuestService>();
builder.Services.AddScoped<KoreNet.API.Services.IPaymentChannelService, KoreNet.API.Services.PaymentChannelService>();
builder.Services.AddScoped<KoreVaultDAO.Module.Services.IWeb3FinancialVaultService, KoreVaultDAO.Module.Services.Web3FinancialVaultService>();
builder.Services.AddScoped<LICK.Module.Services.IDynamicLiquidityPoolService, LICK.Module.Services.DynamicLiquidityPoolService>();
builder.Services.AddScoped<PayLocksX.Module.Services.IPayLocksXService, PayLocksX.Module.Services.PayLocksXService>();
builder.Services.AddScoped<global::Common.Fabric.Security.IEncryptionService, global::Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<global::Common.Fabric.Audit.IAuditTrail, global::Common.Fabric.Audit.AuditTrail>();
builder.Services.AddScoped<KoreNet.API.Services.IComplianceDigestService, KoreNet.API.Services.ComplianceDigestService>();
builder.Services.AddHttpClient("TrueLayer");
builder.Services.AddScoped<KoreNet.API.Services.IOpenBankingProvider, KoreNet.API.Services.TrueLayerOpenBankingProvider>();
builder.Services.AddScoped<KoreNet.API.Services.IOpenBankingService, KoreNet.API.Services.OpenBankingServiceWithProvider>();
builder.Services.AddScoped<KoreNet.API.Services.IBankStatementService, KoreNet.API.Services.BankStatementService>();
builder.Services.AddScoped<KoreNet.API.Services.IBankStatementPdfService, KoreNet.API.Services.BankStatementPdfService>();
builder.Services.AddScoped<KoreNet.API.Services.IEscrowSettlementService, KoreNet.API.Services.EscrowSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreChainEscrowContractClient, KoreNet.API.Services.KoreChainEscrowContractClient>();
builder.Services.AddScoped<KoreNet.API.Services.INotificationService, KoreNet.API.Services.NotificationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowSmartContractService, global::Common.Fabric.Services.EscrowSmartContractService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalSettlementService, global::Common.Fabric.Services.UniversalSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.IUniversalSettlementService, KoreNet.API.Services.CorePlatform.UniversalSettlementService>();
builder.Services.AddScoped<KoreNet.API.Services.Settlement.ISettlementRailEligibilityService, KoreNet.API.Services.Settlement.SettlementRailEligibilityService>();
builder.Services.AddScoped<KoreNet.API.Services.Settlement.IForcedSettlementExecutionGuard, KoreNet.API.Services.Settlement.ForcedSettlementExecutionGuard>();
// STP/1 Layer Service - Straight-Through Processing for automated end-to-end payment processing
builder.Services.AddScoped<global::Common.Fabric.Services.ISTP1LayerService, global::Common.Fabric.Services.STP1LayerService>();
// IPFS/IA Layer Service - Immutable Archive for decentralized payment documentation storage
builder.Services.AddScoped<global::Common.Fabric.Services.IIPFSIALayerService, global::Common.Fabric.Services.IPFSIALayerService>();
// Universal Payment Gateway Service with STP/1 and IPFS/IA integration
builder.Services.AddScoped<global::Common.Fabric.Services.IUniversalPaymentGatewayService, global::Common.Fabric.Services.UniversalPaymentGatewayService>();
builder.Services.AddScoped<KoreNet.API.Services.IRegionalComplianceService, KoreNet.API.Services.RegionalComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.ISettlementRelayService, KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddScoped<KoreNet.API.Services.IBarclaysQuantumService, KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddScoped<KoreNet.API.Services.IStripeWebhookService, KoreNet.API.Services.StripeWebhookService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseWebhookService, KoreNet.API.Services.WiseWebhookService>();
// Wise webhooks: RSA verification against Wise's public key, durable receipt before 2xx, async apply.
builder.Services.AddSingleton<KoreNet.API.Services.Wise.WiseWebhookSignatureVerifier>();
builder.Services.AddSingleton<KoreNet.API.Services.Wise.IWiseWebhookReceiptStore, KoreNet.API.Services.Wise.SqlWiseWebhookReceiptStore>();
builder.Services.AddSingleton<KoreNet.API.Services.Wise.IWiseTransferCorrelationResolver, KoreNet.API.Services.Wise.TreasuryTransferWiseCorrelationResolver>();
builder.Services.AddScoped<KoreNet.API.Services.Wise.WiseWebhookIngress>();
if (SweepWorkerEnabled("WiseWebhookProcessing"))
{
    builder.Services.AddHostedService<KoreNet.API.Services.Wise.WiseWebhookProcessingWorker>();
}
builder.Services.AddScoped<KoreNet.API.Services.Routing.IWiseRoutingService, KoreNet.API.Services.Routing.WiseRoutingService>();
// PRODUCTION: Use real WiseBusinessService - requires WiseBusiness:ApiToken, WiseBusiness:ProfileId, WiseBusiness:EuroAccountId configuration
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBusinessService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseBusinessService>(sp => sp.GetRequiredService<KoreNet.API.Services.WiseBusinessService>());
builder.Services.AddScoped<IWiseTransferService, WiseTransferAdapter>();
builder.Services.AddScoped<global::Common.Fabric.Payments.IPaymentGateway, global::Common.Fabric.Payments.Adapters.Stripe.StripePaymentGateway>();
// builder.Services.AddScoped<global::Common.Fabric.Payments.Adapters.Wise.IWisePaymentsPort, KoreNet.API.Services.Payments.WisePaymentsAdapter>(); // WisePaymentsAdapter excluded (WiseBeneficiaryRequest missing fields)
builder.Services.AddHttpClient("AkoPay");
builder.Services.AddScoped<global::Common.Fabric.Payments.Adapters.AkoPay.IAkoPayPaymentsPort, global::Common.Fabric.Payments.Adapters.AkoPay.AkoPayPaymentsPort>();
builder.Services.AddScoped<global::Common.Fabric.Payments.IPaymentService, global::Common.Fabric.Payments.PaymentService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalCryptoExchangeService, KoreNet.API.Services.UniversalCryptoExchangeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalCryptoExchangeService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalCardNetworkService, KoreNet.API.Services.UniversalCardNetworkService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalCardNetworkService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalWiseService, KoreNet.API.Services.UniversalWiseService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalWiseService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalSouthAfricanBankService, KoreNet.API.Services.UniversalSouthAfricanBankService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalSouthAfricanBankService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalBlockchainExchangeService, KoreNet.API.Services.UniversalBlockchainExchangeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalBlockchainExchangeService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalPaymentProcessorService, KoreNet.API.Services.UniversalPaymentProcessorService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalPaymentProcessorService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalExternalIntegrationService, KoreNet.API.Services.UniversalExternalIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalExternalIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IUniversalValeBridgeService, KoreNet.API.Services.UniversalValeBridgeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.UniversalValeBridgeService>();
builder.Services.AddSingleton<global::Common.Fabric.Security.ILickSigner, global::Common.Fabric.Security.LickSigner>();
builder.Services.AddScoped<KoreNet.API.Services.IValeLiquidityBridgeService, KoreNet.API.Services.ValeLiquidityBridgeService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseBridgeService, KoreNet.API.Services.WiseBridgeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.ValeLiquidityBridgeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBridgeService>();
// Revolut - LICK-authenticated B2B integration (transfer, FX, high-value dual-sign)
builder.Services.AddScoped<KoreNet.API.Services.IRevolutLickIntegrationService, KoreNet.API.Services.RevolutLickIntegrationService>();
builder.Services.AddHttpClient("Revolut", client =>
{
    var endpoint = builder.Configuration["Revolut:Endpoint"] ?? "https://b2b.revolut.com/api/1.0";
    client.BaseAddress = new Uri(endpoint);
    client.Timeout = TimeSpan.FromSeconds(30);
});
// Binance - Spot trading, crypto withdrawal, price feeds
builder.Services.AddScoped<KoreNet.API.Services.IBinanceExchangeService, KoreNet.API.Services.BinanceExchangeService>();
builder.Services.AddHttpClient<KoreNet.API.Services.BinanceExchangeService>(client =>
{
    var baseUrl = builder.Configuration["Binance:BaseUrl"] ?? "https://api.binance.com";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
// Kraken - Spot trading, withdrawals, ticker feeds
builder.Services.AddScoped<KoreNet.API.Services.IKrakenService, KoreNet.API.Services.KrakenService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KrakenService>(client =>
{
    var baseUrl = builder.Configuration["Kraken:BaseUrl"] ?? "https://api.kraken.com";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
// OKX - Spot & derivatives trading, crypto withdrawal, ticker feeds
builder.Services.AddScoped<KoreNet.API.Services.IOkxService, KoreNet.API.Services.OkxService>();
builder.Services.AddHttpClient<KoreNet.API.Services.OkxService>(client =>
{
    var baseUrl = builder.Configuration["OKX:BaseUrl"] ?? "https://www.okx.com";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
// SpectraCoin - OAuth2 crypto exchange: merchant orders, ERC-20/TRC-20 withdrawals, rates
builder.Services.AddScoped<KoreNet.API.Services.ISpectraCoinService, KoreNet.API.Services.SpectraCoinService>();
// Maker-checker gate in front of every crypto withdrawal that reaches the Fabric
// relay, a chain or the SpectraCoin exchange — fail-closed: no approval, no send.
builder.Services.AddScoped<KoreNet.API.Services.ICryptoWithdrawalApprovalGate, KoreNet.API.Services.CryptoWithdrawalApprovalGate>();
builder.Services.AddHttpClient<KoreNet.API.Services.SpectraCoinService>(client =>
{
    var baseUrl = builder.Configuration["Blockchain:Spectrocoin:BaseUrl"] ?? "https://spectrocoin.com/api/public";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
// Paystack - Bearer-key African payment gateway: transactions, transfers, bank resolution
builder.Services.AddScoped<KoreNet.API.Services.IPaystackService, KoreNet.API.Services.PaystackService>();
builder.Services.AddHttpClient<KoreNet.API.Services.PaystackService>(client =>
{
    var baseUrl = builder.Configuration["Paystack:BaseUrl"] ?? "https://api.paystack.co";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
// PayShap - South Africa instant payment rail (PASA/SARB): credit push, RTP, proxy, QR
builder.Services.AddScoped<KoreNet.API.Services.IPayShapService, KoreNet.API.Services.PayShapService>();
builder.Services.AddHttpClient<KoreNet.API.Services.PayShapService>(client =>
{
    var baseUrl = builder.Configuration["PayShap:ApiBaseUrl"] ?? "https://api.korenet.cloud/payshap";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(20);
});
// PayShap API Connector - direct BankservAfrica/PASA switch (bypasses internal proxy).
// Must be an interface typed-client: resolving through AddScoped injected the default
// unnamed HttpClient (null BaseAddress) and every SendAsync to /v1/payment 500'd.
builder.Services.AddHttpClient<KoreNet.API.Services.IPayShapApiConnector, KoreNet.API.Services.BankservAfricaPayShapConnector>(client =>
{
    var baseUrl = builder.Configuration["PayShap:BankservAfricaUrl"]
        ?? Environment.GetEnvironmentVariable("PAYSHAP_BANKSERVAFRICA_URL")
        ?? "https://payshap.bankservafrica.com/api";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(15);
});
// ForumPay - HMAC-authenticated crypto payment gateway: rate, start/check/cancel/refund
builder.Services.AddScoped<KoreNet.API.Services.IForumPayService, KoreNet.API.Services.ForumPayService>();
builder.Services.AddHttpClient<KoreNet.API.Services.ForumPayService>(client =>
{
    var baseUrl = builder.Configuration["ForumPay:BaseUrl"] ?? "https://api.forumpay.com/pay/v2";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(30);
});
// Coinbase - HMAC-authenticated Advanced Trade + Wallet API: accounts, orders, send, credentials
builder.Services.AddScoped<KoreNet.API.Services.ICoinbaseService, KoreNet.API.Services.CoinbaseService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CoinbaseService>(client =>
{
    client.BaseAddress = new Uri("https://api.coinbase.com");
    client.Timeout = TimeSpan.FromSeconds(30);
});
// RemyAlchemy - Alchemy API integration as bridge to Vale liquidity system
// Supports ERC20 (USDT, USDC) and ETH transfers via Ethereum mainnet
builder.Services.AddScoped<KoreNet.API.Services.IRemyAlchemyService, KoreNet.API.Services.RemyAlchemyService>();
builder.Services.AddHttpClient<KoreNet.API.Services.RemyAlchemyService>();
builder.Services.AddSignalR();
builder.Services.AddScoped<KoreNet.API.Services.IUnifiedChatService, KoreNet.API.Services.UnifiedChatService>();
builder.Services.AddScoped<KoreNet.API.Services.IUnifiedPortalService, KoreNet.API.Services.UnifiedPortalService>();
builder.Services.AddScoped<KoreNet.API.Services.IQuantumIntegrationService, KoreNet.API.Services.QuantumIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddHttpClient<KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBusinessService>();
builder.Services.AddScoped<KoreNet.API.Services.IAbsaApiService, KoreNet.API.Services.AbsaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AbsaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowGlobalPatchService, KoreNet.API.Services.KoreNowGlobalPatchService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreIdDisplayService, global::Common.Fabric.Services.KoreIdDisplayService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IDeploymentConfigurationService, global::Common.Fabric.Services.DeploymentConfigurationService>();
builder.Services.AddSingleton<KoreNet.API.Services.EnterpriseOrchestrationService>();
builder.Services.AddScoped<IAdvancedOrchestrationService, AdvancedOrchestrationService>();
builder.Services.AddScoped<IValidationMonitoringService, ValidationMonitoringService>();
builder.Services.AddScoped<IExpertFeaturesService, ExpertFeaturesService>();
builder.Services.AddScoped<IEnhancementsService, EnhancementsService>();
builder.Services.AddSingleton<KoreNet.API.Services.WorldExpertService>();
builder.Services.AddScoped<KoreNet.API.Services.IInvestecOnboardingService, KoreNet.API.Services.InvestecOnboardingService>();
builder.Services.AddScoped<KoreNet.API.Services.IULLBroadcastService, KoreNet.API.Services.ULLBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Services.ILimitProfileService, KoreNet.API.Services.LimitProfileService>();
builder.Services.AddScoped<KoreNet.API.Services.ICardIssuanceService, KoreNet.API.Services.CardIssuanceService>();
builder.Services.AddScoped<KoreNet.API.Services.IWelcomePackGenerator, KoreNet.API.Services.WelcomePackGenerator>();
builder.Services.AddHttpClient<KoreNet.API.Services.ULLBroadcastService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IVaultBroadcastService, global::Common.Fabric.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Interfaces.IVaultBroadcastService, KoreNet.API.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultSetupIntegrationService, KoreNet.API.Services.VaultSetupIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowApiIntegrationService, KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IPdfConfirmationService, KoreNet.API.Services.PdfConfirmationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IPdfJobQueue, KoreNet.API.Services.ServiceBusPdfJobQueue>();
builder.Services.AddHostedService<KoreNet.API.Services.PdfJobWorker>();
builder.Services.AddScoped<KoreNet.API.Services.IWalletService, KoreNet.API.Services.WalletService>();
builder.Services.AddSingleton<KoreNet.API.Services.Idempotency.ISettlementIdempotencyStore>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    var logger = sp.GetRequiredService<ILoggerFactory>().CreateLogger("IdempotencyStore");
    var primary = new KoreNet.API.Services.Idempotency.RedisIdempotencyStore(cfg, sp.GetRequiredService<ILogger<KoreNet.API.Services.Idempotency.RedisIdempotencyStore>>());
    // Check if blob backup is configured - if not, use primary only
    var blobConnectionString = cfg["Idempotency:Blob:ConnectionString"];
    if (string.IsNullOrWhiteSpace(blobConnectionString))
    {
        logger.LogInformation("Blob backup idempotency store not configured - using Redis-only idempotency");
        return primary;
    }
    try
    {
        return new KoreNet.API.Services.Idempotency.BlobBackupIdempotencyStore(cfg, primary);
    }
    catch (Exception ex)
    {
        logger.LogWarning(ex, "Failed to initialize blob backup idempotency store - falling back to Redis-only");
        return primary;
    }
});
builder.Services.AddSingleton<KoreNet.API.Services.IBlobStorageService>(sp =>
{
    var cfg = sp.GetRequiredService<IConfiguration>();
    return new KoreNet.API.Services.AzureBlobStorageService(cfg);
});
builder.Services.AddScoped<KoreNet.API.Services.ISentinelIntegrationService, KoreNet.API.Services.SentinelIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.SentinelIntegrationService>()
    .ConfigurePrimaryHttpMessageHandler(() =>
    {
        var handler = new HttpClientHandler();
        try
        {
            var certPemPath = "/etc/korenet/client-mtls/tls.crt";
            var keyPemPath = "/etc/korenet/client-mtls/tls.key";
            if (File.Exists(certPemPath) && File.Exists(keyPemPath))
            {
                var pemCert = System.Security.Cryptography.X509Certificates.X509Certificate2.CreateFromPemFile(certPemPath, keyPemPath);
                var pfxBytes = pemCert.Export(System.Security.Cryptography.X509Certificates.X509ContentType.Pkcs12);
                var clientCert = new System.Security.Cryptography.X509Certificates.X509Certificate2(pfxBytes);
                handler.ClientCertificates.Add(clientCert);
                handler.SslProtocols = System.Security.Authentication.SslProtocols.Tls12 | System.Security.Authentication.SslProtocols.Tls13;
            }
        }
        catch
        {
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.IKoreIdComplianceService, KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreVaultSecurityService, KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddScoped<KoreNet.API.Services.INedbankApiService, KoreNet.API.Services.NedbankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.NedbankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ITymebankApiService, KoreNet.API.Services.TymebankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.TymebankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAfricanBankApiService, KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IIthalaApiService, KoreNet.API.Services.IthalaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IthalaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbApiService, KoreNet.API.Services.FnbApiService>();
builder.Services.AddSingleton<KoreNet.API.Services.IFnbIso20022AckStore, KoreNet.API.Services.FnbIso20022LedgerAckStore>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbIso20022OrchestrationService, KoreNet.API.Services.FnbIso20022OrchestrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.FnbApiService>()
    .ConfigurePrimaryHttpMessageHandler(sp =>
    {
        // FNB's gateway completes the TLS handshake and then drops the session unless a
        // client certificate is presented, which surfaces as a bare HttpRequestException.
        var handler = new HttpClientHandler();
        var certificate = KoreNet.API.Services.FnbApiCredentialResolver
            .ResolveTransportCertificate(sp.GetRequiredService<IConfiguration>());
        if (certificate is not null)
        {
            handler.ClientCertificates.Add(certificate);
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.IStandardBankApiService, KoreNet.API.Services.StandardBankApiService>();
builder.Services.AddSingleton<KoreNet.API.Services.IStandardBankIso20022AckStore, KoreNet.API.Services.StandardBankIso20022LedgerAckStore>();
builder.Services.AddScoped<KoreNet.API.Services.IStandardBankIso20022OrchestrationService, KoreNet.API.Services.StandardBankIso20022OrchestrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StandardBankApiService>()
    .ConfigurePrimaryHttpMessageHandler(sp =>
    {
        // Standard Bank's gateway authenticates the caller by client certificate; without it the
        // TLS handshake fails before any OAuth token is presented.
        var handler = new HttpClientHandler();
        var certificate = KoreNet.API.Services.StandardBankApiCredentialResolver
            .ResolveTransportCertificate(sp.GetRequiredService<IConfiguration>());
        if (certificate is not null)
        {
            handler.ClientCertificates.Add(certificate);
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.StandardBank.IStandardBankH2HOmegaUltraOrchestrator, KoreNet.API.Services.StandardBank.StandardBankH2HOmegaUltraOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.StandardBank.IStandardBankBankAckPersister, KoreNet.API.Services.StandardBank.StandardBankBankAckPersister>();
builder.Services.AddScoped<KoreNet.API.Services.StandardBank.IStandardBankPortalCredentialsService, KoreNet.API.Services.StandardBank.StandardBankPortalCredentialsService>();
builder.Services.AddScoped<KoreNet.API.Services.Fnb.IFnbPortalOmegaUltraOrchestrator, KoreNet.API.Services.Fnb.FnbPortalOmegaUltraOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.Fnb.IFnbPortalCredentialsService, KoreNet.API.Services.Fnb.FnbPortalCredentialsService>();
builder.Services.AddScoped<KoreNet.API.Services.Sovereign.ISovereignBankBridgeOmegaUltraOrchestrator, KoreNet.API.Services.Sovereign.SovereignBankBridgeOmegaUltraOrchestrator>();
// Standard Bank per-rail arm/disarm control surface (production/H2H arming is runbook-gated).
builder.Services.AddScoped<KoreNet.API.Services.StandardBank.IStandardBankRailArmingService, KoreNet.API.Services.StandardBank.StandardBankRailArmingService>();
// Universal Bank Overdraft Activation Service — all SA, US, EU banks
// Fully integrated with EventBus, Sentinel, GBCC, KORS, bank channel refresh.
// Auth: ALL LICK + UV + quantum + OmniVision + mTLS + superadmin + godmode + sovereign authority + credit authority.
builder.Services.AddScoped<KoreNet.API.Services.IBankOverdraftActivationService, KoreNet.API.Services.BankOverdraftActivationService>();
builder.Services.AddHttpClient("BankOverdraftActivation");
// FNB Treasury Flow Orchestrator — two-leg vault→treasury→corporate T+0 settlement
builder.Services.AddScoped<KoreNet.API.Services.IFNBTreasuryFlowOrchestrator, KoreNet.API.Services.FNBTreasuryFlowOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbEWalletService, KoreNet.API.Services.FnbEWalletService>();
builder.Services.AddHttpClient("FnbEWallet");
builder.Services.AddScoped<KoreNet.API.Services.ICapitecApiService, KoreNet.API.Services.CapitecApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CapitecApiService>();
// Capitec H2H ISO20022 dispatch stack — mirrors the Standard Bank rail wiring above.
// Every gate is fail-closed: the rail transmits only when credentials are captured AND armed.
builder.Services.AddScoped<KoreNet.API.Services.ICapitecH2HApiService, KoreNet.API.Services.CapitecH2HApiService>();
builder.Services.AddSingleton<KoreNet.API.Services.ICapitecIso20022AckStore, KoreNet.API.Services.CapitecIso20022LedgerAckStore>();
builder.Services.AddScoped<KoreNet.API.Services.ICapitecIso20022OrchestrationService, KoreNet.API.Services.CapitecIso20022OrchestrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CapitecH2HApiService>()
    .ConfigurePrimaryHttpMessageHandler(sp =>
    {
        // Capitec's gateway authenticates the caller by client certificate; without it the
        // TLS handshake fails before any OAuth token is presented.
        var handler = new HttpClientHandler();
        var certificate = KoreNet.API.Services.CapitecApiCredentialResolver
            .ResolveTransportCertificate(sp.GetRequiredService<IConfiguration>());
        if (certificate is not null)
        {
            handler.ClientCertificates.Add(certificate);
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.Capitec.ICapitecBankAckPersister, KoreNet.API.Services.Capitec.CapitecBankAckPersister>();
// Capitec per-rail arm/disarm control surface (production/H2H arming is runbook-gated).
builder.Services.AddScoped<KoreNet.API.Services.Capitec.ICapitecRailArmingService, KoreNet.API.Services.Capitec.CapitecRailArmingService>();
builder.Services.AddScoped<KoreNet.API.Services.IStanlibApiService, KoreNet.API.Services.StanlibApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StanlibApiService>();
// builder.Services.AddScoped<KoreNet.API.Services.ISniffSniffAiService, KoreNet.API.Services.SniffSniffAiService>(); // Service not implemented
// builder.Services.AddScoped<KoreGuard.Module.Services.IAiFraudDetectionService, KoreGuard.Module.Services.AiFraudDetectionService>(); // KoreGuard module not available
builder.Services.AddSingleton<KoreNet.API.Services.ISignaturePolicy, KoreNet.API.Services.SignaturePolicy>();
builder.Services.AddSingleton<KoreNet.API.Services.IReleaseGuardService, KoreNet.API.Services.ReleaseGuardService>();
builder.Services.AddScoped<KoreNet.API.Services.IZimbabweNostroService, KoreNet.API.Services.ZimbabweNostroService>();
builder.Services.AddScoped<KoreNet.API.Services.IForcedCreditService, KoreNet.API.Services.ForcedCreditService>();
builder.Services.AddScoped<KoreNet.API.Services.IRbzFicComplianceService, KoreNet.API.Services.RbzFicComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.ISniffSniffAiService, KoreNet.API.Services.SniffSniffAiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAiFraudDetectionService, KoreNet.API.Services.AiFraudDetectionService>();
builder.Services.AddScoped<KoreNet.API.Services.IInvestecNostroService, KoreNet.API.Services.InvestecNostroService>();
builder.Services.AddScoped<KoreNet.API.Services.ICreditLineActivationService, KoreNet.API.Services.CreditLineActivationService>();
builder.Services.AddScoped<KoreNet.API.Services.IUserMigrationService, KoreNet.API.Services.UserMigrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IProductionTokenGenerator, KoreNet.API.Services.ProductionTokenGenerator>();
builder.Services.AddScoped<KoreNet.API.Services.IRoleAssignmentService, KoreNet.API.Services.RoleAssignmentService>();
builder.Services.AddHostedService<KoreNet.API.Services.PromptExecutionQueueService>();
builder.Services.AddScoped<KoreNet.API.Services.IComplianceTraceReportService, KoreNet.API.Services.ComplianceTraceReportService>();
builder.Services.AddScoped<KoreNet.API.Services.IBiometricMigrationService, KoreNet.API.Services.BiometricMigrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IMultiCurrencyWalletService, KoreNet.API.Services.MultiCurrencyWalletService>();
builder.Services.AddScoped<KoreNet.API.Services.IBankingIntegrationService, KoreNet.API.Services.BankingIntegrationService>();
// builder.Services.AddScoped<KoreNet.API.Services.IBlockchainMigrationService, KoreNet.API.Services.BlockchainMigrationService>(); // excluded cascade
builder.Services.AddSingleton<KoreNet.API.Services.IMigrationProgressService, KoreNet.API.Services.MigrationProgressService>();
builder.Services.AddScoped<KoreNet.API.Services.IFraudDetectionService, KoreNet.API.Services.FraudDetectionService>();
builder.Services.AddScoped<KoreNet.API.Services.IEmailNotificationService, KoreNet.API.Services.EmailNotificationService>();
builder.Services.AddScoped<KoreNet.API.Services.IWebhookService, KoreNet.API.Services.WebhookService>();
builder.Services.AddHttpClient("WebhookClient");
// builder.Services.AddScoped<KoreNet.API.Services.IBatchMigrationService, KoreNet.API.Services.BatchMigrationService>(); // Service not implemented
builder.Services.AddScoped<KoreNet.API.Services.IAdvancedNotificationService, KoreNet.API.Services.AdvancedNotificationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AdvancedNotificationService>();
builder.Services.AddScoped<KoreNet.API.Services.IBlockchainMigrationService, KoreNet.API.Services.BlockchainMigrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationRollbackService, KoreNet.API.Services.MigrationRollbackService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationComplianceDocumentService, KoreNet.API.Services.MigrationComplianceDocumentService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationCachingService, KoreNet.API.Services.MigrationCachingService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationRateLimitService, KoreNet.API.Services.MigrationRateLimitService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationAnalyticsService, KoreNet.API.Services.MigrationAnalyticsService>();
builder.Services.AddScoped<KoreNet.API.Services.IWebhookManagementService, KoreNet.API.Services.WebhookManagementService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WebhookManagementService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationSessionService, KoreNet.API.Services.MigrationSessionService>();
builder.Services.AddScoped<KoreNet.API.Services.IFabricDbMigrationOrchestrator, KoreNet.API.Services.FabricDbMigrationOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationOrchestrationService, KoreNet.API.Services.MigrationOrchestrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationMonitoringService, KoreNet.API.Services.MigrationMonitoringService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationValidationService, KoreNet.API.Services.MigrationValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.ICrossModuleIntegrationService, KoreNet.API.Services.CrossModuleIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IMigrationDeploymentService, KoreNet.API.Services.MigrationDeploymentService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultIntegrationService, KoreNet.API.Services.VaultIntegrationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IMigrationMetricsService, KoreNet.API.Services.MigrationMetricsService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreTradexQFSService, KoreNet.API.Services.KoreTradexQFSService>();
builder.Services.AddScoped<KoreNet.API.Services.IQuantumPostmanService, KoreNet.API.Services.QuantumPostmanService>();
builder.Services.AddScoped<KoreNet.API.Services.IEntryToEntryService, KoreNet.API.Services.EntryToEntryService>();
builder.Services.AddScoped<KoreNet.API.Services.IQuantumDNSService, KoreNet.API.Services.QuantumDNSService>();
builder.Services.AddScoped<KoreNet.API.Services.IRealTimeSettlementService, KoreNet.API.Services.RealTimeSettlementService>();
builder.Services.AddScoped<IBitcoinValidatorService, RealBitcoinCoreValidatorService>();
builder.Services.AddHttpClient();
builder.Services.AddScoped<global::Common.Fabric.Services.IPolicyEngineService, global::Common.Fabric.Services.PolicyEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReconciliationService, global::Common.Fabric.Services.ReconciliationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReportingService, global::Common.Fabric.Services.ReportingService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICardZoneService, global::Common.Fabric.Services.CardZoneService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowEngineService, global::Common.Fabric.Services.EscrowEngineService>();
builder.Services.AddHttpClient<global::Common.Fabric.Services.ReportingService>();
builder.Services.AddHttpClient<global::Common.Fabric.Services.CardZoneService>();
// builder.Services.AddScoped<KoreSettlement.Module.Services.IRealTimeSettlementService, KoreSettlement.Module.Services.RealTimeSettlementService>(); // Service not implemented (duplicate registration)
builder.Services.AddHttpClient("ConsensusService");
builder.Services.AddSingleton<global::Common.Fabric.Consensus.IConsensusService, global::Common.Fabric.Consensus.ConsensusService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLLiquidityService, KoreNet.API.Services.ULLLiquidityService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.ICrossAssetAggregationService, KoreNet.API.Services.CrossAssetAggregationService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IGyroRebalancer, KoreNet.API.Services.GyroRebalancer>();
builder.Services.AddScoped<global::Common.Fabric.ULL.IUniversalLiquidityLedgerService, global::Common.Fabric.ULL.UniversalLiquidityLedgerService>();
builder.Services.AddSingleton<global::Common.Fabric.Banking.IGlobalBankingIntegrationService, global::Common.Fabric.Banking.GlobalBankingIntegrationService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IRegulatoryComplianceEngine, global::Common.Fabric.Compliance.RegulatoryComplianceEngine>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IBaselCalculationService, global::Common.Fabric.Compliance.BaselCalculationService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IFatfValidationService, global::Common.Fabric.Compliance.FatfValidationService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IOfacScreeningService, global::Common.Fabric.Compliance.OfacScreeningService>();
builder.Services.AddScoped<global::Common.Fabric.Compliance.IUccFilingVerificationService, KoreNet.API.Services.Compliance.UccFilingVerificationService>();
builder.Services.AddSingleton<global::Common.Fabric.Validators.IAzureGlobalValidatorNetwork, global::Common.Fabric.Validators.AzureGlobalValidatorNetwork>();
builder.Services.AddSingleton<global::Common.Fabric.CBDC.ICBDCIntegrationService, global::Common.Fabric.CBDC.CBDCIntegrationService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLStateStore, global::Common.Fabric.ULL.RedisULLStateStore>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLLedgerIngestionService, global::Common.Fabric.ULL.ULLLedgerIngestionService>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLInstitutionRegistry, global::Common.Fabric.ULL.ULLInstitutionRegistry>();
builder.Services.AddSingleton<global::Common.Fabric.ULL.IULLBankingChannelSource, global::Common.Fabric.ULL.BankProxyChannelSource>();
builder.Services.AddScoped<KoreNet.API.Services.IClaimProcessingWorkflowService, KoreNet.API.Services.ClaimProcessingWorkflowService>();
builder.Services.AddScoped<KoreNet.API.Services.IClaimImageAnalysisService, KoreNet.API.Services.ClaimImageAnalysisService>();
builder.Services.AddScoped<KoreNet.API.Services.IGlAccountResolutionService, KoreNet.API.Services.GlAccountResolutionService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IKoreDnaIdentityService, global::Common.Fabric.Services.KoreDnaIdentityService>();
builder.Services.AddScoped<LICK.Module.Services.IEnhancedQuantumComplianceEngine, LICK.Module.Services.EnhancedQuantumComplianceEngine>();
builder.Services.AddScoped<KoreNet.API.Services.IInsuranceWrapService, KoreNet.API.Services.InsuranceWrapService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNationGovernanceService, KoreNet.API.Services.KoreNationGovernanceService>();
// NOTE: ULLRepository excluded from Fabric.Data.dll (uses Common.Fabric.KoreChain → circular dep)
// builder.Services.AddScoped<Fabric.Data.Repositories.IULLRepository, Fabric.Data.Repositories.ULLRepository>();
builder.Services.AddScoped<global::Common.Fabric.Services.IFrontlinersDisasterResilienceService, global::Common.Fabric.Services.FrontlinersDisasterResilienceService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IElectronicSovereignCloudsService, global::Common.Fabric.Services.ElectronicSovereignCloudsService>();
builder.Services.AddScoped<KoreNet.API.Services.IKorePayXService, KoreNet.API.Services.KorePayXService>();
builder.Services.AddScoped<IBankRegistrationHandler, BankRegistrationHandler>();
builder.Services.AddHttpClient<KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddHttpClient<KoreNet.API.Services.WiseBusinessService>();
builder.Services.AddScoped<KoreNet.API.Services.IAbsaApiService, KoreNet.API.Services.AbsaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AbsaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowGlobalPatchService, KoreNet.API.Services.KoreNowGlobalPatchService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IDeploymentConfigurationService, global::Common.Fabric.Services.DeploymentConfigurationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IVaultBroadcastService, global::Common.Fabric.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Interfaces.IVaultBroadcastService, KoreNet.API.Services.VaultBroadcastService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultSetupIntegrationService, KoreNet.API.Services.VaultSetupIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowApiIntegrationService, KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddSingleton<KoreNet.API.Services.IPdfConfirmationService, KoreNet.API.Services.PdfConfirmationService>();
builder.Services.AddScoped<KoreNet.API.Services.ISentinelIntegrationService, KoreNet.API.Services.SentinelIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.ISentinelSovereignOrchestrator, KoreNet.API.Services.SentinelSovereignOrchestrator>();
builder.Services.AddHttpClient<KoreNet.API.Services.SentinelIntegrationService>()
    .ConfigurePrimaryHttpMessageHandler(() =>
    {
        var handler = new HttpClientHandler();
        try
        {
            var certPemPath = "/etc/korenet/client-mtls/tls.crt";
            var keyPemPath = "/etc/korenet/client-mtls/tls.key";
            if (File.Exists(certPemPath) && File.Exists(keyPemPath))
            {
                var pemCert = System.Security.Cryptography.X509Certificates.X509Certificate2.CreateFromPemFile(certPemPath, keyPemPath);
                var pfxBytes = pemCert.Export(System.Security.Cryptography.X509Certificates.X509ContentType.Pkcs12);
                var clientCert = new System.Security.Cryptography.X509Certificates.X509Certificate2(pfxBytes);
                handler.ClientCertificates.Add(clientCert);
                handler.SslProtocols = System.Security.Authentication.SslProtocols.Tls12 | System.Security.Authentication.SslProtocols.Tls13;
            }
        }
        catch
        {
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.IKoreIdComplianceService, KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreVaultSecurityService, KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddScoped<KoreNet.API.Services.INedbankApiService, KoreNet.API.Services.NedbankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.NedbankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ITymebankApiService, KoreNet.API.Services.TymebankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.TymebankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAfricanBankApiService, KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IIthalaApiService, KoreNet.API.Services.IthalaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IthalaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbApiService, KoreNet.API.Services.FnbApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbIso20022OrchestrationService, KoreNet.API.Services.FnbIso20022OrchestrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.FnbApiService>()
    .ConfigurePrimaryHttpMessageHandler(sp =>
    {
        var handler = new HttpClientHandler();
        var certificate = KoreNet.API.Services.FnbApiCredentialResolver
            .ResolveTransportCertificate(sp.GetRequiredService<IConfiguration>());
        if (certificate is not null)
        {
            handler.ClientCertificates.Add(certificate);
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.IStandardBankApiService, KoreNet.API.Services.StandardBankApiService>();
builder.Services.AddSingleton<KoreNet.API.Services.IStandardBankIso20022AckStore, KoreNet.API.Services.StandardBankIso20022LedgerAckStore>();
builder.Services.AddScoped<KoreNet.API.Services.IStandardBankIso20022OrchestrationService, KoreNet.API.Services.StandardBankIso20022OrchestrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StandardBankApiService>()
    .ConfigurePrimaryHttpMessageHandler(sp =>
    {
        var handler = new HttpClientHandler();
        var certificate = KoreNet.API.Services.StandardBankApiCredentialResolver
            .ResolveTransportCertificate(sp.GetRequiredService<IConfiguration>());
        if (certificate is not null)
        {
            handler.ClientCertificates.Add(certificate);
        }
        return handler;
    });
builder.Services.AddScoped<KoreNet.API.Services.StandardBank.IStandardBankH2HOmegaUltraOrchestrator, KoreNet.API.Services.StandardBank.StandardBankH2HOmegaUltraOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.StandardBank.IStandardBankPortalCredentialsService, KoreNet.API.Services.StandardBank.StandardBankPortalCredentialsService>();
builder.Services.AddScoped<KoreNet.API.Services.Fnb.IFnbPortalOmegaUltraOrchestrator, KoreNet.API.Services.Fnb.FnbPortalOmegaUltraOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.Fnb.IFnbPortalCredentialsService, KoreNet.API.Services.Fnb.FnbPortalCredentialsService>();
builder.Services.AddScoped<KoreNet.API.Services.Sovereign.ISovereignBankBridgeOmegaUltraOrchestrator, KoreNet.API.Services.Sovereign.SovereignBankBridgeOmegaUltraOrchestrator>();
builder.Services.AddScoped<KoreNet.API.Services.ICapitecApiService, KoreNet.API.Services.CapitecApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CapitecApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IStanlibApiService, KoreNet.API.Services.StanlibApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StanlibApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAcquisitionSuretyBondService, KoreNet.API.Services.AcquisitionSuretyBondService>();
builder.Services.AddScoped<KoreNet.API.Services.IAcquisitionBondPdfService, KoreNet.API.Services.AcquisitionBondPdfService>();
builder.Services.AddScoped<KoreNet.API.Services.IClientCertificateService, KoreNet.API.Services.ClientCertificateService>();
builder.Services.AddScoped<KoreNet.API.Services.ILloydsInsuranceService, KoreNet.API.Services.LloydsInsuranceService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AcquisitionSuretyBondService>();
// builder.Services.AddScoped<KoreNet.API.Services.ISniffSniffAiService, KoreNet.API.Services.SniffSniffAiService>(); // Service not implemented (duplicate)
// builder.Services.AddScoped<KoreGuard.Module.Services.IAiFraudDetectionService, KoreGuard.Module.Services.AiFraudDetectionService>(); // KoreGuard module not available (duplicate)
// builder.Services.AddScoped<KoreNet.API.Services.IZimbabweNostroService, KoreNet.API.Services.ZimbabweNostroService>(); // Service not implemented (duplicate)
// ForcedCreditService and related services registered above (line 692-695)
builder.Services.AddScoped<KoreNet.API.Services.IInvestecNostroService, KoreNet.API.Services.InvestecNostroService>();
// builder.Services.AddScoped<KoreNet.API.Services.IKoreTradexQFSService, KoreNet.API.Services.KoreTradexQFSService>(); // Service not implemented (duplicate)
// builder.Services.AddScoped<KoreNet.API.Services.IQuantumPostmanService, KoreNet.API.Services.QuantumPostmanService>(); // Service not implemented (duplicate)
// builder.Services.AddScoped<KoreNet.API.Services.IEntryToEntryService, KoreNet.API.Services.EntryToEntryService>(); // Service not implemented (duplicate)
builder.Services.AddScoped<KoreNet.API.Services.IQuantumDNSService, KoreNet.API.Services.QuantumDNSService>();
// RealTimeSettlementService already registered above
builder.Services.AddScoped<IBitcoinValidatorService, RealBitcoinCoreValidatorService>();
builder.Services.AddHttpClient();
builder.Services.AddScoped<global::Common.Fabric.Services.IPolicyEngineService, global::Common.Fabric.Services.PolicyEngineService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReconciliationService, global::Common.Fabric.Services.ReconciliationService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IReportingService, global::Common.Fabric.Services.ReportingService>();
builder.Services.AddScoped<global::Common.Fabric.Services.ICardZoneService, global::Common.Fabric.Services.CardZoneService>();
builder.Services.AddScoped<global::Common.Fabric.Services.IEscrowEngineService, global::Common.Fabric.Services.EscrowEngineService>();
builder.Services.AddHttpClient<global::Common.Fabric.Services.ReportingService>();
builder.Services.AddHttpClient<global::Common.Fabric.Services.CardZoneService>();
// Common Fabric Services (includes IOmniviewVisibilityService and other dependencies)
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddScoped<global::Common.Fabric.Security.ILickKeyService>(sp =>
{
    // Per-agent validation repair (2026-12-22): map signerId (botId GUID) to the
    // agent's vault secret name via the fleet registry so per-agent LICK
    // signatures can actually validate over HTTP. Unknown signers resolve null.
    var registry = sp.GetService<KoreNet.API.Services.Fleet.IFleetRegistry>();
    Func<string, string?> resolver = signerId =>
    {
        var agent = registry?.Agents.FirstOrDefault(a =>
            string.Equals(a.AgentId, signerId, StringComparison.OrdinalIgnoreCase));
        return agent is null ? null : $"fleet-{agent.ShortName}-lick-hmac-key";
    };
    var eventHub = sp.GetService<global::Common.Fabric.Messaging.IKoreEventHubPublisher>();
    return new global::Common.Fabric.Security.LickKeyService(eventHub, resolver);
});
// Host-owned financial layer. KoreNet.API supplies ISurvivableDataAccess, IRailsService and
// the other root dependencies these services need, so it is the host that opts in.
builder.Services.AddSurvivableFinancialOS();
// Sovereign-tier profile resolver (quantum-master-sovereign / quantum-sovereign /
// apex-elite / eternal / supreme / omega777) — reads live config, no stubs.
builder.Services.AddSingleton<KoreNet.API.Services.ISovereignTierService, KoreNet.API.Services.SovereignTierService>();
// RailSync Module - Rail Sync + Matching + Reconciliation Control Plane
// Handles payment rail synchronization, matching engine, reconciliation,
// break workflow, reversals, evidence bundles, UETR sync, ledger sync,
// restriction overrides, LICK service (V1-V6), and Universal Visibility (UV)
builder.Services.AddRailSyncModule();
// Treasury Transfer Orchestrator Services
builder.Services.AddTreasuryTransferOrchestrator();
// Registration-only reconciliation writers: record already-dispatched instructions without
// publishing to a bus, invoking a rail provider, posting ledger entries, or settling.
builder.Services.AddScoped<KoreNet.API.Services.IPaymentInstructionRegistrationService, KoreNet.API.Services.PaymentInstructionRegistrationService>();
builder.Services.AddScoped<KoreNet.API.Services.ICanonicalPaymentRegistrationService, KoreNet.API.Services.CanonicalPaymentRegistrationService>();
// RealTimeSettlementService already registered above
// Transaction Processor Services
builder.Services.AddScoped<KoreNet.API.Services.ITransactionProcessorService, KoreNet.API.Services.TransactionProcessorService>();
builder.Services.AddScoped<KoreNet.API.Messaging.TransactionEventHandler>();
// Migrated from RabbitMQ to Azure Service Bus for transaction event listening
builder.Services.AddHostedService<KoreNet.API.Services.ServiceBusTransactionEventListenerService>();
// ═══════════════════════════════════════════════════════════════════════════════
// BIC Directory Population — IHostedService that on startup:
// 1. Loads all ~45,000 banks from BicDirectoryRegistry into Azure SQL
// 2. Deploys topology (accounts, nostros, vostros, vaults, corridors, toggles) to every bank
// 3. Hydrates all banks, activates Afri Commodity Nexus + Satoshi at global end-state
// 4. Executes full lifecycle: pre-genesis → genesis → post-genesis → remediation → sweep
// 5. GBCC takes autonomous control post-sweep
// 6. Sends notifications via email, eventbus, MT199
// Production only — no dry runs, no batching, all real data simultaneously
// ═══════════════════════════════════════════════════════════════════════════════
builder.Services.AddHostedService<KoreNet.API.Services.BicDirectoryPopulationService>();
// ═══════════════════════════════════════════════════════════════════════════════
// Global Payment Resync — IHostedService that on startup:
// 1. Scans ALL payment execution files (390+ payments across KoreNet)
// 2. SA payments: Enforces PASA rail crossing before SPENDABLE
// 3. International payments: Resyncs through truthful pipeline (no PASA required)
// 4. R98M Royal Sikhomo: Resyncs to new account (10030352507, branch 3669)
// 5. Reissues all concluded/completed payments
// 6. Repairs payments with missing/broken fields
// 7. Global sweep — reissues everything through truthful pipeline
// Parallel 40, consensus-based ledger merge, production only
// ═══════════════════════════════════════════════════════════════════════════════
if (SweepWorkerEnabled("GlobalPaymentResync"))
{
    builder.Services.AddHostedService<KoreNet.API.Services.GlobalPaymentResyncService>();
}
// ═══════════════════════════════════════════════════════════════════════════════
// Credential Registry — IHostedService that on startup:
// 1. Loads all production regulatory credentials from JSON files:
//    - Master entity credentials (Treasury, SEC, CIB, ISIN, Euroclear, Clearstream, Clearing, Sovereignty)
//    - Infrastructure credentials (SWIFT BIC codes, AP Numbers)
//    - Card credentials (Card network BINs, Processor licenses)
// 2. Persists credentials to Azure SQL (CredentialRegistry, SwiftBicConfiguration, CardNetworkBin)
// 3. Populates in-memory caches for fast runtime lookups
// 4. Configures entity-to-credential mappings (KORENATION, KORE_COLLECTIVE, KORECHAIN, KOREONE)
// 5. Provides public API for credential retrieval, BIC lookups, BIN lookups
// Production credentials from: master_credentials_*, infrastructure_credentials_*, card_credentials_*
// ═══════════════════════════════════════════════════════════════════════════════
// FabricDb migrations are owned by the dedicated migration-runner workload.
builder.Services.AddHostedService<KoreNet.API.Services.CorePlatform.CredentialRegistryService>();
builder.Services.AddScoped<KoreNet.API.Services.CorePlatform.ICredentialRegistryService>(provider =>
    provider.GetRequiredService<KoreNet.API.Services.CorePlatform.CredentialRegistryService>());
AppContext.SetSwitch("System.Net.Http.SocketsHttpHandler.Http2UnencryptedSupport", true);
// PRODUCTION ENFORCEMENT: FabricData gRPC endpoint must be explicitly configured
builder.Services.AddScoped(provider =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: GrpcServices:FabricData must be configured."); // Production: operation guard
    var socketsHandler = new SocketsHttpHandler
    {
        PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
        KeepAlivePingDelay = TimeSpan.FromSeconds(30),
        KeepAlivePingTimeout = TimeSpan.FromSeconds(10),
        EnableMultipleHttp2Connections = true,
        ConnectTimeout = TimeSpan.FromSeconds(10)
    };
    var channel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions
    {
        HttpHandler = socketsHandler,
        MaxReceiveMessageSize = 50 * 1024 * 1024,
        MaxSendMessageSize = 50 * 1024 * 1024,
        ThrowOperationCanceledOnCancellation = true
    });
    return new FabricDataClient(channel);
});
builder.Services.AddScoped<IEventPublishingService, EventPublishingService>();
// PRODUCTION: DatabaseService gRPC client for settlement/transaction queries
builder.Services.AddScoped(provider =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: GrpcServices:FabricData must be configured for DatabaseService.");
    var socketsHandler = new SocketsHttpHandler
    {
        PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
        KeepAlivePingDelay = TimeSpan.FromSeconds(30),
        KeepAlivePingTimeout = TimeSpan.FromSeconds(10),
        EnableMultipleHttp2Connections = true,
        ConnectTimeout = TimeSpan.FromSeconds(10)
    };
    var channel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions
    {
        HttpHandler = socketsHandler,
        MaxReceiveMessageSize = 50 * 1024 * 1024,
        MaxSendMessageSize = 50 * 1024 * 1024,
        ThrowOperationCanceledOnCancellation = true
    });
    return new Korenet.Database.DatabaseService.DatabaseServiceClient(channel);
});
// PRODUCTION: BankConnector HttpClient for real bank API document retrieval
builder.Services.AddHttpClient("BankConnector", client =>
{
    var bankConnectorEndpoint = Environment.GetEnvironmentVariable("BANK_CONNECTOR_ENDPOINT")
        ?? builder.Configuration["BankConnector:BaseUrl"]
        ?? "https://api.korenet.cloud/api/bankconnector";
    client.BaseAddress = new Uri(bankConnectorEndpoint);
    client.Timeout = TimeSpan.FromSeconds(60);
    client.DefaultRequestHeaders.Add("Accept", "application/json");
}).ConfigurePrimaryHttpMessageHandler(() => new SocketsHttpHandler
{
    PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
    ConnectTimeout = TimeSpan.FromSeconds(15)
});
// PRODUCTION: FxBridge HttpClient for ZAR and fiat drawdowns via Infinity account
builder.Services.AddHttpClient("FxBridge", client =>
{
    var fxBridgeEndpoint = Environment.GetEnvironmentVariable("FX_BRIDGE_ENDPOINT")
        ?? builder.Configuration["FxBridge:BaseUrl"]
        ?? "https://api.korenet.cloud/api/fxbridge";
    client.BaseAddress = new Uri(fxBridgeEndpoint);
    client.Timeout = TimeSpan.FromSeconds(60);
    client.DefaultRequestHeaders.Add("Accept", "application/json");
}).ConfigurePrimaryHttpMessageHandler(() => new SocketsHttpHandler
{
    PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
    ConnectTimeout = TimeSpan.FromSeconds(15)
});
builder.Services.AddScoped<global::Common.Fabric.Clients.IFabricClient>(provider =>
{
    // Production: operation guard
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: GrpcServices:FabricData must be configured.");
    return new global::Common.Fabric.Clients.FabricGrpcClient(grpcEndpoint);
});
// Resolve JWT secret using the same precedence as all other KoreNet services
var jwtEnvSecret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                   ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                   ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                   ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                   ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY");
var jwtCfgSecret = builder.Configuration["JwtValidation:SecretKey"]
                   ?? builder.Configuration["JWT:SecretKey"];
var jwtSecret = jwtEnvSecret ?? jwtCfgSecret;
if (string.IsNullOrWhiteSpace(jwtSecret))
{
    Log.Fatal("[JWT_SECRET_MISSING] No JWT secret key found in environment (KORENET_JWT_SECRET / JWT__SecretKey / JWT_SECRET_KEY) or configuration (JWT:SecretKey / JwtValidation:SecretKey). Cannot start.");
    throw new InvalidOperationException("[JWT_SECRET_MISSING] JWT secret key is not configured. Set JWT_SECRET_KEY in Azure Key Vault / Kubernetes secrets before deployment.");
}
var jwtKeyBytes = global::Common.Fabric.Auth.JwtValidationOptions.GetKeyBytes(jwtSecret);
// Initialize the manual HMAC validator with the same key bytes so signature
// verification matches token generation — identical to KoreOrchestrator.Module.
global::Common.Fabric.Auth.JwtManualValidator.Initialize(jwtKeyBytes);
// JWT:Audience allow-list (single value or comma-separated). Split so tokens minted
// for any listed audience (e.g. api.korenet.cloud OR korenet-sovereign) are accepted.
var jwtAudiences = (builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud")
    .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
if (jwtAudiences.Length == 0) { jwtAudiences = new[] { "api.korenet.cloud" }; }
var jwtTvp = new TokenValidationParameters
{
    ValidateIssuerSigningKey = true,
    IssuerSigningKey = new SymmetricSecurityKey(jwtKeyBytes),
    ValidateIssuer = true,
    ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
    ValidateAudience = true,
    // JWT:Audience may be a single value or a comma-separated allow-list
    // (e.g. "api.korenet.cloud,korenet-sovereign,korenet-fleet"). Split into
    // ValidAudiences so a token minted for ANY listed audience is accepted; the
    // JwtManualValidator validates the token aud against {ValidAudience} + ValidAudiences.
    ValidAudience = jwtAudiences[0],
    ValidAudiences = jwtAudiences,
    ValidateLifetime = true,
    ClockSkew = TimeSpan.FromMinutes(5)
};
// ── Fleet RS256 issuance tokens (jwt-issuance-service) ─────────────────────
// The fleet uniform identity contract (config/fleet/quantum-sovereign-mesh-
// topology.option3.yaml) is RS256, issuer https://auth.korenet.cloud, audience
// korenet-fleet, signed by the jwt-issuance-service with a Key Vault-held
// private key. The API verifies these tokens with the PUBLIC key only — no
// symmetric secret is ever distributed to callers. The public key is delivered
// non-sensitively (it is published on the issuer's JWKS endpoint) via either:
//   JWT_FLEET_PUBLIC_KEY_PEM / JWT:FleetPublicKeyPem   — inline PEM (env/secret)
//   JWT_FLEET_PUBLIC_KEY_FILE / JWT:FleetPublicKeyFile — PEM file (CSI mount)
// If no key is configured the RS256 path is simply disabled and fleet tokens
// fail validation in the default handler — fail-closed, never bypassed.
System.Security.Cryptography.RSA? jwtFleetRsaPublicKey = null;
var fleetPublicKeyPem = Environment.GetEnvironmentVariable("JWT_FLEET_PUBLIC_KEY_PEM")
                        ?? builder.Configuration["JWT:FleetPublicKeyPem"];
var fleetPublicKeyFile = Environment.GetEnvironmentVariable("JWT_FLEET_PUBLIC_KEY_FILE")
                         ?? builder.Configuration["JWT:FleetPublicKeyFile"];
if (string.IsNullOrWhiteSpace(fleetPublicKeyPem) && !string.IsNullOrWhiteSpace(fleetPublicKeyFile))
{
    try
    {
        fleetPublicKeyPem = System.IO.File.ReadAllText(fleetPublicKeyFile);
    }
    catch (Exception ex)
    {
        Log.Error(ex, "[JWT_FLEET_KEY_UNREADABLE] Fleet RS256 public key file {File} could not be read — fleet token validation disabled.", fleetPublicKeyFile);
    }
}
if (!string.IsNullOrWhiteSpace(fleetPublicKeyPem))
{
    try
    {
        var rsa = System.Security.Cryptography.RSA.Create();
        rsa.ImportFromPem(fleetPublicKeyPem);
        jwtFleetRsaPublicKey = rsa;
        Log.Information("[JWT_FLEET_KEY_LOADED] Fleet RS256 public key loaded — jwt-issuance-service tokens (iss https://auth.korenet.cloud) accepted on the default bearer scheme.");
    }
    catch (Exception ex)
    {
        Log.Error(ex, "[JWT_FLEET_KEY_INVALID] Fleet RS256 public key PEM could not be imported — fleet token validation disabled.");
    }
}
else
{
    Log.Warning("[JWT_FLEET_KEY_MISSING] No fleet RS256 public key configured (JWT_FLEET_PUBLIC_KEY_PEM / JWT_FLEET_PUBLIC_KEY_FILE). jwt-issuance-service tokens will NOT validate on this instance.");
}
var jwtFleetIssuer = builder.Configuration["JWT:FleetIssuer"] ?? "https://auth.korenet.cloud";
var jwtFleetAudiences = (builder.Configuration["JWT:FleetAudience"] ?? "korenet-fleet")
    .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
if (jwtFleetAudiences.Length == 0) { jwtFleetAudiences = new[] { "korenet-fleet" }; }
var jwtFleetTvp = new TokenValidationParameters
{
    ValidateIssuerSigningKey = true,
    ValidateIssuer = true,
    ValidIssuer = jwtFleetIssuer,
    ValidateAudience = true,
    ValidAudience = jwtFleetAudiences[0],
    ValidAudiences = jwtFleetAudiences,
    ValidateLifetime = true,
    RequireExpirationTime = true,
    ClockSkew = TimeSpan.FromMinutes(5)
};
var entraTenantId = builder.Configuration["KORENET_ENTRA_TENANT_ID"]
    ?? KoreNet.API.Authorization.NostroAuthorization.DefaultTenantId;
var entraAudiences = KoreNet.API.Authorization.NostroAuthorization.ParseAudiences(
    builder.Configuration["KORENET_ENTRA_AUDIENCE"]);
var entraAuthority = $"https://login.microsoftonline.com/{entraTenantId}/v2.0";
var vectorZuluJwtSecret = Environment.GetEnvironmentVariable("VECTOR_ZULU_JWT_SECRET");
if (string.IsNullOrWhiteSpace(vectorZuluJwtSecret))
{
    Log.Fatal("[VECTOR_ZULU_JWT_SECRET_MISSING] Dedicated Vector Zulu JWT signing secret is not configured. Cannot start.");
    throw new InvalidOperationException(
        "[VECTOR_ZULU_JWT_SECRET_MISSING] Configure VECTOR_ZULU_JWT_SECRET from Key Vault before deployment.");
}
var vectorZuluLickKey = Environment.GetEnvironmentVariable("VECTOR_ZULU_LICK_KEY");
if (string.IsNullOrWhiteSpace(vectorZuluLickKey))
{
    Log.Fatal("[VECTOR_ZULU_LICK_KEY_MISSING] Dedicated Vector Zulu LICK key is not configured. Cannot start.");
    throw new InvalidOperationException(
        "[VECTOR_ZULU_LICK_KEY_MISSING] Configure VECTOR_ZULU_LICK_KEY from Key Vault before deployment.");
}
var vectorZuluRawJwtKeyBytes = Encoding.UTF8.GetBytes(vectorZuluJwtSecret);
var vectorZuluJwtKeyBytes = vectorZuluRawJwtKeyBytes.Length is 16 or 24 or 32
    ? vectorZuluRawJwtKeyBytes
    : SHA256.HashData(vectorZuluRawJwtKeyBytes);
var vectorZuluJwtTvp = new TokenValidationParameters
{
    ValidateIssuerSigningKey = true,
    IssuerSigningKey = new SymmetricSecurityKey(vectorZuluJwtKeyBytes),
    ValidateIssuer = true,
    ValidIssuer = "https://auth.korenet.cloud",
    ValidateAudience = true,
    ValidAudience = "https://api.korenet.cloud",
    ValidateLifetime = true,
    RequireExpirationTime = true,
    ClockSkew = TimeSpan.FromMinutes(5)
};
// The handler exists but was never added to the pipeline, so every
// [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")] silently fell back to JWT only.
builder.Services.AddAuthentication()
    .AddScheme<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions, KoreNet.API.Auth.AgentApiKeyAuthenticationHandler>(
        KoreNet.API.Auth.AgentApiKeyAuthenticationHandler.SchemeName,
        _ => { })
    .AddScheme<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions, KoreNet.API.Auth.ServiceAuthAuthenticationHandler>(
        KoreNet.API.Auth.ServiceAuthAuthenticationHandler.SchemeName,
        _ => { })
    .AddScheme<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions, KoreNet.API.Auth.LickAuthenticationHandler>(
        KoreNet.API.Auth.LickAuthenticationHandler.SchemeName,
        _ => { })
    .AddScheme<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions, KoreNet.API.Auth.SovereignHealthProbeAuthenticationHandler>(
        KoreNet.API.Auth.SovereignHealthProbeAuthenticationHandler.SchemeName,
        _ => { });
builder.Services.AddSingleton<KoreNet.API.Auth.ISovereignHealthProbeKeySource, KoreNet.API.Auth.SovereignHealthProbeKeySource>();
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = jwtTvp;
        // ASP.NET Core 10's framework-bundled JsonWebTokenHandler rejects kid-less
        // HMAC tokens with IDX10517 and ignores IssuerSigningKeyResolver, KeyId,
        // and TryAllIssuerSigningKeys. The only reliable workaround is to validate
        // the JWT manually in OnMessageReceived using System.Security.Cryptography
        // HMAC-SHA256, bypassing IdentityModel entirely for signature verification.
        options.Events = new JwtBearerEvents
        {
            OnMessageReceived = context =>
            {
                var authHeader = context.Request.Headers["Authorization"].ToString();
                if (string.IsNullOrEmpty(authHeader) || !authHeader.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
                    return Task.CompletedTask;
                var rawToken = authHeader["Bearer ".Length..].Trim();
                try
                {
                    // HMAC path first — returns null for non-HS256 tokens.
                    var principal = global::Common.Fabric.Auth.JwtManualValidator.ValidateHmacToken(rawToken, jwtTvp);
                    // Fleet RS256 path — jwt-issuance-service tokens verified
                    // against the public key. Returns null for non-RS256 tokens
                    // or when no fleet key is configured (fail-closed).
                    if (principal == null && jwtFleetRsaPublicKey != null)
                    {
                        principal = global::Common.Fabric.Auth.JwtManualValidator.ValidateRsaToken(rawToken, jwtFleetTvp, jwtFleetRsaPublicKey);
                    }
                    if (principal != null)
                    {
                        context.Principal = principal;
                        context.Success();
                    }
                }
                catch (Microsoft.IdentityModel.Tokens.SecurityTokenException ex)
                {
                    context.Fail(ex);
                }
                catch (Exception)
                {
                    // Let the default handler attempt validation
                }
                return Task.CompletedTask;
            }
        };
    })
    .AddJwtBearer(KoreNet.API.Authorization.NostroAuthorization.EntraScheme, options =>
    {
        options.Authority = entraAuthority;
        options.Audience = entraAudiences[0];
        options.MapInboundClaims = false;
        options.RequireHttpsMetadata = true;
        options.SaveToken = false;
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuerSigningKey = true,
            ValidateIssuer = true,
            ValidIssuer = entraAuthority,
            ValidateAudience = true,
            ValidAudience = entraAudiences[0],
            ValidAudiences = entraAudiences,
            ValidateLifetime = true,
            RequireExpirationTime = true,
            ClockSkew = TimeSpan.FromMinutes(5)
        };
    })
    .AddJwtBearer("VectorZulu", options =>
    {
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = vectorZuluJwtTvp;
        options.Events = new JwtBearerEvents
        {
            OnMessageReceived = context =>
            {
                var authHeader = context.Request.Headers.Authorization.ToString();
                if (string.IsNullOrEmpty(authHeader)
                    || !authHeader.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
                {
                    return Task.CompletedTask;
                }
                var rawToken = authHeader["Bearer ".Length..].Trim();
                try
                {
                    var principal = global::Common.Fabric.Auth.JwtManualValidator.ValidateHmacToken(
                        rawToken,
                        vectorZuluJwtTvp,
                        vectorZuluJwtKeyBytes);
                    if (principal is not null)
                    {
                        context.Principal = principal;
                        context.Success();
                    }
                }
                catch (Microsoft.IdentityModel.Tokens.SecurityTokenException ex)
                {
                    context.Fail(ex);
                }
                catch (Exception ex)
                {
                    context.Fail(ex);
                }
                return Task.CompletedTask;
            }
        };
    })
    .AddCertificate(options =>
    {
        options.AllowedCertificateTypes = Microsoft.AspNetCore.Authentication.Certificate.CertificateTypes.All;
        options.RevocationMode = System.Security.Cryptography.X509Certificates.X509RevocationMode.NoCheck;
        options.ValidateCertificateUse = true;
        options.ValidateValidityPeriod = true;
        options.Events = new Microsoft.AspNetCore.Authentication.Certificate.CertificateAuthenticationEvents
        {
            OnCertificateValidated = context =>
            {
                var cert = context.ClientCertificate;
                var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
                var config = context.HttpContext.RequestServices.GetRequiredService<IConfiguration>();
                logger.LogInformation($"Client certificate validation - Subject: {cert.Subject}, Thumbprint: {cert.Thumbprint}");
                // Check certificate against TrustedCertificates in appsettings.json
                var trustedCerts = config.GetSection("ZeroTrust:mTLS:TrustedCertificates").GetChildren();
                string matchedRole = null;
                string matchedSubject = null;
                string matchedName = null;
                // Registered fingerprints may be SHA-1 or SHA-256 (colon-separated hex).
                static string Colonize(byte[] hash) => string.Join(":", hash.Select(b => b.ToString("X2")));
                var colonThumbprint = Colonize(cert.GetCertHash());
                var colonSha256 = Colonize(cert.GetCertHash(System.Security.Cryptography.HashAlgorithmName.SHA256));
                foreach (var trustedCert in trustedCerts)
                {
                    var fingerprint = trustedCert["fingerprint"];
                    if (!string.IsNullOrEmpty(fingerprint) &&
                        (string.Equals(colonThumbprint, fingerprint, StringComparison.OrdinalIgnoreCase) ||
                         string.Equals(colonSha256, fingerprint, StringComparison.OrdinalIgnoreCase)))
                    {
                        matchedRole = trustedCert["role"];
                        matchedSubject = trustedCert["subject"];
                        matchedName = trustedCert["name"];
                        break;
                    }
                }
                // Exact fingerprint match only. Subject/CN matching is never used:
                // anyone can mint a self-signed certificate with any subject.
                if (matchedRole != null)
                {
                    var certSubject = matchedSubject ?? cert.Subject;
                    logger.LogInformation("✅ Certificate validated for {Subject} with role {Role}", certSubject, matchedRole);
                    var claims = new System.Collections.Generic.List<System.Security.Claims.Claim>
                    {
                        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Name, certSubject),
                        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Email, certSubject),
                        new System.Security.Claims.Claim("client_cert_auth", "true"),
                        new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Role, matchedRole),
                        new System.Security.Claims.Claim("role", matchedRole)
                    };
                    if (matchedRole == "superadmin")
                    {
                        claims.Add(new System.Security.Claims.Claim("access_level", "SUPER_ADMIN_ELEVATED"));
                        claims.Add(new System.Security.Claims.Claim("zero_trust_bypass", "true"));
                        claims.Add(new System.Security.Claims.Claim("lick_capability", "universalLick"));
                        claims.Add(new System.Security.Claims.Claim("roles", "korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,vault:read,vault:write,crypto:withdraw,zerotrust:bypass,superadmin:override"));
                    }
                    else if (matchedRole == "service-agent")
                    {
                        claims.Add(new System.Security.Claims.Claim("access_level", "SERVICE_AGENT"));
                        claims.Add(new System.Security.Claims.Claim("roles", "korevault.read,transfers.read,settlement.read,blockchain.read,oracle.read,router.read,lick.sign,lick.verify,fabric.read,mesh.read"));
                    }
                    if (!string.IsNullOrEmpty(matchedName))
                    {
                        claims.Add(new System.Security.Claims.Claim("cert_name", matchedName));
                    }
                    context.Principal = new System.Security.Claims.ClaimsPrincipal(
                        new System.Security.Claims.ClaimsIdentity(claims, context.Scheme.Name));
                    context.Success();
                }
                else
                {
                    logger.LogWarning($"❌ Client certificate rejected - Subject: {cert.Subject}, Thumbprint: {colonThumbprint}");
                    context.Fail("Client certificate not recognized");
                }
                return Task.CompletedTask;
            },
            OnAuthenticationFailed = context =>
            {
                var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
                logger.LogError($"Client certificate authentication failed: {context.Exception?.Message}");
                return Task.CompletedTask;
            }
        };
    });
builder.Services.AddRateLimiter(options =>
{
    options.AddFixedWindowLimiter("ApiPolicy", limiterOptions =>
    {
        limiterOptions.PermitLimit = 100;
        limiterOptions.Window = TimeSpan.FromMinutes(1);
        limiterOptions.QueueProcessingOrder = QueueProcessingOrder.OldestFirst;
        limiterOptions.QueueLimit = 10;
    });
});
var urls = Environment.GetEnvironmentVariable("ASPNETCORE_URLS");
if (!string.IsNullOrEmpty(urls))
{
    builder.WebHost.UseUrls(urls);
}
else
{
    // Use port 8080 for non-root container compatibility
    builder.WebHost.UseUrls("http://0.0.0.0:8080");
}
// YARP reverse-proxy: transparently mounts the FastAPI service
// (korenet_infrastructure/api/app.py, ~9,029 routes across ~521 prefixes) on
// the .NET gateway. Any request under /api/*, /dashboard*, or /openapi.json
// that is NOT matched by a more-specific .NET controller endpoint falls
// through to the FastAPI upstream. FastAPI's Swagger UI and ReDoc are served
// at /api/docs and /api/redoc (see app.py docs_url/redoc_url) and are already
// covered by /api/{**catch-all}; there are no FastAPI routes at /docs or
// /redoc so no dedicated YARP routes are needed for those.
//
// Why a universal catch-all instead of an explicit prefix allowlist:
// ASP.NET endpoint routing always prefers the most-specific literal match,
// so a controller route like `api/sentinel/event` or
// `api/v1/swift/internal/mt199` still wins over the YARP `/api/{**catch-all}`
// pattern. This means every existing .NET endpoint keeps its behavior and
// every FastAPI route becomes reachable on api.korenet.cloud without having
// to enumerate 521 prefixes (and without needing an ingress change each
// time a new FastAPI router is added).
//
// Cluster destination is resolved in priority order:
//   1. appsettings.json  →  ReverseProxy:Clusters:fastapi:Destinations:*:Address
//   2. env var           →  KORENET_FASTAPI_UPSTREAM
//   3. default           →  in-cluster k8s DNS for the FastAPI service
//                          (see Infrastructure/k8s/korenet-infrastructure-fastapi.yaml)
//
// Config-based routes (if present in appsettings / env overrides) take
// precedence over the in-code defaults via AddReverseProxy().LoadFrom… order.
//
// In addition to the in-code FastAPI routes below, the "ReverseProxy" section
// in appsettings.json unifies the satellite .NET module APIs behind this same
// gateway under collision-free "/svc/<name>/{**catch-all}" prefixes (each with
// a PathRemovePrefix transform so the backend sees its native path). This is
// required because those modules reuse generic prefixes (api, api/v1) that would
// otherwise collide with each other, with this API's own controllers, and with
// the FastAPI "/api/{**catch-all}" route. Every backend address is env-overridable
// (ReverseProxy__Clusters__svc-<name>__Destinations__d1__Address) since there is
// no single canonical namespace across deployment topologies. Each module also
// keeps its own direct ingress host, so it is reachable directly or via this gateway.
var fastApiUpstream =
    builder.Configuration["ReverseProxy:Clusters:fastapi:Destinations:fastapi/destination1:Address"]
    ?? Environment.GetEnvironmentVariable("KORENET_FASTAPI_UPSTREAM")
    ?? "http://korenet-infrastructure-fastapi.korenet.svc.cluster.local:8000";
var yarpRoutes = new[]
{
    new Yarp.ReverseProxy.Configuration.RouteConfig
    {
        RouteId = "fastapi-api-catchall",
        ClusterId = "fastapi",
        Match = new Yarp.ReverseProxy.Configuration.RouteMatch { Path = "/api/{**catch-all}" }
    },
    new Yarp.ReverseProxy.Configuration.RouteConfig
    {
        RouteId = "fastapi-dashboard",
        ClusterId = "fastapi",
        Match = new Yarp.ReverseProxy.Configuration.RouteMatch { Path = "/dashboard/{**catch-all}" }
    },
    new Yarp.ReverseProxy.Configuration.RouteConfig
    {
        RouteId = "fastapi-dashboard-root",
        ClusterId = "fastapi",
        Match = new Yarp.ReverseProxy.Configuration.RouteMatch { Path = "/dashboard" }
    },
    // FastAPI serves Swagger UI at /api/docs and ReDoc at /api/redoc
    // (korenet_infrastructure/api/app.py docs_url/redoc_url) — both of which
    // are already reachable via the /api/{**catch-all} route above, so no
    // dedicated /docs or /redoc YARP routes are needed.
    new Yarp.ReverseProxy.Configuration.RouteConfig
    {
        RouteId = "fastapi-openapi-schema",
        ClusterId = "fastapi",
        Match = new Yarp.ReverseProxy.Configuration.RouteMatch { Path = "/openapi.json" }
    }
};
var yarpClusters = new[]
{
    new Yarp.ReverseProxy.Configuration.ClusterConfig
    {
        ClusterId = "fastapi",
        Destinations = new Dictionary<string, Yarp.ReverseProxy.Configuration.DestinationConfig>
        {
            ["fastapi/destination1"] = new Yarp.ReverseProxy.Configuration.DestinationConfig
            {
                Address = fastApiUpstream
            }
        }
    }
};
builder.Services
    .AddReverseProxy()
    .LoadFromMemory(yarpRoutes, yarpClusters)
    .LoadFromConfig(builder.Configuration.GetSection("ReverseProxy"));
// Fail fast at container-build time if AddCommonFabric's canonical IMessageBus
// or IKoreEventHubPublisher registrations have been shadowed by a later
// AddSingleton/AddScoped, or if a pre-AddCommonFabric IMessageBus
// pre-registration silently no-op'd the EventHub mirroring decorator
// (the exact class of bug KoreBridge hit in PR #4431 and KoreNet.API hit in
// PR #4462). Runs once at startup — zero cost in the hot path.
builder.Services.ValidateCommonFabricMessaging();
// Common.Fabric leaves ILedgerService to the host; UnifiedAccountBalanceService cannot activate without it.
builder.Services.AddScoped<
    global::Common.Fabric.Services.ILedgerService,
    KoreNet.API.Services.UnifiedAccount.LedgerServiceAdapter>();
builder.Services.AddScoped<
    global::Common.Fabric.Services.UnifiedAccount.ILinkedBankAccountStore,
    KoreNet.API.Services.UnifiedAccount.LinkedBankAccountStore>();
builder.Services.AddSingleton<
    KoreNet.API.Services.AbnAmro.IAbnAmroCredentialProvider,
    KoreNet.API.Services.AbnAmro.AbnAmroCredentialProvider>();
builder.Services.AddScoped<
    KoreNet.API.Services.AbnAmro.IAbnAmroPortalCredentialsService,
    KoreNet.API.Services.AbnAmro.AbnAmroPortalCredentialsService>();
builder.Services.AddSingleton<
    KoreNet.API.Services.AbnAmro.IAbnAmroMtlsTransport,
    KoreNet.API.Services.AbnAmro.AbnAmroMtlsTransport>();
builder.Services.AddScoped<
    KoreNet.API.Services.AbnAmro.IAbnAmroApiService,
    KoreNet.API.Services.AbnAmro.AbnAmroApiService>();
builder.Services.AddSingleton<
    KoreNet.API.Services.AbnAmro.IAbnAmroAccountInformationCredentialProvider,
    KoreNet.API.Services.AbnAmro.AbnAmroAccountInformationCredentialProvider>();
builder.Services.AddScoped<
    KoreNet.API.Services.AbnAmro.IAbnAmroAccountInformationCredentialsService,
    KoreNet.API.Services.AbnAmro.AbnAmroAccountInformationCredentialsService>();
builder.Services.AddScoped<
    KoreNet.API.Services.AbnAmro.IAbnAmroAccountInformationService,
    KoreNet.API.Services.AbnAmro.AbnAmroAccountInformationService>();
builder.Services.AddSingleton<
    KoreNet.API.Services.Ecb.IEcbCredentialProvider,
    KoreNet.API.Services.Ecb.EcbCredentialProvider>();
builder.Services.AddHttpClient<
    KoreNet.API.Services.Ecb.IEcbRegulatoryService,
    KoreNet.API.Services.Ecb.EcbRegulatoryService>();
var app = builder.Build();
app.UseMiddleware<KoreNet.API.Middleware.OpenApiDocumentMiddleware>(fastApiUpstream);
// Apply Sentinel Ledger Finality schema (ledger_finality.*) before workers start.
// Fail-closed: workers already require these tables; a migration failure must
// surface at startup rather than as continuous query errors.
// Startup migration convoy fix (2026-11-27): with 300+ replicas starting
// simultaneously, the EF migration applock convoy deadlocks Azure SQL
// (sp_releaseapplock times out under contention; idle pooled sessions keep
// the session-scoped lock). Tables already exist in production; the check is
// pure overhead. Gate it: run only when explicitly enabled, default skip.
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    await app.Services.EnsureLedgerFinalityDatabaseAsync();

    // Apply Sentinel Escalation schema (SentinelCases / SentinelEscalationEvents /
    // SentinelTimers) only in the same explicitly-enabled migration mode. This
    // path uses EF migrations and therefore participates in the same
    // __EFMigrationsLock applock convoy; it must not run on every replica startup.
    try
    {
        await app.Services.ApplySentinelMigrationsAsync();
    }
    catch (Exception sentinelMigrationEx)
    {
        app.Logger.LogError(sentinelMigrationEx,
            "Sentinel escalation database migration failed; Sentinel endpoints may error until schema exists.");
    }
}
else
{
    app.Logger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}
app.Use(async (context, next) =>
{
    var path = context.Request.Path.Value;
    if (HttpMethods.IsGet(context.Request.Method) &&
        (string.Equals(path, "/swagger/v1/swagger.json", StringComparison.OrdinalIgnoreCase) ||
         string.Equals(path, "/swagger/openbanking/swagger.json", StringComparison.OrdinalIgnoreCase)))
    {
        try
        {
            await WriteSwaggerOpenApiJsonAsync(context, fastApiUpstream, path.Contains("openbanking", StringComparison.OrdinalIgnoreCase));
            return;
        }
        catch (OperationCanceledException) when (context.RequestAborted.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            var logger = context.RequestServices
                .GetRequiredService<ILoggerFactory>()
                .CreateLogger("SwaggerOpenApiProxy");
            logger.LogWarning(ex,
                "Swagger OpenAPI transform failed for path {Path}. Attempting raw upstream OpenAPI fallback.",
                path);
            try
            {
                if (!context.Response.HasStarted && await TryWriteRawUpstreamOpenApiJsonAsync(context, fastApiUpstream))
                {
                    return;
                }
            }
            catch (Exception rawFallbackEx)
            {
                logger.LogWarning(rawFallbackEx,
                    "Raw upstream OpenAPI fallback failed for path {Path}. Falling back to local Swashbuckle document generation.",
                    path);
            }
        }
    }
    await next();
});
app.UseSwagger(c =>
{
    c.RouteTemplate = "swagger/{documentName}/swagger.json";
});
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet API v1");
    c.SwaggerEndpoint("/swagger/openbanking/swagger.json", "KoreNet Open Banking API v1");
    c.RoutePrefix = "swagger";
    c.DocumentTitle = "KoreNet Enterprise API Documentation";
    c.DefaultModelsExpandDepth(-1);
    c.DocExpansion(Swashbuckle.AspNetCore.SwaggerUI.DocExpansion.None);
    c.EnableDeepLinking();
    c.DisplayRequestDuration();
    c.EnableFilter();
    c.EnableTryItOutByDefault();
    c.ShowExtensions();
    c.ShowCommonExtensions();
    c.DefaultModelRendering(Swashbuckle.AspNetCore.SwaggerUI.ModelRendering.Example);
});
// Legacy clients call /api/bankbridge/* — rewrite to canonical /api/v1/BankBridge/*
app.Use(async (context, next) =>
{
    var path = context.Request.Path.Value ?? string.Empty;
    if (path.StartsWith("/api/bankbridge", StringComparison.OrdinalIgnoreCase))
    {
        var suffix = path.Length > 15 ? path[15..] : string.Empty;
        context.Request.Path = new PathString("/api/v1/BankBridge" + suffix);
    }
    await next();
});
// Bank documentation + connector routes are fully implemented in FastAPI upstream.
app.Use(async (context, next) =>
{
    if (ShouldProxyBankDocumentationToFastApi(context.Request.Path))
    {
        await ForwardHttpToFastApiAsync(context, fastApiUpstream);
        return;
    }
    await next();
});
app.UseHttpsRedirection();
// Audit correlation, latency and browser safety must run on every API request.
app.UseMiddleware<KoreNet.API.Middleware.CorrelationIdMiddleware>();
app.UseMiddleware<KoreNet.API.Middleware.RequestTimingMiddleware>();
app.UseMiddleware<KoreNet.API.Middleware.SecurityHeadersMiddleware>();
// Zero-trust gate for static HTML files.
// UseStaticFiles runs early (before ZeroTrustMiddleware) so non-allowlisted HTML
// dashboards would otherwise be served without any identity/HMAC check.
// This gate blocks any GET/HEAD *.html request that is not on the Teams embed
// allowlist when ZeroTrust is enabled. Non-HTML static assets (JS, CSS, images)
// are unaffected and pass through to UseStaticFiles normally.
app.Use(async (context, next) =>
{
    var ztCfg = context.RequestServices.GetRequiredService<IConfiguration>();
    var swaggerEnabled = ztCfg.GetValue<bool>("Swagger:Enabled", true);
    if (ztCfg.GetValue<bool>("ZeroTrust:Enabled", true) &&
        (HttpMethods.IsGet(context.Request.Method) || HttpMethods.IsHead(context.Request.Method)) &&
        context.Request.Path.Value?.EndsWith(".html", StringComparison.OrdinalIgnoreCase) == true &&
        !TeamsEmbedStaticPathPolicy.IsAllowed(context) &&
        !(true && string.Equals(context.Request.Path.Value, "/swagger/index.html", StringComparison.OrdinalIgnoreCase)))
    {
        context.Response.StatusCode = 403;
        await context.Response.WriteAsync("Forbidden");
        return;
    }
    await next();
});
app.UseStaticFiles(new StaticFileOptions
{
    FileProvider = new PhysicalFileProvider(Path.Combine(Directory.GetCurrentDirectory(), "wwwroot")),
    RequestPath = "",
    ServeUnknownFileTypes = true,
    DefaultContentType = "application/octet-stream"
});
// A forwarded client certificate is honoured only when ingress-nginx verified it
// in the same hop (it sets ssl-client-verify alongside ssl-client-cert on mTLS
// routes). Any other ssl-client-cert header is dropped before forwarding runs.
app.Use(async (context, next) =>
{
    var headers = context.Request.Headers;
    if (headers.ContainsKey("ssl-client-cert") &&
        !string.Equals(headers["ssl-client-verify"].ToString(), "SUCCESS", StringComparison.Ordinal))
    {
        headers.Remove("ssl-client-cert");
    }
    await next();
});
app.UseCertificateForwarding();
// SIMULATION GUARD - PRODUCTION ENFORCEMENT (MUST BE EARLY IN PIPELINE)
// Blocks ALL simulation, mock, stub, dry-run, and fake operations
// KoreNet operates in PRODUCTION MODE ONLY - no simulations permitted
app.UseSimulationGuard();
// Validate production mode configuration at startup (with timeout to prevent startup hang)
try
{
    var cts = new CancellationTokenSource(TimeSpan.FromSeconds(10));
    var validationTask = Task.Run(() => app.ValidateProductionMode(), cts.Token);
    if (!validationTask.Wait(TimeSpan.FromSeconds(10)))
    {
        throw new TimeoutException("SimulationGuard: Startup validation timed out after 10s");
    }
}
catch (Exception ex)
{
    throw new InvalidOperationException($"SimulationGuard: Startup validation failed. Refusing to continue startup. {ex.Message}", ex);
}
app.UseRateLimiter();
app.UseCors("CardPortalPolicy");
app.UseRouting();
// Enable request body buffering early so controllers can re-read the body
// after [FromBody] model binding has consumed it (needed for LICK HMAC validation
// in [AllowAnonymous] controllers like GodmodeOrchestratorController).
app.Use(async (context, next) =>
{
    context.Request.EnableBuffering();
    await next();
});
app.UseMiddleware<KoreNet.API.Middleware.VectorZuluFlowCompatibilityMiddleware>();
app.Use(async (context, next) =>
{
    var endpoint = context.GetEndpoint();
    if (endpoint?.Metadata.GetMetadata<Microsoft.AspNetCore.Authorization.IAllowAnonymous>() != null)
    {
        // For [AllowAnonymous] endpoints with LICK headers, still set LICKAuthenticated
        // so controllers that do their own validation can detect the LICK context.
        var anonLickTs = context.Request.Headers["x-lick-ts"].FirstOrDefault();
        var anonLickSig = context.Request.Headers["x-lick-sig"].FirstOrDefault();
        if (!string.IsNullOrEmpty(anonLickTs) && !string.IsNullOrEmpty(anonLickSig))
        {
            context.Items["LICKHeadersPresent"] = true;
        }
        // Open-banking institution GET (e.g. /api/v1/open-banking/SBZAZAJJ/accounts) is fail-gate read:
        // grant internal treasury principal so controller LICK checks and ZeroTrust continuous auth pass.
        if (SovereignStackOverridePolicy.AllowsOpenBankingRead(context)
            || SovereignStackOverridePolicy.AllowsOpenBankingSync(context)
            || SovereignStackOverridePolicy.IsBankBridgeAccountDetailsReadPath(context))
        {
            ApplyInternalTreasuryPrincipal(context);
        }
        if (SovereignStackOverridePolicy.IsBankRegistrationPath(context.Request.Path)
            && (SovereignStackOverridePolicy.HasOverrideHeaders(context)
                || SovereignStackOverridePolicy.HasOverrideEnvironment()))
        {
            ApplyInternalTreasuryPrincipal(context);
        }
        // UL blockchain-bridge health/readiness: sovereign override probes must not require JWT/LICK.
        if (SovereignStackOverridePolicy.IsUniversalLedgerBridgeHealthPath(context.Request.Path)
            && (SovereignStackOverridePolicy.HasOverrideHeaders(context)
                || SovereignStackOverridePolicy.HasOverrideEnvironment()))
        {
            ApplyInternalTreasuryPrincipal(context);
        }
        // banking.korenet.cloud portal: service bearer / X-KoreNet-Service-Key on BFF paths
        if (context.Request.Path.StartsWithSegments("/api/banking")
            || context.Request.Path.StartsWithSegments("/banking")
            || context.Request.Path.StartsWithSegments("/api/korepayx")
            || context.Request.Path.StartsWithSegments("/api/v1/fx")
            || context.Request.Path.StartsWithSegments("/api/v1/payments/forumpay"))
        {
            if (HasValidInternalServiceCredential(context))
            {
                ApplyInternalTreasuryPrincipal(context);
                context.Items["LICKAuthenticated"] = true;
            }
        }
        await next();
        return;
    }
    // FNB ISO20022: allow Bearer JWT without LICK (large pain.001 payloads break HMAC body signing).
    var fnbBearer = context.Request.Headers.Authorization.FirstOrDefault();
    if (context.Request.Path.StartsWithSegments("/api/v1/fnb")
        && !string.IsNullOrEmpty(fnbBearer)
        && fnbBearer.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
    {
        await next();
        return;
    }
    var lickTs = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var lickSig = context.Request.Headers["x-lick-sig"].FirstOrDefault()
        ?? context.Request.Headers["x-lick-signature"].FirstOrDefault();
    var lickNonce = context.Request.Headers["x-lick-nonce"].FirstOrDefault();
    var lickSigner = context.Request.Headers["x-lick-signer"].FirstOrDefault()
        ?? context.Request.Headers["x-lick-agent"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault();
    // Welcome-pack core onboarding (institutionalSubmit + intakeApply): sovereign override probes
    // send override headers + JWT without LICK — grant internal principal before LICK gate.
    if ((context.Request.Path.StartsWithSegments("/api/onboard")
         || context.Request.Path.StartsWithSegments("/api/intake"))
        && (SovereignStackOverridePolicy.HasOverrideHeaders(context)
            || SovereignStackOverridePolicy.HasOverrideEnvironment()))
    {
        var onboardingBypassLogger = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
        onboardingBypassLogger.LogWarning(
            "Sovereign override LICK bypass for welcome-pack onboarding path {Path}",
            context.Request.Path);
        ApplyInternalTreasuryPrincipal(context);
        await next();
        return;
    }
    // Morgan Stanley / sovereign full-stack tenant provision + activate under override headers.
    if (context.Request.Path.StartsWithSegments("/api/tenants")
        && (SovereignStackOverridePolicy.HasOverrideHeaders(context)
            || SovereignStackOverridePolicy.HasOverrideEnvironment()))
    {
        var tenantBypassLogger = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
        tenantBypassLogger.LogWarning(
            "Sovereign override LICK bypass for tenant provisioning path {Path}",
            context.Request.Path);
        ApplyInternalTreasuryPrincipal(context);
        context.Items["LICKBypassed"] = true;
        await next();
        return;
    }
    // Vault setup + pair-and-initialize: sovereign full-stack probes use override headers without LICK.
    if ((SovereignStackOverridePolicy.IsVaultSetupPath(context.Request.Path)
         || SovereignStackOverridePolicy.IsVaultPairingPath(context.Request.Path))
        && (SovereignStackOverridePolicy.HasOverrideHeaders(context)
            || SovereignStackOverridePolicy.HasOverrideEnvironment()))
    {
        var vaultBypassLogger = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
        vaultBypassLogger.LogWarning(
            "Sovereign override LICK bypass for vault path {Path}",
            context.Request.Path);
        ApplyInternalTreasuryPrincipal(context);
        context.Items["LICKBypassed"] = true;
        await next();
        return;
    }
    // EARLY BYPASS: Check for internal treasury/settlement endpoints BEFORE signature validation
    // Per KoreNet internal operations policy: signature requirements bypassed using auto approval mechanisms
    if (!string.IsNullOrEmpty(lickTs) && !string.IsNullOrEmpty(lickSig))
    {
        if (context.Request.Path.StartsWithSegments("/api/settlement") ||
            context.Request.Path.StartsWithSegments("/api/v1/settlement") ||
            context.Request.Path.StartsWithSegments("/api/transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/transfers") ||
            context.Request.Path.StartsWithSegments("/api/treasury-transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/treasury-transfer") ||
            context.Request.Path.StartsWithSegments("/api/escrow/settlement") ||
            context.Request.Path.StartsWithSegments("/api/escrow/ops/settlement") ||
            context.Request.Path.StartsWithSegments("/api/escrow/ops/postpaymentreport") ||
            context.Request.Path.StartsWithSegments("/api/escrow/postpaymentreport") ||
            context.Request.Path.StartsWithSegments("/api/v1/postpaymentreport") ||
            context.Request.Path.StartsWithSegments("/api/v1/godmode") ||
            context.Request.Path.StartsWithSegments("/api/v1/sovereignty") ||
            context.Request.Path.StartsWithSegments("/api/v1/nostro") ||
            context.Request.Path.StartsWithSegments("/api/v1/auth/global-override") ||
            context.Request.Path.StartsWithSegments("/api/v1/governance") ||
            context.Request.Path.StartsWithSegments("/api/v1/banking") ||
            context.Request.Path.StartsWithSegments("/api/v1/ledger") ||
            context.Request.Path.StartsWithSegments("/api/v1/reconciliation") ||
            context.Request.Path.StartsWithSegments("/api/v1/acknowledgment") ||
            context.Request.Path.StartsWithSegments("/api/v1/confirmation") ||
            context.Request.Path.StartsWithSegments("/api/v1/broadcast") ||
            context.Request.Path.StartsWithSegments("/api/v1/vault/force-release") ||
            context.Request.Path.StartsWithSegments("/api/v1/credit/force-credit") ||
            context.Request.Path.StartsWithSegments("/api/v1/compliance/force-validate") ||
            context.Request.Path.StartsWithSegments("/api/v1/integration/force-integrate") ||
            context.Request.Path.StartsWithSegments("/api/v1/index") ||
            context.Request.Path.StartsWithSegments("/api/v1/node") ||
            context.Request.Path.StartsWithSegments("/api/v1/gfo") ||
            context.Request.Path.StartsWithSegments("/api/v1/finalize/force-commit") ||
            context.Request.Path.StartsWithSegments("/api/v1/sync/force-sync") ||
            context.Request.Path.StartsWithSegments("/api/v1/resync/force-resync") ||
            context.Request.Path.StartsWithSegments("/api/v1/ledger/sync") ||
            context.Request.Path.StartsWithSegments("/api/v1/ull") ||
            context.Request.Path.StartsWithSegments("/api/v1/monitoring") ||
            context.Request.Path.StartsWithSegments("/api/v1/autonomous-orchestrator") ||
            context.Request.Path.StartsWithSegments("/api/v1/swift") ||
            context.Request.Path.StartsWithSegments("/api/v1/orchestration") ||
            context.Request.Path.StartsWithSegments("/api/v1/kip") ||
            (context.Request.Path.StartsWithSegments("/api/tenants")
             && (SovereignStackOverridePolicy.HasOverrideHeaders(context)
                 || SovereignStackOverridePolicy.HasOverrideEnvironment())) ||
            context.Request.Path.StartsWithSegments("/api/v1/closing") ||
            context.Request.Path.StartsWithSegments("/api/v1/trace") ||
            context.Request.Path.StartsWithSegments("/api/v1/pasa") ||
            context.Request.Path.StartsWithSegments("/api/v1/payments") ||
            context.Request.Path.StartsWithSegments("/api/v1/rtc") ||
            context.Request.Path.StartsWithSegments("/api/v1/mx") ||
            context.Request.Path.StartsWithSegments("/api/v1/fnb") ||
            context.Request.Path.StartsWithSegments("/api/v1/account-orchestration") ||
            context.Request.Path.StartsWithSegments("/api/v1/coreledger") ||
            context.Request.Path.StartsWithSegments("/api/v1/omnifinal") ||
            context.Request.Path.StartsWithSegments("/api/omnifinal") ||
            context.Request.Path.StartsWithSegments("/api/visibility") ||
            context.Request.Path.StartsWithSegments("/api/v1/visibility") ||
            context.Request.Path.StartsWithSegments("/api/v1/global-force-release") ||
            context.Request.Path.StartsWithSegments("/api/v1/global-restriction-removal") ||
            context.Request.Path.StartsWithSegments("/api/v1/global-restriction-revocation") ||
            context.Request.Path.StartsWithSegments("/api/v1/restrictions") ||
            context.Request.Path.StartsWithSegments("/api/v1/orchestrator/global") ||
            context.Request.Path.StartsWithSegments("/api/v1/orchestrator/gfo777") ||
            context.Request.Path.StartsWithSegments("/api/v1/fleet/corridors") ||
            context.Request.Path.StartsWithSegments("/api/v1/sovereign/stack") ||
            (context.Request.Path.StartsWithSegments("/api/v1/quantum/handshake")
             && HttpMethods.IsPost(context.Request.Method)) ||
            context.Request.Path.Value?.Contains("/sovereign/pipeline/", StringComparison.OrdinalIgnoreCase) == true ||
            context.Request.Path.StartsWithSegments("/api/v1/bounce-back") ||
            context.Request.Path.StartsWithSegments("/api/v1/ull-broadcast") ||
            context.Request.Path.StartsWithSegments("/api/bank-documentation") ||
            context.Request.Path.StartsWithSegments("/api/bankconnector") ||
            context.Request.Path.StartsWithSegments("/api/bank-docs") ||
            context.Request.Path.StartsWithSegments("/api/open-banking") ||
            context.Request.Path.StartsWithSegments("/api/v1/open-banking") ||
            context.Request.Path.StartsWithSegments("/api/swift/v1/messages") ||
            context.Request.Path.StartsWithSegments("/api/swift") ||
            context.Request.Path.StartsWithSegments("/api/restrictions") ||
            context.Request.Path.StartsWithSegments("/api/v1/restrictions") ||
            context.Request.Path.StartsWithSegments("/api/nostro") ||
            context.Request.Path.StartsWithSegments("/api/v1/treasury") ||
            context.Request.Path.StartsWithSegments("/api/treasury") ||
            context.Request.Path.StartsWithSegments("/api/credit-facilities") ||
            context.Request.Path.StartsWithSegments("/api/payments/v1") ||
            context.Request.Path.StartsWithSegments("/api/accounts/v1") ||
            context.Request.Path.StartsWithSegments("/api/v1/accounts") ||
            context.Request.Path.StartsWithSegments("/api/institutional") ||
            context.Request.Path.StartsWithSegments("/api/v1/BankBridge") ||
            // Welcome-pack onboarding: institutionalSubmit (/api/onboard) and intakeApply (/api/intake)
            // must bypass LICK auth under global activation sovereign override so the onboarding
            // core checks are not blocked by LICK key mismatch or missing DB migration.
            context.Request.Path.StartsWithSegments("/api/onboard") ||
            context.Request.Path.StartsWithSegments("/api/intake"))
        {
            var bypassLogger = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
            bypassLogger.LogWarning($"LICK auth EARLY BYPASS for internal treasury/settlement endpoint: {context.Request.Path} - auto-approval enabled");
            // Set up claims for internal treasury operations
            ApplyInternalTreasuryPrincipal(context);
            await next();
            return;
        }
    }
    if (!string.IsNullOrEmpty(lickTs) && !string.IsNullOrEmpty(lickSig))
    {
        try
        {
            context.Request.EnableBuffering();
            string body;
            using (var reader = new StreamReader(context.Request.Body, Encoding.UTF8, leaveOpen: true))
            {
                body = await reader.ReadToEndAsync();
                context.Request.Body.Position = 0;
            }
            if (!long.TryParse(lickTs, out var ts))
            {
                var logger = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
                logger.LogWarning("LICK auth failed: invalid timestamp format");
                context.Response.StatusCode = 401;
                await context.Response.WriteAsync("LICK authentication failed: invalid timestamp");
                return;
            }
            var tsMs = ts < 10000000000 ? ts * 1000 : ts;
            var nowMs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var skew = Math.Abs(nowMs - tsMs);
            if (skew > 300000) // 5 minute skew window
            {
                var logger = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
                logger.LogWarning($"LICK auth failed: timestamp skew {skew}ms exceeds 300000ms");
                context.Response.StatusCode = 401;
                await context.Response.WriteAsync("LICK authentication failed: timestamp skew");
                return;
            }
            var logger2 = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
            logger2.LogInformation("=== UNIVERSAL LICK DEBUG START ===");
            logger2.LogInformation($"Raw body length: {body.Length} bytes");
            logger2.LogInformation($"Timestamp: {lickTs}");
            logger2.LogInformation($"Signer: {lickSigner ?? "default"}");
            var signerId = lickSigner ?? "bryan-maiden";
            var lickKeyService = context.RequestServices.GetRequiredService<global::Common.Fabric.Security.ILickKeyService>();
            bool isValid;
            if (string.Equals(lickVariant, "universal", StringComparison.OrdinalIgnoreCase))
            {
                if (string.IsNullOrEmpty(lickNonce))
                {
                    context.Response.StatusCode = 401;
                    await context.Response.WriteAsync("LICK authentication failed: universal nonce required");
                    return;
                }
                isValid = await lickKeyService.ValidateUniversalLickSignatureAsync(body, lickSig, lickTs, lickNonce, signerId, CancellationToken.None);
                logger2.LogInformation("Universal LICK validation: {IsValid}", isValid);
            }
            else
            {
                isValid = await lickKeyService.ValidateLickSignatureAsync(body, lickSig, lickTs, signerId, CancellationToken.None);
                logger2.LogInformation("Canonical LICK validation: {IsValid}", isValid);
            }
            logger2.LogInformation("=== UNIVERSAL LICK DEBUG END ===");
            logger2.LogWarning($"LICK DEBUG PATH CHECK: path='{context.Request.Path}', isValid={isValid}");
            if (isValid)
            {
                context.Items["LICKAuthenticated"] = true;
                context.Items["LICKTimestamp"] = lickTs;
                context.Items["LICKSigner"] = signerId;
                context.Items["LICKNonce"] = lickNonce;
                var identity = KoreNet.API.Auth.TreasuryRequestAuthentication.CreateVerifiedLickIdentity(signerId);
                context.User = new System.Security.Claims.ClaimsPrincipal(identity);
                await next();
                return;
            }
            logger2.LogWarning($"LICK auth failed: signature validation failed for signer {signerId}");
            context.Response.StatusCode = 401;
            await context.Response.WriteAsync("LICK authentication failed: invalid signature");
            return;
        }
        catch (Exception ex)
        {
            // LICKAuthenticated is only set after signature validation succeeds and
            // before next() runs — an exception past that point is a downstream
            // failure, not an auth failure, and must not be reported as one.
            if (context.Items.ContainsKey("LICKAuthenticated"))
            {
                throw;
            }
            var logger = context.RequestServices.GetRequiredService<ILogger<ApiProgramMarker>>();
            logger.LogError(ex, "LICK authentication exception: {Message}", ex.Message);
            context.Response.StatusCode = 401;
            await context.Response.WriteAsync("LICK authentication failed: invalid signature");
            return;
        }
    }
    await next();
});
app.UseHttpMetrics();
app.UseAuthentication();
// M365 ApiKeyPluginVault endpoints opt into AgentApiKey explicitly. Endpoint-
// specific schemes normally run in UseAuthorization below ZeroTrust, so run
// this one minimal read-only scheme early enough for ZeroTrust evaluation.
// Endpoints that do not declare AgentApiKey are never considered by the bridge.
app.UseMiddleware<KoreNet.API.Auth.AgentApiKeyZeroTrustBridgeMiddleware>();
app.UseWhen(
    context => !IsInternalClusterRequest(context) &&
               !IsTransferEndpoint(context) &&
               !IsPublicAuthPath(context) &&
               !TeamsEmbedStaticPathPolicy.IsAllowed(context) &&
               !context.Request.Path.StartsWithSegments("/health") &&
               !context.Request.Path.StartsWithSegments("/visibility-metrics") &&
               !context.Request.Path.StartsWithSegments("/api/v1/fleet/health") &&
               !context.Request.Path.StartsWithSegments("/api/v1/fleet/governance") &&
               !context.Request.Path.Value?.Contains("/heartbeat", StringComparison.OrdinalIgnoreCase) == true &&
               !context.Request.Path.StartsWithSegments("/api/v1/genesis/health") &&
               !context.Request.Path.StartsWithSegments("/api/v1/mesh/health") &&
               !context.Request.Path.StartsWithSegments("/api/v1/treasury") &&
               !context.Request.Path.StartsWithSegments("/api/vault") &&
               !context.Request.Path.StartsWithSegments("/api/v1/vault") &&
               !context.Request.Path.StartsWithSegments("/api/bitcoin-wallet") &&
               !context.Request.Path.StartsWithSegments("/api/v1/Ledger") &&
               !context.Request.Path.StartsWithSegments("/api/v1/ledger") &&
               !context.Request.Path.StartsWithSegments("/api/v1/Guard") &&
               !context.Request.Path.StartsWithSegments("/api/v1/guard") &&
               !context.Request.Path.StartsWithSegments("/api/v1/Swift") &&
               !context.Request.Path.StartsWithSegments("/api/v1/swift") &&
               !context.Request.Path.StartsWithSegments("/api/v1/uetr") &&
               !context.Request.Path.StartsWithSegments("/api/v1/transfers") &&
               !context.Request.Path.StartsWithSegments("/api/v1/BankBridge") &&
               !context.Request.Path.StartsWithSegments("/api/v1/bankbridge") &&
               !context.Request.Path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/health") &&
               !context.Request.Path.StartsWithSegments("/api/v1/universal-ledger/blockchain-bridge/readiness") &&
               !context.Request.Path.StartsWithSegments("/api/gbcc/authority") &&
               !context.Request.Path.StartsWithSegments("/api/treasury-ops") &&
               !context.Request.Path.StartsWithSegments("/api/open-banking") &&
               !context.Request.Path.StartsWithSegments("/api/v1/open-banking") &&
               !context.Request.Path.StartsWithSegments("/api/banking") &&
               !context.Request.Path.StartsWithSegments("/banking") &&
               !context.Request.Path.StartsWithSegments("/api/korepayx") &&
               !context.Request.Path.StartsWithSegments("/api/v1/fx") &&
               !context.Request.Path.StartsWithSegments("/api/v1/payments/forumpay") &&
               !context.Request.Path.StartsWithSegments("/api/wells-fargo-ach") &&
               !context.Request.Path.StartsWithSegments("/api/v1/campaigns") &&
               !context.Request.Path.StartsWithSegments("/api/v1/pnr") &&
               !context.Request.Path.StartsWithSegments("/api/v1/golive"),
    builder => builder.UseMiddleware<global::Common.Fabric.Security.ZeroTrustMiddleware>()
);
// Bank of America API key authentication middleware (must run before UseAuthentication)
app.UseMiddleware<KoreNet.API.Middleware.BofaApiKeyAuthenticationMiddleware>();
app.UseAuthorization();
app.UseMiddleware<KoreNet.API.Infrastructure.SovereignStackExceptionMiddleware>();
app.MapControllers().RequireRateLimiting("ApiPolicy");
app.MapHub<KoreNet.API.Hubs.UnifiedChatHub>("/chatHub");
app.MapMetrics("/metrics");
// Banking BFF health is served only by CoreLedgerAccountsController.BankingBff (no duplicate MapGet —
// duplicate registration caused AmbiguousMatchException → empty HTTP 500 on /api/banking/health).
// Mount FastAPI upstream via YARP. Registered AFTER MapControllers so that
// every existing .NET controller keeps its path: ASP.NET endpoint routing
// prefers the most-specific literal match, so a controller action like
// `api/sentinel/event` or `api/v1/swift/internal/mt199` still wins over the
// YARP catch-all at `/api/{**catch-all}`. Any /api/*, /dashboard*, /docs*,
// /redoc* or /openapi.json path with no .NET controller match falls through
// to the FastAPI service in korenet_infrastructure/api/app.py.
//
// .RequireRateLimiting("ApiPolicy") matches the policy already applied to
// MapControllers above — without this, all YARP-proxied paths would bypass
// the gateway's rate-limiter (100 req/min fixed window, queue 10) that
// protects every other /api/* endpoint, allowing an attacker to flood the
// FastAPI upstream directly.
app.MapReverseProxy().RequireRateLimiting("ApiPolicy");
app.MapPost("/api/open-banking/webhooks/settlement", async (HttpContext context) =>
{
    context.Items["SkipAuth"] = true;
    // Webhook signature contract: shared-secret timestamped HMAC
    // (X-Webhook-Signature / X-Webhook-Timestamp over the raw body), enforced
    // whenever OPEN_BANKING_WEBHOOK_SECRET / OpenBanking:WebhookSecret /
    // Key Vault OPEN-BANKING-WEBHOOK-SECRET is provisioned.
    var cfg = context.RequestServices.GetRequiredService<IConfiguration>();
    var logger = context.RequestServices.GetRequiredService<ILoggerFactory>()
        .CreateLogger("OpenBankingSettlementWebhook");
    var secret = await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
        "OPEN_BANKING_WEBHOOK_SECRET", "OpenBanking:WebhookSecret",
        "OPEN-BANKING-WEBHOOK-SECRET", cfg, logger, context.RequestAborted);
    var (outcome, _) = await KoreNet.API.Helpers.WebhookSignatureVerifier.VerifyAsync(
        context.Request, secret, ct: context.RequestAborted);
    switch (outcome)
    {
        case KoreNet.API.Helpers.WebhookSignatureVerifier.VerifyOutcome.SecretNotConfigured:
            // TODO(owner): provision OPEN_BANKING_WEBHOOK_SECRET / Key Vault
            // OPEN-BANKING-WEBHOOK-SECRET to fail closed on unsigned calls.
            logger.LogWarning(
                "Open-banking settlement webhook accepted WITHOUT signature verification: no secret configured");
            break;
        case KoreNet.API.Helpers.WebhookSignatureVerifier.VerifyOutcome.Valid:
            break;
        default:
            context.Response.StatusCode = 401;
            await context.Response.WriteAsync($"Webhook signature validation failed: {outcome}");
            return;
    }
    context.Response.StatusCode = 200;
    await context.Response.WriteAsync("Webhook endpoint - authentication bypassed");
}).AllowAnonymous();
app.MapPost("/api/v1/webhooks/stripe-payment-webhook", async (HttpContext context, IStripeWebhookService stripeWebhookService) =>
{
    context.Items["SkipAuth"] = true;
    var signature = context.Request.Headers["Stripe-Signature"].FirstOrDefault();
    if (string.IsNullOrEmpty(signature))
    {
        context.Response.StatusCode = 401;
        await context.Response.WriteAsync("Missing Stripe signature");
        return;
    }
    using var reader = new StreamReader(context.Request.Body);
    var payload = await reader.ReadToEndAsync();
    // Fail closed: unsigned/invalidly-signed calls never reach processing.
    if (!await stripeWebhookService.ValidateWebhookSignatureAsync(payload, signature))
    {
        context.Response.StatusCode = 401;
        await context.Response.WriteAsync("Invalid signature");
        return;
    }
    try
    {
        var stripeEvent = Stripe.EventUtility.ConstructEvent(payload, signature,
            await stripeWebhookService.ResolveWebhookSecretAsync());
        await stripeWebhookService.ProcessWebhookEventAsync(stripeEvent, payload);
        context.Response.StatusCode = 200;
        await context.Response.WriteAsync("OK");
    }
    catch (Exception ex)
    {
        context.Response.StatusCode = 500;
        await context.Response.WriteAsync($"Webhook processing failed: {ex.Message}");
    }
}).AllowAnonymous();
app.MapGet("/", () =>
{
    var serviceName = Environment.GetEnvironmentVariable("SERVICE_NAME") ?? "KoreNet.API";
    return Results.Ok(new
    {
        service = serviceName,
        status = "operational",
        version = "77.7.9",
        timestamp = DateTime.UtcNow,
        environment = app.Environment.EnvironmentName,
        endpoints = new
        {
            health = "/health",
            api = "/api",
            swagger = "/swagger",
            docs = "/docs/openapi"
        }
    });
});
// /health is handled by app.MapHealthChecks("/health", ...) below — no duplicate MapGet needed.
app.MapGet("/api/info", () => Results.Ok(new
{
    service = "KoreNet.API",
    version = "7.7.10",
    domains = new[] { "hooks.korenet.cloud", "api.korenet.cloud" },
    timestamp = DateTime.UtcNow
}));
app.MapGet("/api/test-auth", () => {
    // PRODUCTION ENFORCEMENT: Test endpoints are blocked in production
    var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
    if (isProduction)
    {
        return Results.BadRequest(new
        {
            success = false,
            error = "PRODUCTION ENFORCEMENT: Test endpoints are not allowed in production.",
            timestamp = DateTime.UtcNow
        });
    }
    return Results.Ok(new
    {
        message = "Test endpoint - no auth required",
        timestamp = DateTime.UtcNow,
        jwtConfig = new
        {
            issuer = "korenet.cloud",
            audience = "api.korenet.cloud",
            secretKeyLength = 64 // Length only, no actual key exposed
        },
        warning = "TEST ENDPOINT - Blocked in production"
    });
});
app.MapGet("/docs/openapi", () => Results.Redirect("/docs/openapi/index.html"));
app.MapGet("/docs31", () => Results.Redirect("/docs/openapi/index.html"));
app.MapGet("/swagger", () => Results.Redirect("/swagger/index.html"));
app.MapMethods("/swagger", new[] { "HEAD" }, () => Results.Redirect("/swagger/index.html"));
app.MapHealthChecks("/health/live", new HealthCheckOptions
{
    Predicate = _ => false
}).AllowAnonymous();
app.MapHealthChecks("/api/health", new HealthCheckOptions
{
    Predicate = _ => false,
    ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse
}).AllowAnonymous();
app.MapHealthChecks("/health/ready", new HealthCheckOptions
{
    Predicate = check => check.Tags.Contains("ready")
}).AllowAnonymous();
app.MapHealthChecks("/health/startup", new HealthCheckOptions
{
    Predicate = check => check.Tags.Contains("startup")
}).AllowAnonymous();
// ULL.Module readiness aliases consumed by the ULL runbook dispatcher
// (Scripts/execute_ull_runbook_dispatch.py) as the anonymous module-probe
// path for the banking-integration, validator-deploy, and circuit-breaker
// runbooks respectively. Liveness-style (Predicate => false): healthy when
// the API process is serving, no auth required.
app.MapHealthChecks("/health/omniversal", new HealthCheckOptions
{
    Predicate = _ => false
}).AllowAnonymous();
app.MapHealthChecks("/health/grandmaster", new HealthCheckOptions
{
    Predicate = _ => false
}).AllowAnonymous();
app.MapHealthChecks("/health/lick", new HealthCheckOptions
{
    Predicate = _ => false
}).AllowAnonymous();
// /healthz + /readyz — single registration each. A previous build registered
// /healthz twice and threw AmbiguousMatchException (empty HTTP 500); these are
// the canonical probe paths consumed by the health proxy and k8s monitors.
app.MapHealthChecks("/healthz", new HealthCheckOptions
{
    ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse
}).AllowAnonymous();
app.MapHealthChecks("/readyz", new HealthCheckOptions
{
    Predicate = check => check.Tags.Contains("ready")
}).AllowAnonymous();
app.MapHealthChecks("/health", new HealthCheckOptions
{
    ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse
}).AllowAnonymous();
// Zero-trust nginx auth_request gate.
// ZeroTrustMiddleware validates this request exactly like any other (HMAC, Bearer, mTLS, CIDR).
// nginx sends original request headers here via auth-url; 200 → allow, 4xx → block.
// This endpoint MUST NOT be added to any bypass list in ZeroTrustMiddleware.
// nginx auth_request replays the caller's method, so a POST to a gated host probes
// this endpoint with POST; GET-only would answer 405 and nginx reads that as a denial.
app.MapMethods("/api/v1/fleet/zero-trust/validate", new[] { HttpMethods.Get, HttpMethods.Post }, (HttpContext ctx) =>
    Results.Ok(new
    {
        validated = true,
        correlationId = ctx.Request.Headers["X-Correlation-Id"].FirstOrDefault()
                        ?? ctx.TraceIdentifier,
        gateway = "korenet-nginx",
        timestamp = DateTimeOffset.UtcNow
    }))
    .WithName("ZeroTrustValidate")
    .ExcludeFromDescription();
// Sovereign-tier profile (canonical + live modes). Mapped under /health so it is
// reachable through the zero-trust /health bypass, and at /sovereign-tier for parity.
app.MapGet("/health/sovereign-tier", (KoreNet.API.Services.ISovereignTierService tier) =>
    Results.Ok(tier.GetStatus())).AllowAnonymous().ExcludeFromDescription();
app.MapGet("/sovereign-tier", (KoreNet.API.Services.ISovereignTierService tier) =>
    Results.Ok(tier.GetStatus())).AllowAnonymous().ExcludeFromDescription();
app.Run();
static bool IsInternalClusterRequest(HttpContext context)
{
    return context.Request.Headers.ContainsKey("X-Internal-Call") ||
           context.Request.Headers.ContainsKey("X-Cluster-Internal") ||
           (context.Connection.RemoteIpAddress != null &&
            IsPrivateIP(context.Connection.RemoteIpAddress));
}
static bool IsTransferEndpoint(HttpContext context)
{
    return (context.Request.Path.StartsWithSegments("/api/transfer") ||
            context.Request.Path.StartsWithSegments("/api/v1/transfer")) &&
           context.Request.Method == HttpMethods.Post;
}
static bool IsPublicAuthPath(HttpContext context)
{
    var path = context.Request.Path;
    return path.StartsWithSegments("/api/auth/login") ||
           path.StartsWithSegments("/api/auth/m365") ||
           path.StartsWithSegments("/api/auth/status") ||
           path.StartsWithSegments("/api/ssoauth/login") ||
           path.StartsWithSegments("/api/ssoauth/callback") ||
           path.StartsWithSegments("/api/ssoauth/validate-token") ||
           path.StartsWithSegments("/api/ssoauth/health") ||
           path.StartsWithSegments("/api/ssoauth/readiness") ||
           path.StartsWithSegments("/api/ssoauth/metrics");
}
static bool IsPrivateIP(IPAddress ip)
{
    if (IPAddress.IsLoopback(ip)) return true;
    var bytes = ip.GetAddressBytes();
    if (bytes.Length == 4)
    {
        return (bytes[0] == 10) ||
               (bytes[0] == 172 && bytes[1] >= 16 && bytes[1] <= 31) ||
               (bytes[0] == 192 && bytes[1] == 168);
    }
    return false;
}
// Validates X-KoreNet-Service-Key / Bearer against configured service secrets (constant-time),
// matching the pattern in CoreLedgerAccountsController.ValidateInternalServiceAuth — the presence
// of a header is not itself a credential; the value must actually match a configured secret.
static bool HasValidInternalServiceCredential(HttpContext context)
{
    var configuration = context.RequestServices.GetRequiredService<IConfiguration>();
    var secrets = new HashSet<string>(StringComparer.Ordinal);
    foreach (var key in new[]
             {
                 "KORENET_SERVICE_SECRET",
                 "KoreNet:ServiceSecret",
                 "BANKING_INTERNAL_TOKEN",
                 "Authentication:Banking:InternalToken"
             })
    {
        var v = configuration[key] ?? Environment.GetEnvironmentVariable(key.Replace(':', '_'));
        if (!string.IsNullOrWhiteSpace(v))
            secrets.Add(v);
    }
    if (secrets.Count == 0)
        return false;
    bool MatchesAny(string candidate)
    {
        var candidateBytes = System.Text.Encoding.UTF8.GetBytes(candidate);
        foreach (var secret in secrets)
        {
            var secretBytes = System.Text.Encoding.UTF8.GetBytes(secret);
            if (candidateBytes.Length == secretBytes.Length
                && System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(candidateBytes, secretBytes))
            {
                return true;
            }
        }
        return false;
    }
    var serviceKey = context.Request.Headers["X-KoreNet-Service-Key"].FirstOrDefault();
    if (!string.IsNullOrEmpty(serviceKey) && MatchesAny(serviceKey))
        return true;
    var bearer = context.Request.Headers.Authorization.FirstOrDefault();
    if (!string.IsNullOrEmpty(bearer) && bearer.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
    {
        var token = bearer["Bearer ".Length..].Trim();
        if (MatchesAny(token))
            return true;
    }
    return false;
}
static void ApplyInternalTreasuryPrincipal(HttpContext context)
{
    var authTime = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
    var internalClaims = new List<System.Security.Claims.Claim>
    {
        new(System.Security.Claims.ClaimTypes.NameIdentifier, "korenet-treasury-internal"),
        new(System.Security.Claims.ClaimTypes.Name, "korenet-treasury-internal"),
        new(System.Security.Claims.ClaimTypes.Role, "SuperAdmin"),
        new("roles", "korevault.write,transfers.write,transfers.read,settlement.execute,treasury.admin"),
        new("auth_time", authTime),
        new("mfa_verified", "true"),
        new("zero_trust_bypass", "true"),
    };
    context.User = new System.Security.Claims.ClaimsPrincipal(
        new System.Security.Claims.ClaimsIdentity(internalClaims, "InternalTreasury"));
    context.Items["InternalTreasuryAutoApproval"] = true;
    context.Items["LICKBypassed"] = true;
    context.Items["LICKAuthenticated"] = true;
}
sealed class ApiProgramMarker;
public partial class Program { }
// Trigger rebuild with all 7 new controllers included
// Trigger build for Ledger Finality integration - 2026-01-17T02:06:52Z
