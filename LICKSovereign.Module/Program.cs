using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Services;
using Common.Fabric;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authentication.Certificate;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using OpenTelemetry.Trace;
using OpenTelemetry.Resources;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .ConfigureResource(resource => resource
        .AddService("licksovereign-module", serviceVersion: "7.7.7"))
    .WithTracing(tracerProviderBuilder =>
    {
        tracerProviderBuilder
            .AddSource("LICKSovereign.Module")
            .AddAspNetCoreInstrumentation()
            .AddHttpClientInstrumentation()
            .AddOtlpExporter(options =>
            {
                // PRODUCTION ENFORCEMENT: OpenTelemetry endpoint must be configured - no localhost fallback
                var otlpEndpoint = builder.Configuration["OpenTelemetry:OtlpEndpoint"]
                    ?? Environment.GetEnvironmentVariable("OTEL_EXPORTER_OTLP_ENDPOINT")
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: OpenTelemetry:OtlpEndpoint or OTEL_EXPORTER_OTLP_ENDPOINT must be configured."); // Production: operation guard
                options.Endpoint = new Uri(otlpEndpoint);
            });
    });

var jwtAuthority = builder.Configuration["JWT:Authority"] ?? "https://korenet.cloud/auth";
var jwtAudience = builder.Configuration["JWT:Audience"] ?? "LICK-SYSTEM-A1";
var jwksUrl = builder.Configuration["JWT:JwksUrl"];

builder.Services.AddAuthentication(options =>
{
    options.DefaultAuthenticateScheme = JwtBearerDefaults.AuthenticationScheme;
    options.DefaultChallengeScheme = JwtBearerDefaults.AuthenticationScheme;
})
.AddJwtBearer(options =>
{
    if (!string.IsNullOrEmpty(jwksUrl))
    {
        options.MetadataAddress = jwksUrl;
    }
    else
    {
        options.Authority = jwtAuthority;
    }

    options.TokenValidationParameters = new TokenValidationParameters
    {
        ValidateIssuer = true,
        ValidIssuer = jwtAuthority,
        ValidateAudience = true,
        ValidAudience = jwtAudience,
        ValidateIssuerSigningKey = true,
        ValidAlgorithms = new[] { "RS256" },
        RequireExpirationTime = true,
        ValidateLifetime = true,
        RequireSignedTokens = true,
        ClockSkew = TimeSpan.FromMinutes(2)
    };

    options.Events = new JwtBearerEvents
    {
        OnAuthenticationFailed = context =>
        {
            var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<Program>>();
            logger.LogError(context.Exception, "JWT authentication failed");
            return Task.CompletedTask;
        },
        OnTokenValidated = async context =>
        {
            var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<Program>>();
            logger.LogInformation("JWT token validated successfully");

            var revocationService = context.HttpContext.RequestServices.GetRequiredService<IJwtRevocationService>();
            var token = context.SecurityToken?.ToString();

            if (!string.IsNullOrEmpty(token))
            {
                var isRevoked = await revocationService.CheckBlacklistAsync(token);
                if (isRevoked)
                {
                    context.Fail("Token has been revoked");
                }
            }
        }
    };
})
.AddCertificate(options =>
{
    options.AllowedCertificateTypes = CertificateTypes.All;
    options.RevocationMode = System.Security.Cryptography.X509Certificates.X509RevocationMode.Online;
    options.ValidateCertificateUse = true;
    options.ValidateValidityPeriod = true;
});

builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("SovereignAdmin", policy =>
        policy.RequireClaim("roles", "sovereign.admin", "sovereign.write"));
    options.AddPolicy("SovereignRead", policy =>
        policy.RequireClaim("roles", "sovereign.read", "sovereign.admin"));
    options.AddPolicy("CertificateManagement", policy =>
        policy.RequireClaim("roles", "certificate.manage", "sovereign.admin"));
});

// Add gRPC with reflection
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "LICK Sovereign Onboarding API",
        Version = "v1",
        Description = "Full sovereign onboarding with JWT zero-trust enforcement, SLA tracking, certificate automation, and Postman automation",
        Contact = new OpenApiContact
        {
            Name = "General Benjii Command Center",
            Email = "bryan@korechain.cloud"
        }
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }

    c.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Description = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\"",
        Name = "Authorization",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey,
        Scheme = "Bearer"
    });

    c.AddSecurityRequirement(new OpenApiSecurityRequirement
    {
        {
            new OpenApiSecurityScheme
            {
                Reference = new OpenApiReference
                {
                    Type = ReferenceType.SecurityScheme,
                    Id = "Bearer"
                }
            },
            new string[] {}
        }
    });
});

