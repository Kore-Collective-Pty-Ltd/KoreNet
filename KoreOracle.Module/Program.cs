using Common.Fabric.Finality;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreOracle.Module;
using KoreOracle.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Security;
using KoreNet.Messaging.Extensions;

var builder = WebApplication.CreateBuilder(args);
builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddHttpClient("KoreOracle.Kraken", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreOracle:KrakenEndpoint"] ?? "https://api.kraken.com/0/public/");
    client.Timeout = TimeSpan.FromSeconds(10);
});
builder.Services.AddHttpClient("KoreOracle.Coinbase", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KoreOracle:CoinbaseEndpoint"] ?? "https://api.coinbase.com/v2/");
    client.Timeout = TimeSpan.FromSeconds(10);
});
builder.Services.AddScoped<IOracleProviderClient, OracleProviderClient>();
builder.Services.AddScoped<IBlockchainReadClient, BlockchainReadClient>();
builder.Services.AddScoped<IOracleProvenanceStore, SqlOracleProvenanceStore>();
builder.Services.AddPaymentFinalityVectorClient(builder.Configuration);
builder.Services.AddKoreNetMessaging(builder.Configuration);
builder.Services.AddLogging();
builder.Services.AddSingleton<LickSigner>();

builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var tenantId = builder.Configuration["Entra:TenantId"]
            ?? throw new InvalidOperationException("Entra:TenantId is required");
        var audience = builder.Configuration["Entra:Audience"]
            ?? throw new InvalidOperationException("Entra:Audience is required");
        options.Authority = $"https://login.microsoftonline.com/{tenantId}/v2.0";
        options.Audience = audience;
        // Entra v2 emits app roles under the "roles" claim; disabling inbound
        // claim mapping keeps it from being renamed to the XML role URI, which
        // would leave RequireRole("KoreOracle.Read") unable to match it.
        options.MapInboundClaims = false;
        options.RequireHttpsMetadata = true;
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidAudience = audience,
            ValidateIssuerSigningKey = true,
            ValidateLifetime = true,
            RequireExpirationTime = true,
            RequireSignedTokens = true,
            RoleClaimType = "roles",
            ClockSkew = TimeSpan.FromMinutes(2)
        };
    });
builder.Services.AddAuthorizationBuilder()
    .AddPolicy("KoreOracle.Read", policy =>
    {
        policy.RequireAuthenticatedUser();
        policy.RequireRole("KoreOracle.Read");
    });
builder.Services.AddHealthChecks();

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

var app = builder.Build();

var logger = app.Services.GetRequiredService<ILogger<Program>>();
logger.LogInformation("KoreOracle Module starting...");

app.UseRouting();
app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();

app.UseAuthentication();
app.UseAuthorization();

app.MapGet("/health/live", () => Results.Ok(new { status = "live", service = "KoreOracle", timestampUtc = DateTime.UtcNow })).AllowAnonymous();
app.MapGet("/healthz", () => Results.Ok(new { status = "live", service = "KoreOracle", timestampUtc = DateTime.UtcNow })).AllowAnonymous();
app.MapGet("/health/ready", async (IOracleProviderClient provider, CancellationToken cancellationToken) =>
{
    try
    {
        var market = await provider.GetMarketDataAsync("BTC/USD", cancellationToken);
        var fxRate = await provider.GetExchangeRateAsync("USD", "ZAR", cancellationToken);
        return Results.Ok(new { status = "ready", service = "KoreOracle", providers = new { market = market.Source, fx = "Coinbase" }, checkedAtUtc = DateTime.UtcNow, evidence = new { market.Timestamp, fxRatePositive = fxRate > 0 } });
    }
    catch (Exception exception) when (exception is OracleProviderException or HttpRequestException or TaskCanceledException)
    {
        logger.LogError(exception, "KoreOracle readiness provider check failed");
        return Results.Json(new { status = "not-ready", service = "KoreOracle", reason = "required provider unavailable", checkedAtUtc = DateTime.UtcNow }, statusCode: StatusCodes.Status503ServiceUnavailable);
    }
}).AllowAnonymous();
app.MapKoreOracleApi().RequireAuthorization("KoreOracle.Read");

await app.RunAsync();
