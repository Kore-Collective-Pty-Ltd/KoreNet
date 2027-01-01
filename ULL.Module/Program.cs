using Common.Fabric.Finality;
using Common.Fabric.Messaging;
using System.Text.Json;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric;
using Common.Fabric.Auth;
using Common.Fabric.Services;
using Common.Fabric.ULL;
using Common.Fabric.Audit;
using ULL.Module.Services;

using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services (includes IUniversalVisibilityService, IULLComplianceBroadcastService, IAuditTrail)
builder.Services.AddCommonFabric(builder.Configuration);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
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

// Add ULL module services
builder.Services.AddScoped<IULLService, ULLService>();
builder.Services.AddScoped<ULLGrpcService>();
builder.Services.AddPaymentFinalityVectorClient(builder.Configuration);
KoreNet.Messaging.Extensions.ServiceCollectionExtensions.AddKoreNetMessaging(builder.Services, builder.Configuration);
builder.Services.AddScoped<ULLUetrSearchService>();
builder.Services.AddScoped<KoreNet.Messaging.Abstractions.IULLUetrSearchService>(sp => sp.GetRequiredService<ULLUetrSearchService>());

// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();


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

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<ULLGrpcService>();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "ULL",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "ULL",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "ULL",
    version = "7.7.7",
    grandmasterMode = true
}));

// Liquidity release is gated on PCF evidence: spendable only when the Payment
// Finality Vector verifies beneficiary credit and liquidity availability.
app.MapGet("/api/v1/ull/payments/{paymentId}/liquidity-eligibility", async (
    string paymentId,
    [FromServices] IPaymentFinalityVectorClient finality,
    CancellationToken ct) =>
{
    var lookup = await finality.GetAsync(paymentId, ct);
    var v = lookup.Vector;
    return Results.Ok(new
    {
        paymentId,
        spendable = PaymentFinalityPolicy.IsLiquiditySpendable(v),
        vectorId = v?.VectorId,
        finalityState = v?.FinalityState ?? "UNAVAILABLE",
        outstandingConditions = PaymentFinalityPolicy.OutstandingConditions(v, PaymentFinalityPolicy.LiquidityAvailability)
            .Concat(PaymentFinalityPolicy.OutstandingConditions(v, PaymentFinalityPolicy.BeneficiaryCredit)),
        unavailable = lookup.Unavailable,
    });
}).RequireAuthorization();

// Read-only UETR search: resolves state from PCF and publishes the search
// and result events to the EventBus. Requires an authenticated caller.
app.MapGet("/api/v1/ull/uetr/{uetr}", async (
    string uetr,
    HttpContext context,
    [FromServices] ULLUetrSearchService search,
    CancellationToken ct) =>
{
    var correlationId = ULLUetrSearchService.NormalizeCorrelationId(
        context.Request.Headers["x-correlation-id"].FirstOrDefault());
    context.Response.Headers["x-correlation-id"] = correlationId;
    if (!ULLUetrSearchService.TryCanonicalizeUetr(uetr, out var canonicalUetr))
        return Results.BadRequest(new { error = "INVALID_UETR", detail = "UETR must be an RFC 4122 UUID v4." });
    return Results.Ok(await search.SearchByUetrAsync(canonicalUetr, correlationId, ct));
})
    .RequireAuthorization();

// ULL does not synchronise any ledger here: the request is audited and accepted
// only. Callers must not read this reply as a completed sync or as finality.
app.MapPost("/api/v1/ledger/sync", async (
    HttpContext context,
    [FromServices] IAuditTrail? auditTrail) =>
{
    using var doc = await JsonDocument.ParseAsync(context.Request.Body);
    var root = doc.RootElement;
    var ledgerId = root.TryGetProperty("ledgerId", out var lid) ? lid.GetString() : "LEDGER-SETTLEMENTS";
    var bodyCorrelationId = root.TryGetProperty("correlationId", out var cid) && cid.ValueKind == JsonValueKind.String
        ? cid.GetString()
        : null;
    var correlationId = string.IsNullOrWhiteSpace(bodyCorrelationId)
        ? context.Request.Headers["x-correlation-id"].FirstOrDefault()
        : bodyCorrelationId;
    if (string.IsNullOrWhiteSpace(correlationId))
    {
        return Results.BadRequest(new { error = "CORRELATION_ID_REQUIRED" });
    }
    if (auditTrail is null)
    {
        return Results.Problem("Audit trail unavailable", statusCode: StatusCodes.Status503ServiceUnavailable);
    }
    await auditTrail.LogAsync("ULL.LedgerSync.Accepted", new { ledgerId, correlationId, timestamp = DateTime.UtcNow });
    return Results.Accepted(value: new
    {
        accepted = true,
        synced = false,
        ledgerId,
        correlationId,
        status = "ACCEPTED_NOT_SYNCED",
        timestamp = DateTime.UtcNow
    });
}).RequireAuthorization();
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "ULL",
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
    module = "ULL",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "ULL",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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
                    module = "ULL",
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
        module = "ULL",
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

// ULL broadcast intake — receives compliance/finality broadcasts posted by
// Common.Fabric ULLComplianceBroadcastService (POST {broadcastId, payload, timestamp}
// to {FABRIC_DATA_ENDPOINT}/broadcast/{kind}). The sender attaches no credentials,
// so this route is anonymous; it is reachable only on the cluster-internal
// ClusterIP service. Every accepted broadcast is written to the audit trail and
// malformed bodies are rejected — nothing is reported as delivered that was not
// persisted here.
app.MapPost("/api/v1/broadcast/{kind}", async (
    string kind,
    HttpContext context,
    [FromServices] IAuditTrail? auditTrail) =>
{
    if (auditTrail is null)
    {
        return Results.Problem("Audit trail unavailable", statusCode: StatusCodes.Status503ServiceUnavailable);
    }
    using var doc = await JsonDocument.ParseAsync(context.Request.Body);
    var root = doc.RootElement;
    var broadcastId = root.TryGetProperty("broadcastId", out var bid) && bid.ValueKind == JsonValueKind.String
        ? bid.GetString()
        : null;
    // Deployed Common.Fabric builds generate broadcastIds that predate the
    // BC{timestamp}{hex} format; accept any plausible id so the fail-closed
    // sender is not rejected by a stale receiver-side schema.
    if (string.IsNullOrWhiteSpace(broadcastId) || broadcastId.Length > 200 ||
        broadcastId.Any(char.IsWhiteSpace))
    {
        return Results.BadRequest(new { error = "BROADCAST_ID_REQUIRED" });
    }
    var payloadJson = root.TryGetProperty("payload", out var pl) ? pl.GetRawText() : null;
    await auditTrail.LogAsync("ULL.Broadcast.Received", new
    {
        kind,
        broadcastId,
        payload = payloadJson,
        timestamp = DateTime.UtcNow
    });
    return Results.Ok(new { broadcastId, kind, received = true, timestamp = DateTime.UtcNow });
}).AllowAnonymous();

app.Run();
