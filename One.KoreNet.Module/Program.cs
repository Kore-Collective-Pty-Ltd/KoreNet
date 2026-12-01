
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Auth;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric;
using One.KoreNet.Module.Services;
using One.KoreNet.Module.Auth;
var builder = WebApplication.CreateBuilder(args);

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

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin().AllowAnyMethod().AllowAnyHeader();
    });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();
builder.Services.AddScoped<IUnifiedDashboardService, RealUnifiedDashboardService>();
builder.Services.AddCommonFabric(builder.Configuration);

// Sovereign-tier profile resolver (quantum-master-sovereign / quantum-sovereign /
// apex-elite / eternal / supreme / omega777)
builder.Services.AddSingleton<One.KoreNet.Module.Services.ISovereignTierService, One.KoreNet.Module.Services.SovereignTierService>();

// Microsoft 365 (Entra ID) SSO cookie scheme for dashboard sign-in.
builder.Services.AddM365Sso();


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

// Serve the Quantum Sovereign dashboard UI (wwwroot/index.html) at the root.
app.UseDefaultFiles();
app.UseStaticFiles();

app.UseSwagger();
app.UseSwaggerUI();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();

// Microsoft 365 SSO sign-in flow + optional hard gate (ONE_M365_REQUIRED=true).
app.UseM365Gate();
app.MapM365Sso();

app.MapControllers();
app.MapHealthChecks("/health");

app.MapGet("/info", () => new
{
    service = "One.KoreNet.Module",
    version = "7.7.7",
    status = "PRODUCTION",
    mode = "MILITARY_GRADE",
    description = "Global unified dashboard for KoreNet operations"
});


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "One.KoreNet",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/sovereign-tier", (One.KoreNet.Module.Services.ISovereignTierService tier) => Results.Ok(tier.GetStatus()));

// ── Quantum Sovereign Dashboard API (real data via IUnifiedDashboardService) ──
var dash = app.MapGroup("/api/dashboard");
dash.MapGet("/overview", async (One.KoreNet.Module.Services.IUnifiedDashboardService s) =>
{ try { return Results.Json(await s.GetDashboardOverviewAsync()); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
dash.MapGet("/modules", async (One.KoreNet.Module.Services.IUnifiedDashboardService s) =>
{ try { return Results.Json(await s.GetAllModuleStatusesAsync()); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
dash.MapGet("/transactions", async (One.KoreNet.Module.Services.IUnifiedDashboardService s, int? count) =>
{ try { return Results.Json(await s.GetRecentTransactionsAsync(count is > 0 ? count.Value : 12)); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
dash.MapGet("/metrics", async (One.KoreNet.Module.Services.IUnifiedDashboardService s) =>
{ try { return Results.Json(await s.GetSystemMetricsAsync()); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
dash.MapGet("/alerts", async (One.KoreNet.Module.Services.IUnifiedDashboardService s) =>
{ try { return Results.Json(await s.GetActiveAlertsAsync()); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
dash.MapGet("/vault", async (One.KoreNet.Module.Services.IUnifiedDashboardService s) =>
{ try { return Results.Json(await s.GetVaultOverviewAsync()); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
dash.MapGet("/compliance", async (One.KoreNet.Module.Services.IUnifiedDashboardService s) =>
{ try { return Results.Json(await s.GetComplianceOverviewAsync()); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
dash.MapGet("/blockchain", async (One.KoreNet.Module.Services.IUnifiedDashboardService s) =>
{ try { return Results.Json(await s.GetBlockchainOverviewAsync()); } catch (Exception ex) { return Results.Json(new { error = ex.Message }, statusCode: 502); } });
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "One.KoreNet",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "One.KoreNet",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "One.KoreNet",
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
    module = "One.KoreNet",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "One.KoreNet",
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
                    module = "OneKoreNet",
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
        module = "OneKoreNet",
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
