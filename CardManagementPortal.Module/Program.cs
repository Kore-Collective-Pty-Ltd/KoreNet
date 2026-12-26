using Common.Fabric.Messaging;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.AspNetCore.Rewrite;
using Microsoft.AspNetCore.Mvc;
using Common.Fabric;
using Common.Fabric.Auth;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using CardManagementPortal.Module.Services;
using Fabric.Data;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

// Wire this module to the KoreNet mesh (canonical IMessageBus + Event Hub fan-out).
builder.Services.AddCommonFabric(builder.Configuration);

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


builder.Services.AddCors(options =>
{
    options.AddPolicy("CardPortalPolicy", policy =>
    {
        policy.WithOrigins("https://cards.korenet.cloud")
              .AllowAnyMethod()
              .AllowAnyHeader()
              .AllowCredentials();
    });
});

// JWT Authentication with centralized HMAC validation
// PRODUCTION ENFORCEMENT: Signature validation must always be enabled

builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(options =>
{
    options.DefaultAuthenticateScheme = JwtBearerDefaults.AuthenticationScheme;
    options.DefaultChallengeScheme = JwtBearerDefaults.AuthenticationScheme;
})
.AddJwtBearer(options =>
{
    var jwtSection = builder.Configuration.GetSection("JwtValidation");
    var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
    options.RequireHttpsMetadata = false;
    options.SaveToken = true;

    options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);

    options.Events = new JwtBearerEvents
    {
        OnMessageReceived = context =>
        {
            if (string.IsNullOrEmpty(context.Token))
            {
                context.Token = context.Request.Cookies["korenet_auth"];
            }
            return Task.CompletedTask; // Production: sync completion
        }
    };
});

// PRODUCTION ENFORCEMENT: All API endpoints must be explicitly configured
builder.Services.AddHttpClient("KoreCardAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORECARD_API_URL"] ?? "https://korecard.korenet.cloud");
});

builder.Services.AddHttpClient("KMAAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KMA_API_URL"] ?? "https://kma.korenet.cloud");
});

builder.Services.AddHttpClient("UVAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UV_API_URL"] ?? "https://uv.korenet.cloud");
});

builder.Services.AddHttpClient("QuantumAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["QUANTUM_API_URL"] ?? "https://quantum-handshake.korenet.cloud");
});

builder.Services.AddHttpContextAccessor();

// Register LICK Signer for authentication
builder.Services.AddSingleton<ILickSigner, LickSigner>();

// Register AuditTrail service
builder.Services.AddSingleton<IAuditTrail, ConsoleAuditTrail>();

builder.Services.AddSingleton(sp =>
{
    var configuration = sp.GetRequiredService<IConfiguration>();
    var options = new DefaultAzureCredentialOptions();
    var managedIdentityClientId = configuration["AZURE_CLIENT_ID"];
    if (!string.IsNullOrWhiteSpace(managedIdentityClientId))
    {
        options.ManagedIdentityClientId = managedIdentityClientId;
    }

    var vaultUrl = configuration["KORECONFIGSA_VAULT_URL"]
        ?? "https://koreconfigsa.vault.azure.net/";
    return new SecretClient(new Uri(vaultUrl), new DefaultAzureCredential(options));
});
builder.Services.AddSingleton<ISecretSettingsService, SecretSettingsService>();

// Register Cards-KMA Omniversal Integration Service
// Version 7.7.7 - Genesis Celestial Quantum State with Parallel 80 and 5x Execution Cycles
// Comprehensive cross-integration of cards.korenet.cloud with kma.korenet.cloud
// and the entire KoreNet ecosystem including:
// - ALL 75 LICK variants
// - ALL 30 UV variants
// - 20 card networks (Visa, MasterCard, Amex, Discover, UnionPay, etc.)
// - 120+ KoreNet modules cross-integration
// - 20 blockchain networks, 16 settlement rails, 16 compliance frameworks
// - Automated PDF generation for all card transactions
builder.Services.AddSingleton<ICardsKMAOmniversalIntegrationService, CardsKMAOmniversalIntegrationService>();

builder.Services.AddTransient<CardManagementPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("KoreNetAPI", client =>
{
    var baseUrl = builder.Configuration["KORENET_API_URL"] ?? "https://api.korenet.cloud/api";
    if (!baseUrl.EndsWith("/")) baseUrl += "/";
    client.BaseAddress = new Uri(baseUrl);
})
.AddHttpMessageHandler<CardManagementPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("TierOneTradingAPI", client =>
{
    client.BaseAddress = new Uri("http://tier-one-trading.default.svc.cluster.local/");
    client.Timeout = TimeSpan.FromSeconds(6);
})
.AddHttpMessageHandler<CardManagementPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("BlockchainAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["BLOCKCHAIN_API_URL"] ?? "https://korechain.korenet.cloud");
});

