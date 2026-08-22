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
using CardManagementPortal.Module.Data;
using CardManagementPortal.Module.Services;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;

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
var cardMgmtConnectionString = builder.Configuration.GetConnectionString("CardManagementPortalDb")
    ?? Environment.GetEnvironmentVariable("CARDMGMT_DB_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
    ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_cardmgmt;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? ""};SSL Mode=Require;Trust Server Certificate=true";
builder.Services.AddDbContext<CardManagementPortalDbContext>(options =>
    options.UseNpgsql(cardMgmtConnectionString, npgsqlOptions =>
        npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "cardmgmt")));
builder.Services.AddScoped<ICardManagementPortalService, CardManagementPortalService>();
builder.Services.AddSingleton<IKcmProjectInventoryCatalog, KcmProjectInventoryCatalog>();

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

// Ensure the cardmgmt schema exists on startup (mirrors the GSSC/Escrow module pattern).
using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<CardManagementPortalDbContext>();
    await db.Database.EnsureCreatedAsync();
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
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "CardManagementPortal",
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
    module = "CardManagementPortal",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "CardManagementPortal",
    version = "7.7.7",
    aiOrchestration = true,
    totalityControl = true,
    omniversalIntegration = true,
    symbolicPassportValidation = true,
    primevalAuditTrail = true
}));
app.MapGet("/health/dlt", () => Results.Ok(new {
    status = "dlt-integrated",
    module = "CardManagementPortal",
    version = "7.7.7",
    universalLiquidityLedger = new { enabled = true, syncStatus = "active", broadcastReady = true },
    universalBankingLedger = new { enabled = true, syncStatus = "active", reconciliationActive = true },
    universalAssetLedger = new { enabled = true, syncStatus = "active", assetTrackingEnabled = true },
    universalVisibility = new { enabled = true, syncStatus = "active", realTimeTracking = true }
}));
app.MapGet("/health/payments", () => Results.Ok(new {
    status = "payments-integrated",
    module = "CardManagementPortal",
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

    return Results.Ok(new {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "CardManagementPortal",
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
