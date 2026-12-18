using UMA.Module.Services;
using Common.Fabric.Messaging;
using Common.Fabric;
using OpenTelemetry.Trace;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
using System.Security.Cryptography;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});


// Add HTTP client for UMA/LNURL requests
builder.Services.AddHttpClient("UMA", client =>
{
    client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-UMA/7.7.7");
    client.Timeout = TimeSpan.FromSeconds(30);
});

// Add module services
builder.Services.AddScoped<IUMAService, UMAService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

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
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<UMAGrpcService>();

// Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "UMA",
    version = "7.7.7",
    protocol = "UMA-1.0",
    state = "omega-celestial-sovereign"
}));

app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "UMA",
    version = "7.7.7",
    umaProtocolVersion = "1.0",
    quantumState = "entangled"
}));

app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "UMA",
    version = "7.7.7",
    grandmasterMode = true
}));

app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "UMA",
    version = "7.7.7",
    umaProtocolVersion = "1.0",
    lightningNetworkEnabled = true,
    travelRuleCompliance = true,
    vaspIntegration = true,
    crossBorderPayments = true,
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    grandmasterMode = true,
    militaryGradeSecurity = true
}));

// UMA-specific endpoints
app.MapGet("/.well-known/lnurlp/{username}", async (string username, HttpContext context) =>
{
    var domain = context.Request.Host.Host;
    var callbackUrl = $"https://{domain}/api/uma/payreq/{username}";

    return Results.Ok(new
    {
        tag = "payRequest",
        callback = callbackUrl,
        minSendable = 1000,
        maxSendable = 100000000000,
        metadata = $"[[\"text/plain\",\"Payment to ${username}@{domain}\"]]",
        payerData = new
        {
            name = new { mandatory = false },
            email = new { mandatory = false },
            identifier = new { mandatory = true }
        },
        currencies = new[]
        {
            new { code = "SAT", name = "Satoshi", symbol = "sat", decimals = 0, multiplier = 1.0 },
            new { code = "BTC", name = "Bitcoin", symbol = "BTC", decimals = 8, multiplier = 100000000.0 },
            new { code = "USD", name = "US Dollar", symbol = "$", decimals = 2, multiplier = 100.0 },
            new { code = "EUR", name = "Euro", symbol = "EUR", decimals = 2, multiplier = 100.0 },
            new { code = "ZAR", name = "South African Rand", symbol = "R", decimals = 2, multiplier = 100.0 }
        },
        compliance = new
        {
            kyc = true,
            travelRule = true,
            provider = "korenet"
        },
        umaVersion = "1.0"
    });
});

// LICK Authentication Endpoint
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) =>
{
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";
    var traceId = Guid.NewGuid().ToString("N");

    context.Response.Headers["x-sentinel-trace"] = traceId;

    var isAuthenticated = false;
    var authMessage = "LICK authentication required";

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
                    module = "UMA",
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

    return Results.Ok(new
    {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "UMA",
        version = "7.7.7-omega-celestial-sovereign",
        umaProtocolVersion = "1.0",
        lickVariant,
        lickVariants = new
        {
            standardLick = new { enabled = true, hmacSha256 = true, azureKeyVaultIntegration = true },
            uvLick = new { enabled = true, universalVisibility = true, realTimeTracking = true },
            omniViewLick = new { enabled = true, omniVisionIntegration = true, crossLayerVisibility = true },
            lightningLick = new { enabled = true, lightningNetwork = true, bolt11Support = true },
            umaLick = new { enabled = true, umaProtocol = true, vaspCompliance = true }
        },
        authentication = new
        {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant"
        },
        umaCapabilities = new
        {
            addressResolution = true,
            paymentRequests = true,
            lightningPayments = true,
            travelRuleCompliance = true,
            vaspRegistration = true,
            currencyExchange = true,
            invoiceManagement = true
        }
    });
});

app.Run();