builder.Services.AddHttpClient("OracleAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ORACLE_API_URL"] ?? "https://koreoracle.korenet.cloud");
});

builder.Services.AddHttpClient("SettlementAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SETTLEMENT_API_URL"] ?? "https://settlement.korenet.cloud");
});

builder.Services.AddHttpClient("TreasuryAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["TREASURY_API_URL"] ?? "https://treasury.korenet.cloud");
});

// KCM2 independent oversight -> Treasury Token Control Plane (read-only).
builder.Services.AddHttpClient("TreasuryControlPlane", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["TREASURY_CONTROL_PLANE_URL"] ?? "https://treasury.korenet.cloud");
    client.Timeout = TimeSpan.FromSeconds(15);
});

builder.Services.AddHttpClient("GovernanceAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["GOVERNANCE_API_URL"] ?? "https://governance.korenet.cloud");
});

builder.Services.AddHttpClient("ComplianceAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["COMPLIANCE_API_URL"] ?? "https://compliance.korenet.cloud");
});

builder.Services.AddHttpClient("EscrowAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ESCROW_API_URL"] ?? "https://escrow.korenet.cloud");
});

builder.Services.AddHttpClient("KoreRouterAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREROUTER_API_URL"] ?? "https://korerouter.korenet.cloud");
});

builder.Services.AddHttpClient("KoreNowAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORENOW_API_URL"] ?? "https://korenow.korenet.cloud");
});

builder.Services.AddHttpClient("KoreIDAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREID_API_URL"] ?? "https://koreid.korenet.cloud");
});

builder.Services.AddHttpClient("KorePulseAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREPULSE_API_URL"] ?? "https://korepulse.korenet.cloud");
});

builder.Services.AddHttpClient("CrmPayrollAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["CRM_PAYROLL_API_URL"] ?? "http://crm-portal.default.svc.cluster.local:8080/");
    client.Timeout = TimeSpan.FromSeconds(10);
});
builder.Services.AddScoped<CardManagementPortal.Module.Services.IPayrollReadinessService, CardManagementPortal.Module.Services.PayrollReadinessService>();

builder.Services.AddHttpClient("NcdAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["NCD_API_URL"] ?? "https://ncd.korenet.cloud");
});

builder.Services.AddHttpClient("KoreBankAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREBANK_API_URL"] ?? "https://korebank.korenet.cloud");
});

builder.Services.AddHttpClient("SwiftDashboardAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SWIFT_DASHBOARD_URL"] ?? "https://api.korenet.cloud/swift-dashboard.html");
});

builder.Services.AddHttpClient("UMAAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UMA_API_URL"] ?? "https://uma.korenet.cloud");
});

builder.Services.AddHttpClient("UmaMeAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UMA_ME_URL"] ?? "https://www.uma.me");
});

builder.Services.AddHttpClient("VaultsAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["VAULTS_API_URL"] ?? "https://vaults.korenet.cloud");
});

builder.Services.AddHttpClient("PaymentsAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["PAYMENTS_API_URL"] ?? "https://payments.korenet.cloud");
});

builder.Services.AddHttpClient("CryptoAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["CRYPTO_API_URL"] ?? "https://crypto.korenet.cloud");
});

builder.Services.AddHttpClient("KoreOneAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREONE_API_URL"] ?? "https://koreone.korenet.cloud");
});

