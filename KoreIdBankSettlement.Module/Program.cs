using System.Text.Json;
using Common.Fabric;
using Common.Fabric.Auth;
using Common.Fabric.Middleware;
using Common.Fabric.Security;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Orchestration;
using KoreIdBankSettlement.Module.Security;
using KoreIdBankSettlement.Module.Services;
using Microsoft.AspNetCore.Authentication;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);
builder.Services.AddM365Sso();
builder.Services.AddAuthorization();
builder.Services.AddControllers();
builder.Services.AddHealthChecks();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

var moduleConfig = ModuleConfig.Load(builder.Configuration);
builder.Services.AddSingleton(moduleConfig);

builder.Services.AddHttpClient("downstream");
builder.Services.AddHttpClient("m365-sso", client => client.Timeout = TimeSpan.FromSeconds(15));
builder.Services.AddSingleton(sp =>
{
    var factory = sp.GetRequiredService<IHttpClientFactory>();
    var config = sp.GetRequiredService<ModuleConfig>();
    return new DownstreamHttpClient(
        factory.CreateClient("downstream"),
        config.DownstreamAuthSecret,
        config.DownstreamTimeoutMs,
        sp.GetRequiredService<ILickSigner>());
});

builder.Services.AddSingleton<ICorrelationService, CorrelationService>();
builder.Services.AddScoped<IAccountResolutionService, AccountResolutionService>();
builder.Services.AddScoped<ISettlementOrchestrationService, SettlementOrchestrationService>();
builder.Services.AddScoped<IResyncService, ResyncService>();
builder.Services.AddScoped<IPacs028InvestigationService, Pacs028InvestigationService>();
builder.Services.AddScoped<IBankAcknowledgementService, BankAcknowledgementService>();
builder.Services.AddScoped<IBankConfirmationSlipService, BankConfirmationSlipService>();
builder.Services.AddScoped<IPaymentConfirmationReconciler, PaymentConfirmationReconciler>();
builder.Services.AddScoped<IIdempotencyService, IdempotencyService>();
builder.Services.AddScoped<ISettlementAuditService, SettlementAuditService>();
builder.Services.AddSingleton<SovereignAuthorizationService>();
builder.Services.AddScoped<ForceResettleOrchestrator>();

builder.WebHost.ConfigureKestrel(options => options.ListenAnyIP(8080));
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

app.Use(async (context, next) =>
{
    var headers = context.Response.Headers;
    headers["X-Content-Type-Options"] = "nosniff";
    headers["X-Frame-Options"] = "DENY";
    headers["Referrer-Policy"] = "no-referrer";
    headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains";
    headers["Content-Security-Policy"] =
        "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; " +
        "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'";
    headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()";
    await next();
});

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.Use(async (context, next) =>
{
    if (context.Request.Method == HttpMethods.Post && context.Request.Path.StartsWithSegments("/api/settlement"))
    {
        var cookieResult = await context.AuthenticateAsync(M365SsoEndpoints.Scheme);
        var authorization = context.RequestServices.GetRequiredService<SovereignAuthorizationService>();
        var outcome = authorization.Authorize(cookieResult.Principal);
        if (!cookieResult.Succeeded || !outcome.Authorized)
        {
            context.Response.StatusCode = StatusCodes.Status403Forbidden;
            await context.Response.WriteAsJsonAsync(new { error = outcome.Reason });
            return;
        }

        var fleetJwt = await M365SsoEndpoints.GetFleetJwtAsync(context);
        if (string.IsNullOrWhiteSpace(fleetJwt))
        {
            context.Response.StatusCode = StatusCodes.Status401Unauthorized;
            await context.Response.WriteAsJsonAsync(new { error = "Authenticated session has no fleet JWT." });
            return;
        }

        context.Request.EnableBuffering();
        using var reader = new StreamReader(context.Request.Body, leaveOpen: true);
        var body = await reader.ReadToEndAsync();
        context.Request.Body.Position = 0;
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var signer = context.RequestServices.GetRequiredService<ILickSigner>();
        context.Request.Headers.Authorization = $"Bearer {fleetJwt}";
        context.Request.Headers["x-lick-ts"] = timestamp.ToString();
        context.Request.Headers["x-lick-sig"] = signer.Sign(body, timestamp);
        context.Request.Headers["x-lick-variant"] = "settlement";
    }

    await next();
});

app.UseMiddleware<LickAuthenticationMiddleware>();
app.Use(async (context, next) =>
{
    if (context.Request.Method == HttpMethods.Post &&
        context.Request.Path.StartsWithSegments("/api/settlement") &&
        context.Items["LickAuthenticated"] is not true)
    {
        context.Response.StatusCode = StatusCodes.Status401Unauthorized;
        await context.Response.WriteAsJsonAsync(new { error = "A valid JWT and LICK signature are required." });
        return;
    }
    await next();
});

app.UseSwagger();
app.UseSwaggerUI();
app.UseDefaultFiles();
app.UseStaticFiles();
app.MapControllers();
app.MapM365Sso(moduleConfig);

app.MapGet("/config.js", () => Results.Text(
    $"window.__KORENET_CONFIG__={JsonSerializer.Serialize(new
    {
        apiBaseUrl = string.Empty,
        allowedUser = moduleConfig.AllowedUser,
        environment = moduleConfig.Environment
    })};",
    "application/javascript"));

app.MapGet("/api/info", () => new
{
    service = "KoreID Bank Settlement Control",
    version = "1.4.0",
    environment = moduleConfig.Environment,
    allowedUser = moduleConfig.AllowedUser,
    authentication = "M365 secure cookie + server-side fleet JWT + LICK",
    productionReady = true
});
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreIdBankSettlement", version = "1.4.0" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreIdBankSettlement", version = "1.4.0" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreIdBankSettlement", version = "1.4.0" }));
app.MapFallbackToFile("index.html");

app.Run();
