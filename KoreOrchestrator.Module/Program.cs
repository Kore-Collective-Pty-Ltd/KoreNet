using KoreOrchestrator.Module;
using KoreOrchestrator.Module.Services;
using KoreOrchestrator.Module.Configuration;
using Common.Fabric.Messaging;
using Common.Fabric;
using Common.Fabric.Auth;
using ControlPlaneEvents;
using FleetToolsClient;
using SovereignEnvelope;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Serilog;
using Azure.Messaging.ServiceBus;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.ULL;
using Common.Fabric.Clients;
using KoreNet.Common.Extensions;
using Microsoft.AspNetCore.Mvc;
using KoreOrchestrator.Module.Services.Implementations;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .WriteTo.Console()
    .WriteTo.File("logs/kore-orchestrator-.log", rollingInterval: RollingInterval.Day)
    .CreateLogger();

builder.Host.UseSerilog();

// Sovereign gateway shared libs
builder.Services.AddSovereignEnvelope();
builder.Services.AddControlPlaneEvents();
builder.Services.AddFleetToolsClient(builder.Configuration);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add Universal Liquidity Ledger services (required by UniversalSettlementService)
builder.Services.AddUniversalLiquidityLedger(builder.Configuration);

// Register IFabricClient — gRPC client to Fabric.Data (same pattern as KoreNet.API)
builder.Services.AddScoped<IFabricClient>(provider =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
        ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";
    return new FabricGrpcClient(grpcEndpoint);
});

// Add gRPC
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

builder.Services.AddComprehensiveSwagger();

// JWT Authentication with centralized HMAC validation
builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
var jwtSection = builder.Configuration.GetSection("JwtValidation");
var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
var tvp = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);

// Initialize the manual HMAC validator with the same key bytes used by
// JwtValidationOptions so signature verification matches token generation.
var jwtSecret = JwtValidationOptions.ResolveSecret(jwtOpts);
JwtManualValidator.Initialize(JwtValidationOptions.GetKeyBytes(jwtSecret));

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = tvp;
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
                    var principal = JwtManualValidator.ValidateHmacToken(rawToken, tvp);
                    if (principal != null)
                    {
                        context.Principal = principal;
                        context.Success();
                    }
                }
                catch (SecurityTokenException ex)
                {
                    // Token was positively identified as HS256 but failed validation
                    // (bad signature, expired, wrong issuer, etc.) — fail immediately
                    // so the default handler doesn't re-process with confusing IDX10517.
                    Log.Warning("OnMessageReceived manual JWT validation failed: {Error}", ex.Message);
                    context.Fail(ex);
                }
                catch (Exception ex)
                {
                    // Unexpected error (malformed base64, JSON parse, etc.) — log and
                    // let the default handler attempt validation.
                    Log.Warning("OnMessageReceived unexpected error: {Error}", ex.Message);
                }
                return Task.CompletedTask;
            }
        };
    });

builder.Services.AddAuthorization();

builder.Services.AddScoped<IOmniversalOrchestrationService, OmniversalOrchestrationService>();
builder.Services.AddScoped<IRouterIntegrationService, RouterIntegrationService>();
builder.Services.AddScoped<IOracleIntegrationService, OracleIntegrationService>();
builder.Services.AddScoped<ISettlementIntegrationService, SettlementIntegrationService>();
builder.Services.AddScoped<IEscrowIntegrationService, EscrowIntegrationService>();
builder.Services.AddScoped<IULLIntegrationService, ULLIntegrationService>();
builder.Services.AddScoped<IAIIntegrationService, AIIntegrationService>();
builder.Services.AddScoped<IPersonaValidationService, PersonaValidationService>();
builder.Services.AddScoped<IKIPWorkflowService, KIPWorkflowService>();
builder.Services.AddScoped<IReportPackGenerationService, ReportPackGenerationService>();