foreach (var source in new[]
{
    ("AdminPortalAPI", "ADMIN_PORTAL_URL", "https://admin.korenet.cloud"),
    ("SuperAdminAPI", "SUPERADMIN_URL", "https://superadmin.korenet.cloud"),
    ("KoreAcademyAPI", "KOREACADEMY_URL", "https://academy.korenet.cloud"),
    ("KoreSuiteAPI", "KORE_SUITE_URL", "https://suite.korenet.cloud"),
    ("OnePortalAPI", "ONE_PORTAL_URL", "https://one.korenet.cloud"),
    ("CardsPortalAPI", "CARDS_PORTAL_URL", "https://cards.korenet.cloud"),
    ("CardPairingAPI", "CARDPAIRING_URL", "https://cardpairing.korenet.cloud"),
    ("OmniviewAPI", "OMNIVIEW_URL", "https://omniview.korenet.cloud"),
    ("SettlementsDashboardAPI", "SETTLEMENTS_DASHBOARD_URL", "https://settlements.korenet.cloud"),
    ("ExchangeDashboardAPI", "EXCHANGE_DASHBOARD_URL", "https://exchange.korenet.cloud"),
    ("TradingDashboardAPI", "TRADING_DASHBOARD_URL", "https://trading.korenet.cloud"),
    ("DexDashboardAPI", "DEX_DASHBOARD_URL", "https://dex.korenet.cloud"),
    ("EliteBankAPI", "ELITE_BANK_URL", "https://elite.korenet.cloud"),
    ("MorrisonBankAPI", "MORRISON_BANK_URL", "https://morrison.korenet.cloud"),
    ("Omega777API", "OMEGA777_URL", "https://omega777.korenet.cloud")
})
{
    builder.Services.AddHttpClient(source.Item1, client =>
    {
        client.BaseAddress = new Uri(builder.Configuration[source.Item2] ?? source.Item3);
    });
}

builder.Services.AddHttpClient("PayLockXAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["PAYLOCKX_API_URL"] ?? "https://paylockx.korenet.cloud");
});

builder.Services.AddHttpClient("FraudDetectionAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["FRAUD_API_URL"] ?? "https://card-fraud-detection.korenet.cloud");
});

builder.Services.AddHttpClient("KoreOrchestratorAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREORCHESTRATOR_API_URL"] ?? "https://orchestrator.korenet.cloud");
});

builder.Services.AddHttpClient("KoreNationAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORENATION_API_URL"] ?? "https://korenation.korenet.cloud");
});

builder.Services.AddHttpClient("KoreOracleAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREORACLE_API_URL"] ?? "https://koreoracle.korenet.cloud");
});

builder.Services.AddHttpClient("KoreVaultAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREVAULT_API_URL"] ?? "https://vault.korenet.cloud");
});

builder.Services.AddHttpClient("KorePayAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREPAY_API_URL"] ?? "https://korepay.korenet.cloud");
});

builder.Services.AddHttpClient("KoreTreasuryAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORETREASURY_API_URL"] ?? "https://koretreasury.korenet.cloud");
});

builder.Services.AddHttpClient("KoreLedgerAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORELEDGER_API_URL"] ?? "https://koreledger.korenet.cloud");
});

builder.Services.AddHttpClient("MoneySupplyAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["MONEY_SUPPLY_API_URL"] ?? "http://korenet-akskoreneet-moneysupply.korenet.svc.cluster.local");
});

builder.Services.AddHttpClient("CorridorAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["CORRIDOR_API_URL"] ?? "http://korenet-akskoreneet-corridor-management.korenet.svc.cluster.local");
});

builder.Services.AddHttpClient("TierOneTradingAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["TIER_ONE_TRADING_API_URL"] ?? "http://tier-one-trading.default.svc.cluster.local");
});

builder.Services.AddHttpClient("KoreAuditAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREAUDIT_API_URL"] ?? "https://koreaudit.korenet.cloud");
});

builder.Services.AddHttpClient("KoreBridgeAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREBRIDGE_API_URL"] ?? "https://korebridge.korenet.cloud");
});

builder.Services.AddHttpClient("SwiftBridgeAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SWIFTBRIDGE_API_URL"] ?? "https://swiftbridge.korenet.cloud");
});

builder.Services.AddHttpClient("AtomicSwapAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ATOMICSWAP_API_URL"] ?? "https://atomicswap.korenet.cloud");
});

builder.Services.AddHttpClient("StablecoinAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["STABLECOIN_API_URL"] ?? "https://stablecoin.korenet.cloud");
});

builder.Services.AddHttpClient("KoreDexAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREDEX_API_URL"] ?? "https://koredex.korenet.cloud");
});

builder.Services.AddHttpClient("KoreExchangeAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREEXCHANGE_API_URL"] ?? "https://koreexchange.korenet.cloud");
});

builder.Services.AddHttpClient("SaharaSandsAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SAHARASANDS_API_URL"] ?? "https://sahara.korenet.cloud");
});

builder.Services.AddHttpClient("AfroNexusAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["AFRONEXUS_API_URL"] ?? "https://afronexus.korenet.cloud");
});

builder.Services.AddHttpClient("CommodityHubAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["COMMODITYHUB_API_URL"] ?? "https://commodityhub.korenet.cloud");
});

