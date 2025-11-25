using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;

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

var jwtSecret = builder.Configuration["JWT__SecretKey"] 
    ?? builder.Configuration["JWT_SECRET"] 
    ?? builder.Configuration["JWT_SECRET_KEY"] 
    ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
    ?? Environment.GetEnvironmentVariable("JWT_SECRET")
    ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY");

if (string.IsNullOrEmpty(jwtSecret))
{
    throw new InvalidOperationException("JWT secret key is required but not configured. Please set JWT__SecretKey, JWT_SECRET, or JWT_SECRET_KEY environment variable.");
}

builder.Services.AddAuthentication(options =>
{
    options.DefaultAuthenticateScheme = JwtBearerDefaults.AuthenticationScheme;
    options.DefaultChallengeScheme = JwtBearerDefaults.AuthenticationScheme;
})
.AddJwtBearer(options =>
{
    options.TokenValidationParameters = new TokenValidationParameters
    {
        ValidateIssuer = true,
        ValidateAudience = true,
        ValidateLifetime = true,
        ValidateIssuerSigningKey = true,
        ValidIssuer = "korenet.cloud",
        ValidAudiences = new[] { "api.korenet.cloud", "cards.korenet.cloud" },
        IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
    };
    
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
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();

app.Use(async (ctx, next) =>
{
    if (HttpMethods.IsGet(ctx.Request.Method) && !ctx.Request.Path.StartsWithSegments("/api"))
    {
        if (ctx.Request.Path.Equals("/activate", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/activate.html";
        }
        else if (ctx.Request.Path.Equals("/portal", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/portal.html";
        }
        else if (ctx.Request.Path.Equals("/dashboard", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/dashboard.html";
        }
        else if (ctx.Request.Path.Equals("/orchestration", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/orchestration.html";
        }
        else if (ctx.Request.Path.Equals("/banking", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/banking.html";
        }
        else if (ctx.Request.Path.Equals("/crypto", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/crypto.html";
        }
        else if (ctx.Request.Path.Equals("/payments", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/payments.html";
        }
        else if (ctx.Request.Path.Equals("/treasury", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/treasury.html";
        }
        else if (ctx.Request.Path.Equals("/settlement", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/settlement.html";
        }
        else if (ctx.Request.Path.Equals("/ops", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/ops.html";
        }
        else if (ctx.Request.Path.Equals("/vaults", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/vaults.html";
        }
        else if (ctx.Request.Path.Equals("/monitoring", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/monitoring.html";
        }
        else if (ctx.Request.Path.Equals("/security", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/security.html";
        }
        else if (ctx.Request.Path.Equals("/verifications", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/verifications.html";
        }
        else if (ctx.Request.Path.Equals("/admin", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/admin.html";
        }
        else if (ctx.Request.Path.Equals("/support", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/support.html";
        }
        else if (ctx.Request.Path.Equals("/client", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/client.html";
        }
        else if (ctx.Request.Path.Equals("/unified", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/unified.html";
        }
        else if (ctx.Request.Path.Equals("/onekore", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/onekore.html";
        }
        else if (ctx.Request.Path.Equals("/benjii", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/benjii.html";
        }
        else if (ctx.Request.Path.Equals("/sentinel", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/sentinel.html";
        }
        else if (ctx.Request.Path.Equals("/bonds", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/bonds.html";
        }
        else if (ctx.Request.Path.Equals("/korechain", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/korechain.html";
        }
        else if (ctx.Request.Path.Equals("/korepay", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/korepay.html";
        }
        else if (ctx.Request.Path.Equals("/sahara", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/sahara.html";
        }
        else if (ctx.Request.Path.Equals("/dex", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/dex.html";
        }
        else if (ctx.Request.Path.Equals("/exchange", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/exchange.html";
        }
        else if (ctx.Request.Path.Equals("/configuration", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/configuration.html";
        }
        else if (ctx.Request.Path.Equals("/governance", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/governance.html";
        }
        else if (ctx.Request.Path.Equals("/korenation", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/korenation.html";
        }
        else if (ctx.Request.Path.Equals("/omniversal", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/omniversal.html";
        }
        else if (ctx.Request.Path.Equals("/cryptohost", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/cryptohost.html";
        }
        else if (ctx.Request.Path.Equals("/kesf", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/kesf.html";
        }
        else if (ctx.Request.Path.Equals("/korenow", StringComparison.OrdinalIgnoreCase))
        {
            ctx.Request.Path = "/korenow.html";
        }
    }
    await next();
});

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapFallbackToFile("index.html");

app.Run();