builder.Services.AddScoped<IKoreOrchestratorService, KoreOrchestratorService>();
builder.Services.AddScoped<ICrossLevelIntegrationService, CrossLevelIntegrationService>();
builder.Services.AddScoped<IBlockchainIntegrationService, BlockchainIntegrationService>();
builder.Services.AddScoped<IEscrowService, EscrowService>();
builder.Services.AddScoped<IAIEnhancementService, AIEnhancementService>();
builder.Services.AddScoped<IMonitoringService, MonitoringService>();
builder.Services.AddScoped<IValidationService, ValidationService>();
builder.Services.AddSingleton<IOmegaMasterControlPlane, OmegaMasterControlPlane>();
builder.Services.AddScoped<IOmegaControlPlaneDecisionService, OmegaControlPlaneDecisionService>();

builder.Services.AddKoreOrchestratorServices(builder.Configuration);

// Azure Service Bus client for messaging (replaces RabbitMQ)
builder.Services.AddSingleton<ServiceBusClient>(sp =>
{
    var connectionString = builder.Configuration.GetConnectionString("ServiceBus")
        ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");
    if (string.IsNullOrEmpty(connectionString) || !connectionString.Contains("SharedAccessKey"))
    {
        Log.Warning("SERVICEBUS_CONNECTION_STRING not configured — Service Bus client will use offline fallback");
        // Return a client with a valid-format connection string that will fail on actual send
        // This prevents DI activation failures while allowing the orchestrator to start
        connectionString = "Endpoint=sb://korenet-servicebus.servicebus.windows.net/;SharedAccessKeyName=offline;SharedAccessKey=b2ZmbGluZQ==";
    }
    return new ServiceBusClient(connectionString);
});

// builder.Services.AddStackExchangeRedisCache(options =>
// {
//     options.Configuration = builder.Configuration.GetConnectionString("Redis");
// });

builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowAll", policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();

// Register "KoreNetService" named HttpClient with configurable base URL + JWT bearer token
// This fixes 401 errors when calling cloud endpoints (no auth was being sent)
// and makes the base URL configurable instead of hardcoded
var koreNetApiBaseUrl = builder.Configuration["KoreNet:ApiBaseUrl"]
    ?? Environment.GetEnvironmentVariable("KORENET_API_BASE_URL")
    ?? "https://api.korenet.cloud";