builder.Services.AddHttpClient("UALAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UAL_API_URL"] ?? "https://ual.korenet.cloud");
});

builder.Services.AddHttpClient("ULLAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ULL_API_URL"] ?? "https://ull.korenet.cloud");
});

builder.Services.AddHttpClient("KoreCardGatewayAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORECARDGATEWAY_API_URL"] ?? "https://korecardgateway.korenet.cloud");
});

builder.Services.AddHttpClient("QuestAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["QUEST_API_URL"] ?? "https://quest.korenet.cloud");
});

builder.Services.AddHttpClient("OneKoreAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ONEKORE_API_URL"] ?? "https://onekore.korenet.cloud");
});

builder.Services.AddHttpClient("KoreHQAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREHQ_API_URL"] ?? "https://korehq.korenet.cloud");
});

builder.Services.AddHttpClient("SentinelAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SENTINEL_API_URL"] ?? "https://sentinel.korenet.cloud");
});

builder.Services.AddHttpClient("KoreGuardAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREGUARD_API_URL"] ?? "https://koreguard.korenet.cloud");
});

builder.Services.AddHttpClient("SmartContractsAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["SMARTCONTRACTS_API_URL"] ?? "https://smartcontracts.korenet.cloud");
});

builder.Services.AddHttpClient("LICKAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["LICK_API_URL"] ?? "https://lick.korenet.cloud");
});

builder.Services.AddHttpClient("KoreISO20022API", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREISO20022_API_URL"] ?? "https://koreiso.korenet.cloud");
});


// CardManagementPortal persistence (PostgreSQL via EF Core) — durable replacement for the former in-memory stores.
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddScoped<ICardManagementPortalService, CardManagementPortalService>();
builder.Services.AddSingleton<IKcmProjectInventoryCatalog, KcmProjectInventoryCatalog>();
builder.Services.AddSingleton<IOmegaFinalHealthService, OmegaFinalHealthService>();

// Fail fast if the canonical mesh IMessageBus wiring got shadowed by a later registration.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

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

var app = builder.Build();

// Startup migration convoy fix (mirrors KoreNet.API): schema application is
// owned out-of-band by the additive, idempotent SQL runner. Startup does NOT
// migrate by default; the gate exists only for deliberately controlled,
// one-instance migration runs (e.g. a fresh database).
var startupMigrationsEnabled = string.Equals(
    Environment.GetEnvironmentVariable("KORENET_STARTUP_MIGRATIONS"),
    "true",
    StringComparison.OrdinalIgnoreCase);
if (startupMigrationsEnabled)
{
    try
    {
        using var scope = app.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        await db.Database.MigrateAsync();
        app.Logger.LogInformation("Startup EF migrations applied (KORENET_STARTUP_MIGRATIONS=true).");
    }
    catch (Exception migrationEx)
    {
        app.Logger.LogError(migrationEx,
            "Startup EF migration failed; schema is owned out-of-band by the idempotent SQL runner.");
    }
}
else
{
    app.Logger.LogInformation(
        "Startup EF migrations skipped. Set KORENET_STARTUP_MIGRATIONS=true on one controlled instance to run them.");
}

// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseMiddleware<CardManagementPortal.Module.Middleware.SecurityHeadersMiddleware>();
app.UseCors("CardPortalPolicy");

