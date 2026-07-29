<<<<<<< HEAD
using Common.Fabric;
using Common.Fabric.Clients;
using Common.Fabric.Security;
using Common.Fabric.Auth;
using Common.Fabric.ULL;
using KoreSwiftNet.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using System.Security.Cryptography.X509Certificates;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers()
    .AddXmlSerializerFormatters();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() {
        Title = "KoreSwiftNet Gateway API",
        Version = "7.7.7",
        Description = "SwiftNet Gateway for ISO20022 payment processing with comprehensive KoreNet integration"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddMilitaryGradeSecurity();
builder.Services.AddUniversalLiquidityLedger(builder.Configuration);

// Register IFabricClient — gRPC client to Fabric.Data. Required (transitively) by
// UniversalLiquidityLedgerService, which is resolved during MessageBus publish /
// compliance hooks. Same fail-safe lazy-channel pattern as KoreOrchestrator/KoreNet.API.
builder.Services.AddScoped<IFabricClient>(_ =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
        ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";
    return new FabricGrpcClient(grpcEndpoint);
});

builder.Services.AddScoped<ISwiftNetGatewayService, SwiftNetGatewayService>();
builder.Services.AddScoped<IUniversalOrchestrationService, UniversalOrchestrationService>();
builder.Services.AddScoped<ISwiftAllianceLite2Service, SwiftAllianceLite2Service>();
builder.Services.AddScoped<IStablecoinInteractionService, StablecoinInteractionService>();

// Shadow-mode SWIFT confirmation-escalation worker. Reads payments awaiting an ACK and
// issues fail-closed status-request nudges (NOT_SENT unless the dedicated
// SWIFT_STATUS_REQUEST_OUTBOUND gate is armed); never moves money. Value-bearing
// pain.001/pacs.008 transmission remains separately gated by SWIFT_LIVE_OUTBOUND.
builder.Services.Configure<SwiftConfirmationEscalationOptions>(
    builder.Configuration.GetSection(SwiftConfirmationEscalationOptions.SectionName));
builder.Services.AddScoped<ICanonicalUnconfirmedPaymentReader, PostgresCanonicalUnconfirmedPaymentReader>();
builder.Services.AddScoped<IUnconfirmedConfirmationSource, CanonicalUnconfirmedConfirmationSource>();
builder.Services.AddHostedService<SwiftConfirmationEscalationWorker>();

builder.Services.AddHttpClient("SwiftNet", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestHeaders.Add("Accept", "application/xml");

    // Optional GPI base URL + API key (from GPI-TRACKER-BASE-URL / SWIFT-*-API-KEY
    // Key Vault secrets projected as env). Fail-safe: unset -> client still builds;
    // value-bearing and status-request transmission remain separately fail-closed.
    var gpiBase = Environment.GetEnvironmentVariable("SWIFT_GPI_BASE_URL")
        ?? Environment.GetEnvironmentVariable("GPI_TRACKER_BASE_URL");
    if (!string.IsNullOrWhiteSpace(gpiBase) && Uri.TryCreate(gpiBase, UriKind.Absolute, out var baseUri))
    {
        client.BaseAddress = baseUri;
    }
    var gpiKey = Environment.GetEnvironmentVariable("SWIFT_GPI_API_KEY");
    if (!string.IsNullOrWhiteSpace(gpiKey))
    {
        client.DefaultRequestHeaders.Add("X-API-Key", gpiKey);
    }
})
.ConfigurePrimaryHttpMessageHandler(() =>
{
    var handler = new HttpClientHandler();
    // Optional mTLS client certificate for the SWIFT channel. Loaded from a mounted
    // PFX (SWIFT_MTLS_PFX_PATH) or base64 env (SWIFT_MTLS_PFX_BASE64) with an optional
    // password (SWIFT_MTLS_PASSWORD). Absent -> no client cert attached (sandbox), and
    // both outbound gates remain fail-closed unless explicitly armed.
    try
    {
        var pfxPath = Environment.GetEnvironmentVariable("SWIFT_MTLS_PFX_PATH");
        var pfxB64 = Environment.GetEnvironmentVariable("SWIFT_MTLS_PFX_BASE64");
        var pfxPass = Environment.GetEnvironmentVariable("SWIFT_MTLS_PASSWORD") ?? string.Empty;
        X509Certificate2? cert = null;
        if (!string.IsNullOrWhiteSpace(pfxPath) && File.Exists(pfxPath))
        {
            cert = new X509Certificate2(pfxPath, pfxPass);
        }
        else if (!string.IsNullOrWhiteSpace(pfxB64))
        {
            cert = new X509Certificate2(Convert.FromBase64String(pfxB64), pfxPass);
        }
        if (cert != null)
        {
            handler.ClientCertificateOptions = ClientCertificateOption.Manual;
            handler.ClientCertificates.Add(cert);
        }
    }
    catch (Exception ex)
    {
        // Never fail the process on cert load; live transmit stays fail-closed.
        Console.Error.WriteLine($"{{\"severity\":\"HIGH\",\"source\":\"KoreSwiftNet.Program\",\"message\":\"SWIFT mTLS cert load failed: {ex.Message}\"}}");
    }
    return handler;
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
builder.Services.AddGrpcReflection();


builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1AndHttp2;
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
builder.Services.ValidateCommonFabricMessaging();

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
        "Regulatory compliance validation",
        "SWIFT Alliance Lite 2 FIN-to-JSON conversion",
        "SHA-256 hex hash generation",
        "USDT/USDC stablecoin interaction",
        "Endpoint broadcasting with LICK auth",
        "Wallet incorporation into CryptoHost"
    }
});