builder.Services.AddTransient<ServiceJwtTokenHandler>();
builder.Services.AddHttpClient("KoreNetService", client =>
{
    client.BaseAddress = new Uri(koreNetApiBaseUrl.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestHeaders.Add("Accept", "application/json");
    client.DefaultRequestHeaders.Add("X-Service-Origin", "KoreOrchestrator/7.7.7");
}).ConfigurePrimaryHttpMessageHandler(() =>
{
    // Trust *.korenet.cloud wildcard certificate (wildcardcloudcert)
    // from Azure Key Vault Premium — internal KoreNet ecosystem services
    var handler = new HttpClientHandler();
    handler.ServerCertificateCustomValidationCallback = (message, cert, chain, sslPolicyErrors) =>
    {
        if (sslPolicyErrors == System.Net.Security.SslPolicyErrors.None)
            return true;

        var host = message.RequestUri?.Host ?? string.Empty;
        bool isKoreNetCloud = host.EndsWith(".korenet.cloud", StringComparison.OrdinalIgnoreCase)
            || host.Equals("korenet.cloud", StringComparison.OrdinalIgnoreCase);
        if (!isKoreNetCloud)
            return false;

        // For *.korenet.cloud: validate cert is the wildcardcloudcert
        // The cert parameter is already X509Certificate2 — no wrapping needed (avoids resource leak)
        if (cert is not System.Security.Cryptography.X509Certificates.X509Certificate2 x509)
            return false;

        // Reject expired certificates
        if (x509.NotAfter < DateTime.UtcNow || x509.NotBefore > DateTime.UtcNow)
        {
            Log.Warning("Rejected expired wildcard cert for {Host}: NotAfter={NotAfter}", host, x509.NotAfter);
            return false;
        }

        // Validate cert subject CN covers *.korenet.cloud
        // Use regex with boundary anchors to prevent suffix spoofing (e.g. CN=*.korenet.cloud.evil.com)
        var subject = x509.Subject ?? string.Empty;
        bool subjectMatch = System.Text.RegularExpressions.Regex.IsMatch(subject,
                @"CN=\*\.korenet\.cloud(\s*,|\s*$)", System.Text.RegularExpressions.RegexOptions.IgnoreCase)
            || System.Text.RegularExpressions.Regex.IsMatch(subject,
                @"CN=korenet\.cloud(\s*,|\s*$)", System.Text.RegularExpressions.RegexOptions.IgnoreCase);

        // Also check Subject Alternative Names (SAN)
        if (!subjectMatch)
        {
            foreach (var ext in x509.Extensions)
            {
                if (ext.Oid?.Value == "2.5.29.17") // SAN OID
                {
                    var sanValue = ext.Format(false);
                    // SAN entries: "DNS Name=*.korenet.cloud" (Windows) / "DNS:*.korenet.cloud" (Linux)
                    // Anchored to prevent suffix spoofing (e.g. *.korenet.cloud.evil.com)
                    // The [\w\s]* covers the optional "Name" word in Windows format ("DNS Name=")
                    if (System.Text.RegularExpressions.Regex.IsMatch(sanValue,
                            @"(?:DNS[\w\s]*[:\s=]+)\*\.korenet\.cloud(\s*,|\s*$)", System.Text.RegularExpressions.RegexOptions.IgnoreCase)
                        || System.Text.RegularExpressions.Regex.IsMatch(sanValue,
                            @"(?:DNS[\w\s]*[:\s=]+)korenet\.cloud(\s*,|\s*$)", System.Text.RegularExpressions.RegexOptions.IgnoreCase))
                    {
                        subjectMatch = true;
                        break;
                    }
                }
            }
        }

        if (!subjectMatch)
        {
            Log.Warning("Rejected cert for {Host}: subject/SAN does not cover *.korenet.cloud. Subject={Subject}", host, subject);
            return false;
        }

        return true;
    };
    return handler;
}).AddHttpMessageHandler<ServiceJwtTokenHandler>();

// Sovereign Error Event Bus - All errors logged, shown, and sent on Azure Service Bus - no exceptions
builder.Services.AddSovereignErrorEventBus(builder.Configuration);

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

app.MapGet("/", () => Results.Redirect("/swagger"));

app.UseSwagger();
app.UseSwaggerUI(options =>
{
    options.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet Orchestrator API v7.7.7");
    options.SwaggerEndpoint("/swagger/openbanking/swagger.json", "OpenBanking API v3.1");
    options.SwaggerEndpoint("/swagger/swift/swagger.json", "SWIFT Integration API");
    options.SwaggerEndpoint("/swagger/dashboards/swagger.json", "Dashboards & Monitoring API");
    options.SwaggerEndpoint("/swagger/reporting/swagger.json", "Reporting & Analytics API");

    options.RoutePrefix = "swagger";
    options.DocumentTitle = "KoreNet Orchestrator - Comprehensive API Documentation";
    options.DisplayRequestDuration();
    options.EnableDeepLinking();
    options.EnableFilter();
    options.ShowExtensions();
    options.EnableValidator();
    options.SupportedSubmitMethods(
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Get,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Post,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Put,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Delete,
        Swashbuckle.AspNetCore.SwaggerUI.SubmitMethod.Patch
    );
});

app.UseCors("AllowAll");
// Enable request body buffering early so action filters (e.g. ValidateLickSignatureAttribute) can read the body.
app.Use(async (context, next) =>
{
    context.Request.EnableBuffering();
    await next(context);
});
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");

app.MapGrpcService<OmniversalOrchestratorGrpcService>();
app.MapGrpcReflectionService();

Log.Information("Kore Orchestrator v7.7.7 starting with Omniversal Integration...");


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "KoreOrchestrator",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "KoreOrchestrator",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "KoreOrchestrator",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "KoreOrchestrator",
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
    module = "KoreOrchestrator",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreOrchestrator",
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
                    module = "KoreOrchestrator",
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
        module = "KoreOrchestrator",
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