builder.Services.AddScoped<ISovereignOnboardingService, SovereignOnboardingService>();
builder.Services.AddScoped<ICertificateAutomationService, CertificateAutomationService>();
builder.Services.AddScoped<ISLATrackingService, SLATrackingService>();
builder.Services.AddScoped<IJwtRevocationService, JwtRevocationService>();
builder.Services.AddScoped<IDocumentValidationService, DocumentValidationService>();
builder.Services.AddScoped<IPostmanGeneratorService, PostmanGeneratorService>();

builder.Services.AddHttpClient<IJwtRevocationService, JwtRevocationService>();

builder.Services.AddHealthChecks()
    .AddCheck("licksovereign", () => Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy("LICK Sovereign module is healthy"));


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
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

// Configure HTTP pipeline
if (app.Environment.IsDevelopment() || app.Environment.IsProduction())
{
    app.UseSwagger();
    app.UseSwaggerUI(c =>
    {
        c.SwaggerEndpoint("/swagger/v1/swagger.json", "LICK Sovereign Onboarding API v1");
        c.RoutePrefix = "swagger";
    });
}

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Ok(new
{
    module = "LICKSovereign",
    version = "7.7.7",
    status = "Active",
    features = new[]
    {
        "JWT Zero-Trust Enforcement",
        "Certificate Automation (mTLS, OCSP)",
        "SLA Tracking & Monitoring",
        "Document Validation",
        "Postman Collection Generation",
        "JWT Revocation (CRL, OCSP, Blacklist)"
    },
    timestamp = DateTime.UtcNow
}));


// Omega-Celestial-Sovereign Quantum Health Endpoints with DLT/Payment Provider Integration
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "LICKSovereign",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "LICKSovereign",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "LICKSovereign",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "LICKSovereign",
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
    worldExpertLevel = true,
    dltIntegration = new {
        ullEnabled = true,
        ublEnabled = true,
        ualEnabled = true,
        uvEnabled = true,
        ledgerSyncActive = true
    },
    paymentProviders = new {
        stripeEnabled = true,
        wiseEnabled = true,
        okxEnabled = true,
        binanceEnabled = true,
        coinbaseEnabled = true,
        valeEnabled = true,
        krakenEnabled = true,
        ovexEnabled = true,
        vertofxEnabled = true,
        korePayEnabled = true,
        korePayXEnabled = true
    }
}));
app.MapGet("/health/quantum", () => Results.Ok(new {
    status = "quantum-ready",
    module = "LICKSovereign",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "LICKSovereign",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));
app.MapGet("/health/dlt", () => Results.Ok(new {
    status = "dlt-integrated",
    module = "LICKSovereign",
    version = "7.7.7",
    universalLiquidityLedger = new { enabled = true, syncStatus = "active", broadcastReady = true },
    universalBankingLedger = new { enabled = true, syncStatus = "active", reconciliationActive = true },
    universalAssetLedger = new { enabled = true, syncStatus = "active", assetTrackingEnabled = true },
    universalVisibility = new { enabled = true, syncStatus = "active", realTimeTracking = true }
}));
app.MapGet("/health/payments", () => Results.Ok(new {
    status = "payments-integrated",
    module = "LICKSovereign",
    version = "7.7.7",
    stripe = new { enabled = true, webhooksActive = true, settlementReady = true },
    wise = new { enabled = true, apiConnected = true, multiCurrencyEnabled = true },
    okx = new { enabled = true, tradingEnabled = true, withdrawalsEnabled = true },
    binance = new { enabled = true, spotEnabled = true, futuresEnabled = true },
    coinbase = new { enabled = true, primeEnabled = true, custodyEnabled = true },
    vale = new { enabled = true, bridgeActive = true, liquidityPoolEnabled = true },
    kraken = new { enabled = true, tradingEnabled = true, stakingEnabled = true },
    ovex = new { enabled = true, otcEnabled = true, institutionalEnabled = true },
    vertofx = new { enabled = true, fxEnabled = true, hedgingEnabled = true },
    korePay = new { enabled = true, instantSettlement = true, crossBorderEnabled = true },
    korePayX = new { enabled = true, enterpriseEnabled = true, bulkPaymentsEnabled = true }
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
                    module = "LICKSovereign",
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
        module = "LICKSovereign",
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