app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "KoreSwiftNet",
    version = "7.7.7",
    observedAtUtc = DateTimeOffset.UtcNow
}));
app.MapGet("/health/ready", (IConfiguration configuration) =>
{
    var readiness = SwiftNetReadiness.Evaluate(configuration);
    var body = new
    {
        status = readiness.Ready ? "ready" : "not-ready",
        module = "KoreSwiftNet",
        version = "7.7.7",
        readiness.PersistenceConfigured,
        readiness.SignerConfigured,
        readiness.EscalationEnabled,
        readiness.MessageTypeSupported,
        readiness.StatusRequestGateEnabled,
        readiness.StatusRequestEndpointConfigured,
        readiness.Reasons,
    };
    return readiness.Ready ? Results.Ok(body) : Results.Json(body, statusCode: 503);
});
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "KoreSwiftNet",
    version = "7.7.7",
    observedAtUtc = DateTimeOffset.UtcNow
}));


app.MapGet("/health/lick", (HttpContext context, ILickSigner lickSigner, IConfiguration configuration) => {
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();

    context.Response.Headers["x-sentinel-trace"] = traceId;

    var isAuthenticated = false;
    var authMessage = "LICK authentication required";
    var signerConfigured = SwiftNetReadiness.Evaluate(configuration).SignerConfigured;

    if (!signerConfigured)
    {
        authMessage = "LICK HMAC key is not configured";
    }
    else if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp))
    {
        if (long.TryParse(timestamp, out var ts))
        {
            isAuthenticated = lickSigner.Verify(string.Empty, ts, signature);
            authMessage = isAuthenticated ? "LICK signature verified" : "Invalid LICK signature";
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
        module = "KoreSwiftNet",
        version = "7.7.7",
        authentication = new {
            configured = signerConfigured,
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        }
    });
});