// URL rewriting for clean URLs - must run before static files
var rewriteOptions = new RewriteOptions()
    .AddRewrite("^(login)/?$", "login.html", skipRemainingRules: true)
    .AddRewrite("^(activate)/?$", "activate.html", skipRemainingRules: true)
    .AddRewrite("^(portal)/?$", "portal.html", skipRemainingRules: true)
    .AddRewrite("^(dashboard)/?$", "dashboard.html", skipRemainingRules: true)
    .AddRewrite("^(orchestration)/?$", "orchestration.html", skipRemainingRules: true)
    .AddRewrite("^(banking)/?$", "banking.html", skipRemainingRules: true)
    .AddRewrite("^(crypto)/?$", "crypto.html", skipRemainingRules: true)
    .AddRewrite("^(payments)/?$", "payments.html", skipRemainingRules: true)
    .AddRewrite("^(treasury)/?$", "treasury.html", skipRemainingRules: true)
    .AddRewrite("^(settlement)/?$", "settlement.html", skipRemainingRules: true)
    .AddRewrite("^(ops)/?$", "ops.html", skipRemainingRules: true)
    .AddRewrite("^(vaults)/?$", "vaults.html", skipRemainingRules: true)
    .AddRewrite("^(monitoring)/?$", "monitoring.html", skipRemainingRules: true)
    .AddRewrite("^(security)/?$", "security.html", skipRemainingRules: true)
    .AddRewrite("^(verifications)/?$", "verifications.html", skipRemainingRules: true)
    .AddRewrite("^(admin)/?$", "admin.html", skipRemainingRules: true)
    .AddRewrite("^(support)/?$", "support.html", skipRemainingRules: true)
    .AddRewrite("^(client)/?$", "client.html", skipRemainingRules: true)
    .AddRewrite("^(unified)/?$", "unified.html", skipRemainingRules: true)
    .AddRewrite("^(onekore)/?$", "onekore.html", skipRemainingRules: true)
    .AddRewrite("^(benjii)/?$", "benjii.html", skipRemainingRules: true)
    .AddRewrite("^(sentinel)/?$", "sentinel.html", skipRemainingRules: true)
    .AddRewrite("^(bonds)/?$", "bonds.html", skipRemainingRules: true)
    .AddRewrite("^(korechain)/?$", "korechain.html", skipRemainingRules: true)
    .AddRewrite("^(korepay)/?$", "korepay.html", skipRemainingRules: true)
    .AddRewrite("^(sahara)/?$", "sahara.html", skipRemainingRules: true)
    .AddRewrite("^(dex)/?$", "dex.html", skipRemainingRules: true)
    .AddRewrite("^(exchange)/?$", "exchange.html", skipRemainingRules: true)
    .AddRewrite("^(configuration)/?$", "configuration.html", skipRemainingRules: true)
    .AddRewrite("^(secret-settings)/?$", "configuration.html", skipRemainingRules: true)
    .AddRewrite("^(governance)/?$", "governance.html", skipRemainingRules: true)
    .AddRewrite("^(korenation)/?$", "korenation.html", skipRemainingRules: true)
    .AddRewrite("^(omniversal)/?$", "omniversal.html", skipRemainingRules: true)
    .AddRewrite("^(inventory)/?$", "inventory.html", skipRemainingRules: true)
    .AddRewrite("^(cryptohost)/?$", "cryptohost.html", skipRemainingRules: true)
    .AddRewrite("^(kesf)/?$", "kesf.html", skipRemainingRules: true)
    .AddRewrite("^(korenow)/?$", "korenow.html", skipRemainingRules: true);
rewriteOptions.AddRewrite("^(control-center)/?$", "control-center.html", skipRemainingRules: true);
rewriteOptions.AddRewrite("^(cards-oversight)/?$", "cards-oversight.html", skipRemainingRules: true);
app.UseRewriter(rewriteOptions);

app.UseDefaultFiles();
app.UseStaticFiles();

app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();

app.MapFallbackToFile("index.html");


// Omega-Celestial-Sovereign Quantum Health Endpoints with DLT/Payment Provider Integration
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "CardManagementPortal",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", async (CardManagementPortalDbContext db) =>
{
    var dbOk = await db.Database.CanConnectAsync();
    return dbOk
        ? Results.Ok(new { status = "ready", module = "CardManagementPortal", version = "7.7.7", database = "connected" })
        : Results.Json(new { status = "not-ready", module = "CardManagementPortal", version = "7.7.7", database = "unreachable" }, statusCode: 503);
});
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "CardManagementPortal",
    version = "7.7.7",
    grandmasterMode = true
}));
foreach (var surface in new[] { "omniversal", "quantum", "grandmaster", "dlt", "payments" })
{
    app.MapGet($"/health/{surface}", async (
        IOmegaFinalHealthService healthService,
        CancellationToken cancellationToken) =>
    {
        var snapshot = await healthService.GetAsync(surface, cancellationToken);
        return snapshot.Verified
            ? Results.Ok(snapshot)
            : Results.Json(snapshot, statusCode: StatusCodes.Status503ServiceUnavailable);
    });
}


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = context.Request.Headers["x-sentinel-trace"].FirstOrDefault() ?? Guid.NewGuid().ToString();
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
                    module = "CardManagementPortal",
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

    return Results.Json(new {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "CardManagementPortal",
        version = "7.7.7-omega-celestial-sovereign",
        lickVariant,
        authentication = new {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            keyStorage = "Azure Key Vault via Workload Identity",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            routeHeader = "x-krpt-route",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        evidenceProvided = isAuthenticated
    }, statusCode: isAuthenticated ? StatusCodes.Status200OK : StatusCodes.Status401Unauthorized);
});

app.Run();
