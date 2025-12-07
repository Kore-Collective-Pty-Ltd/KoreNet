using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.AspNetCore.Rewrite;
using Common.Fabric.Auth;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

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
// TEMPORARY: Allow bypassing signature validation for portal debugging
var bypassJwtValidation = Environment.GetEnvironmentVariable("BYPASS_JWT_SIGNATURE_VALIDATION") == "true"
    || builder.Configuration.GetValue<bool>("JwtValidation:BypassSignatureValidation");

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
    
    if (bypassJwtValidation)
    {
        // TEMPORARY BYPASS: Disable signature validation for debugging
        // TODO: Remove this once JWT secret mismatch is resolved
        Console.WriteLine("WARNING: JWT signature validation is BYPASSED - for debugging only!");
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = jwtOpts.Issuer ?? "korenet.cloud",
            ValidateAudience = true,
            ValidAudience = jwtOpts.Audience ?? "api.korenet.cloud",
            ValidateIssuerSigningKey = false, // BYPASSED
            SignatureValidator = (token, parameters) => new Microsoft.IdentityModel.JsonWebTokens.JsonWebToken(token),
            ValidateLifetime = true,
            ClockSkew = TimeSpan.FromMinutes(5)
        };
    }
    else
    {
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    }
    
    options.Events = new JwtBearerEvents
    {
        OnMessageReceived = context =>
        {
            if (string.IsNullOrEmpty(context.Token))
            {
                context.Token = context.Request.Cookies["korenet_auth"];
            }
            return Task.CompletedTask;
        }
    };
});

builder.Services.AddHttpClient("KoreCardAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORECARD_API_URL"] ?? "http://korecard.korenet-prod.svc.cluster.local");
});

builder.Services.AddHttpClient("QuantumAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["QUANTUM_API_URL"] ?? "http://quantum-handshake.korenet-prod.svc.cluster.local:8080");
});

builder.Services.AddHttpContextAccessor();

builder.Services.AddTransient<CardManagementPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("KoreNetAPI", client =>
{
    var baseUrl = builder.Configuration["KORENET_API_URL"] ?? "http://korenet-api.korenet-prod.svc.cluster.local:8080/api";
    if (!baseUrl.EndsWith("/")) baseUrl += "/";
    client.BaseAddress = new Uri(baseUrl);
})
.AddHttpMessageHandler<CardManagementPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("BlockchainAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["BLOCKCHAIN_API_URL"] ?? "https://korechain.korenet.cloud");
});

builder.Services.AddHttpClient("OracleAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ORACLE_API_URL"] ?? "https://oracle.korenet.cloud");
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
    client.BaseAddress = new Uri(builder.Configuration["KOREORCHESTRATOR_API_URL"] ?? "https://koreorchestrator.korenet.cloud");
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

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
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
    .AddRewrite("^(governance)/?$", "governance.html", skipRemainingRules: true)
    .AddRewrite("^(korenation)/?$", "korenation.html", skipRemainingRules: true)
    .AddRewrite("^(omniversal)/?$", "omniversal.html", skipRemainingRules: true)
    .AddRewrite("^(cryptohost)/?$", "cryptohost.html", skipRemainingRules: true)
    .AddRewrite("^(kesf)/?$", "kesf.html", skipRemainingRules: true)
    .AddRewrite("^(korenow)/?$", "korenow.html", skipRemainingRules: true);
app.UseRewriter(rewriteOptions);

app.UseDefaultFiles();
app.UseStaticFiles();

app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();

app.MapFallbackToFile("index.html");

app.Run();