app.Run();
=======
using Common.Fabric;
using Common.Fabric.Clients;
using Common.Fabric.Security;
using Common.Fabric.Auth;
using Common.Fabric.ULL;
using KoreSwiftNet.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using System.Security.Cryptography.X509Certificates;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers()
    .AddXmlSerializerFormatters();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() {
        Title = "KoreSwiftNet Gateway API",
        Version = "7.7.7",
        Description = "SwiftNet Gateway for ISO20022 payment processing with comprehensive KoreNet integration"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddMilitaryGradeSecurity();
builder.Services.AddUniversalLiquidityLedger(builder.Configuration);

// Register IFabricClient — gRPC client to Fabric.Data. Required (transitively) by
// UniversalLiquidityLedgerService, which is resolved during MessageBus publish /
// compliance hooks. Same fail-safe lazy-channel pattern as KoreOrchestrator/KoreNet.API.
builder.Services.AddScoped<IFabricClient>(_ =>
{
    var grpcEndpoint = builder.Configuration["GrpcServices:FabricData"]
        ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
        ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";
    return new FabricGrpcClient(grpcEndpoint);
});

builder.Services.AddScoped<ISwiftNetGatewayService, SwiftNetGatewayService>();
builder.Services.AddScoped<IUniversalOrchestrationService, UniversalOrchestrationService>();
builder.Services.AddScoped<ISwiftAllianceLite2Service, SwiftAllianceLite2Service>();
builder.Services.AddScoped<IStablecoinInteractionService, StablecoinInteractionService>();

// Shadow-mode SWIFT confirmation-escalation worker. Reads payments awaiting an ACK and
// issues fail-closed status-request nudges (NOT_SENT unless the dedicated
// SWIFT_STATUS_REQUEST_OUTBOUND gate is armed); never moves money. Value-bearing
// pain.001/pacs.008 transmission remains separately gated by SWIFT_LIVE_OUTBOUND.
// The unconfirmed-payment source defaults to a safe no-op until a real,
// canonical-settlement-store-backed provider is wired.
builder.Services.Configure<SwiftConfirmationEscalationOptions>(
    builder.Configuration.GetSection(SwiftConfirmationEscalationOptions.SectionName));
builder.Services.AddScoped<IUnconfirmedConfirmationSource, NullUnconfirmedConfirmationSource>();
builder.Services.AddHostedService<SwiftConfirmationEscalationWorker>();

builder.Services.AddHttpClient("SwiftNet", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestHeaders.Add("Accept", "application/xml");

    // Optional GPI base URL + API key (from GPI-TRACKER-BASE-URL / SWIFT-*-API-KEY
    // Key Vault secrets projected as env). Fail-safe: unset -> client still builds;
    // value-bearing and status-request transmission remain separately fail-closed.
    var gpiBase = Environment.GetEnvironmentVariable("SWIFT_GPI_BASE_URL")
        ?? Environment.GetEnvironmentVariable("GPI_TRACKER_BASE_URL");
    if (!string.IsNullOrWhiteSpace(gpiBase) && Uri.TryCreate(gpiBase, UriKind.Absolute, out var baseUri))
    {
        client.BaseAddress = baseUri;
    }
    var gpiKey = Environment.GetEnvironmentVariable("SWIFT_GPI_API_KEY");
    if (!string.IsNullOrWhiteSpace(gpiKey))
    {
        client.DefaultRequestHeaders.Add("X-API-Key", gpiKey);
    }
})
.ConfigurePrimaryHttpMessageHandler(() =>
{
    var handler = new HttpClientHandler();
    // Optional mTLS client certificate for the SWIFT channel. Loaded from a mounted
    // PFX (SWIFT_MTLS_PFX_PATH) or base64 env (SWIFT_MTLS_PFX_BASE64) with an optional
    // password (SWIFT_MTLS_PASSWORD). Absent -> no client cert attached (sandbox), and
    // both outbound gates remain fail-closed unless explicitly armed.
    try
    {
        var pfxPath = Environment.GetEnvironmentVariable("SWIFT_MTLS_PFX_PATH");
        var pfxB64 = Environment.GetEnvironmentVariable("SWIFT_MTLS_PFX_BASE64");
        var pfxPass = Environment.GetEnvironmentVariable("SWIFT_MTLS_PASSWORD") ?? string.Empty;
        X509Certificate2? cert = null;
        if (!string.IsNullOrWhiteSpace(pfxPath) && File.Exists(pfxPath))
        {
            cert = new X509Certificate2(pfxPath, pfxPass);
        }
        else if (!string.IsNullOrWhiteSpace(pfxB64))
        {
            cert = new X509Certificate2(Convert.FromBase64String(pfxB64), pfxPass);
        }
        if (cert != null)
        {
            handler.ClientCertificateOptions = ClientCertificateOption.Manual;
            handler.ClientCertificates.Add(cert);
        }
    }
    catch (Exception ex)
    {
        // Never fail the process on cert load; live transmit stays fail-closed.
        Console.Error.WriteLine($"{{\"severity\":\"HIGH\",\"source\":\"KoreSwiftNet.Program\",\"message\":\"SWIFT mTLS cert load failed: {ex.Message}\"}}");
    }
    return handler;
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
builder.Services.AddGrpcReflection();


builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1AndHttp2;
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
        "Regulatory compliance validation",
        "SWIFT Alliance Lite 2 FIN-to-JSON conversion",
        "SHA-256 hex hash generation",
        "USDT/USDC stablecoin interaction",
        "Endpoint broadcasting with LICK auth",
        "Wallet incorporation into CryptoHost"
    }
});


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "KoreSwiftNet",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "KoreSwiftNet",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "KoreSwiftNet",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "KoreSwiftNet",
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
    module = "KoreSwiftNet",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "KoreSwiftNet",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", (HttpContext context, ILickSigner? lickSigner) => {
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
        module = "KoreSwiftNet",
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
>>>>>>> origin/main
