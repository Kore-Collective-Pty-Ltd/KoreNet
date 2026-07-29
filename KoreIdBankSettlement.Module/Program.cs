<<<<<<< HEAD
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

var redisConnection =
    builder.Configuration.GetConnectionString("Redis") ??
    builder.Configuration["REDIS_CONNECTION_STRING"] ??
    builder.Configuration["KORENET_REDIS_URL"];
var managedRedisConnection = Common.Fabric.Configuration.RedisManagedServicePolicy.ValidateOrNull(redisConnection)
    ?? throw new KoreIdSettlementConfigurationException(
        "A managed Azure Redis connection is required for cross-replica settlement idempotency.");
builder.Services.AddStackExchangeRedisCache(options =>
{
    options.Configuration = managedRedisConnection;
    options.InstanceName = "koreid-bank-settlement:";
});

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
builder.Services.AddScoped<IForcedSettlementAttemptStore, ForcedSettlementAttemptStore>();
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

        // Mint the downstream fleet JWT PER-REQUEST (BFF pattern): the caller's identity
        // is already proven by the M365 cookie above, so we sign a fresh short-lived token
        // here rather than relying on one stored in the cookie at login. This is robust
        // against stale/empty cookie tokens (e.g. sessions created before the signing
        // secret was available). Fall back to a cookie-stored token only if minting is
        // unavailable.
        var cfg = context.RequestServices.GetRequiredService<IConfiguration>();
        var fleetJwt = M365SsoEndpoints.MintFleetJwt(cfg, moduleConfig.AllowedUser)
                       ?? await M365SsoEndpoints.GetFleetJwtAsync(context);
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

var frontendApiBaseUrl =
    (app.Configuration["KoreIdSettlement:ApiBaseUrl"]
     ?? app.Configuration["KoreIdSettlement:PublicApiBaseUrl"]
     ?? "https://api.korenet.cloud").TrimEnd('/');

app.MapGet("/config.js", (HttpContext ctx) =>
{
    ctx.Response.Headers["Cache-Control"] = "no-store, no-cache, must-revalidate";
    ctx.Response.Headers["Pragma"] = "no-cache";
    return Results.Text(
        $"window.__KORENET_CONFIG__={JsonSerializer.Serialize(new
        {
            apiBaseUrl = frontendApiBaseUrl,
            allowedUser = moduleConfig.AllowedUser,
            environment = moduleConfig.Environment
        })};",
        "application/javascript");
});

app.MapGet("/api/info", () => new
{
    service = "KoreID Bank Settlement Control",
    version = "1.6.2",
    environment = moduleConfig.Environment,
    allowedUser = moduleConfig.AllowedUser,
    authentication = "M365 secure cookie + server-side fleet JWT + LICK",
    productionReady = true
});
app.MapGet("/api/settlement/rails", async (
    string koreId,
    IAccountResolutionService accountResolution,
    DownstreamHttpClient downstream,
    CancellationToken ct) =>
{
    var correlationId = Guid.NewGuid().ToString();
    if (string.IsNullOrWhiteSpace(koreId))
        return Results.BadRequest(new { status = "UNAVAILABLE", correlationId, detail = "koreId is required." });

    var account = await accountResolution.ResolveAsync(koreId.Trim(), null, correlationId, ct);
    if (!account.Resolved || string.IsNullOrWhiteSpace(account.Currency))
    {
        return Results.Json(new
        {
            status = "UNAVAILABLE",
            correlationId,
            rails = Array.Empty<object>(),
            detail = "Payment currency and beneficiary bank must be resolved before rail selection.",
        }, statusCode: StatusCodes.Status422UnprocessableEntity);
    }

    var response = await downstream.GetAsync(
        moduleConfig.SettlementOrchestrationBaseUrl,
        "/api/payment-rails",
        correlationId,
        ct);

    if (!response.IsSuccess)
    {
        return Results.Json(new
        {
            status = "UNAVAILABLE",
            correlationId,
            rails = Array.Empty<object>(),
            upstream = response.RawObject(),
        }, statusCode: StatusCodes.Status503ServiceUnavailable);
    }

    var bicCountry = account.BankBic is { Length: >= 6 } ? account.BankBic[4..6].ToUpperInvariant() : null;
    var currency = account.Currency.ToUpperInvariant();
    var eligibleCorridors = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "global" };
    if (bicCountry == "ZA" || currency == "ZAR") eligibleCorridors.Add("za");
    if (bicCountry == "US" || currency == "USD") eligibleCorridors.Add("us");
    if (currency == "EUR" || bicCountry is "AT" or "BE" or "CY" or "DE" or "EE" or "ES" or "FI" or "FR" or "GR" or "HR" or "IE" or "IT" or "LT" or "LU" or "LV" or "MT" or "NL" or "PT" or "SI" or "SK")
        eligibleCorridors.Add("eu");

    var rails = new List<object>();
    if (response.Body.ValueKind == JsonValueKind.Object &&
        response.Body.TryGetProperty("rails", out var railArray) &&
        railArray.ValueKind == JsonValueKind.Array)
    {
        foreach (var rail in railArray.EnumerateArray())
        {
            if (rail.ValueKind != JsonValueKind.Object) continue;
            var corridor = rail.TryGetProperty("corridor", out var c) ? c.GetString() : null;
            var status = rail.TryGetProperty("status", out var s) ? s.GetString() : null;
            if (string.IsNullOrWhiteSpace(corridor) || !eligibleCorridors.Contains(corridor)) continue;
            if (!string.IsNullOrWhiteSpace(status) && !string.Equals(status, "active", StringComparison.OrdinalIgnoreCase)) continue;

            rails.Add(JsonSerializer.Deserialize<object>(rail.GetRawText())!);
        }
    }

    return Results.Ok(new
    {
        status = rails.Count > 0 ? "LIVE" : "UNAVAILABLE",
        correlationId,
        koreId,
        paymentCurrency = account.Currency,
        beneficiaryBicCountry = bicCountry,
        rails,
        count = rails.Count,
    });
}).RequireAuthorization();
// ------------------------------------------------------------------------------------
// GET /api/settlement/gate-status
// Read-only surface of the GO-LIVE action gate for the console. Proxies the PNR preflight
// and reports whether a force-settle USER ACTION may be authorized. This gates the ACTION,
// not development: it NEVER arms anything and it fails closed (canProceed=false) whenever
// PNR is unreachable, not Armed, or the kill-switch is armed. The authoritative gate is
// still re-enforced server-side by the runbook executor at action time.
// ------------------------------------------------------------------------------------
app.MapGet("/api/settlement/gate-status", async (
    DownstreamHttpClient downstream,
    ModuleConfig config,
    CancellationToken ct) =>
{
    var correlationId = Guid.NewGuid().ToString();
    try
    {
        var response = await downstream.GetAsync(
            config.PnrPreflightBaseUrl,
            "/api/v1/pnr/go-live/status",
            correlationId,
            ct);

        if (!response.IsSuccess)
        {
            return Results.Ok(new
            {
                canProceed = false,
                correlationId,
                reachable = true,
                state = (string?)null,
                killSwitchArmed = (bool?)null,
                reason = "PNR preflight returned a non-success status; force-settle actions are blocked (fail-closed).",
                upstream = response.RawObject(),
            });
        }

        var state = response.GetString("state", "State");
        var killSwitchArmed = response.GetBool("killSwitchArmed", "KillSwitchArmed") ?? true;
        var armed = string.Equals(state, "Armed", StringComparison.OrdinalIgnoreCase);
        var canProceed = armed && !killSwitchArmed;

        return Results.Ok(new
        {
            canProceed,
            correlationId,
            reachable = true,
            state,
            killSwitchArmed,
            reason = canProceed
                ? "GO-LIVE is Armed and the kill-switch is clear. A force-settle action may be authorized (still subject to confirmation phrase + approval envelope at action time)."
                : !armed
                    ? $"GO-LIVE state is '{state ?? "unknown"}', not 'Armed'. Force-settle actions are blocked."
                    : "Kill-switch is armed. Force-settle actions are blocked.",
        });
    }
    catch (DownstreamCallException ex)
    {
        return Results.Ok(new
        {
            canProceed = false,
            correlationId,
            reachable = false,
            state = (string?)null,
            killSwitchArmed = (bool?)null,
            reason = "PNR preflight is unreachable; force-settle actions are blocked (fail-closed).",
            detail = ex.Message,
        });
    }
}).RequireAuthorization();
// ------------------------------------------------------------------------------------
// Per-payment approvals queue (maker-checker) — console BFF proxy to the central approvals
// service (KoreNet.API ApprovalsV1Controller). Surfaces the queue + approve button so the
// ACTION is gated, not development. The force-settle executor independently re-enforces that
// a matching Approved entry exists before it moves funds, so this BFF holds no authority.
// ------------------------------------------------------------------------------------
app.MapGet("/api/settlement/approvals/queue", async (
    HttpContext ctx, DownstreamHttpClient downstream, ModuleConfig config, CancellationToken ct) =>
{
    var correlationId = ctx.Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
    try
    {
        var res = await downstream.GetAsync(config.ApprovalsBaseUrl, "/api/v1/approvals/queue", correlationId, ct);
        return Results.Json(res.RawObject(), statusCode: res.StatusCode);
    }
    catch (DownstreamCallException ex)
    {
        return Results.Json(new { error = "Approvals queue unavailable.", detail = ex.Message },
            statusCode: StatusCodes.Status502BadGateway);
    }
}).RequireAuthorization();
app.MapPost("/api/settlement/approvals/request", async (
    HttpContext ctx, DownstreamHttpClient downstream, ModuleConfig config, CancellationToken ct) =>
{
    var correlationId = ctx.Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
    ctx.Request.EnableBuffering();
    ctx.Request.Body.Position = 0;
    using var reader = new StreamReader(ctx.Request.Body, leaveOpen: true);
    var raw = await reader.ReadToEndAsync(ct);
    ctx.Request.Body.Position = 0;
    JsonElement payload;
    try { payload = JsonSerializer.Deserialize<JsonElement>(string.IsNullOrWhiteSpace(raw) ? "{}" : raw); }
    catch (JsonException) { return Results.BadRequest(new { error = "Invalid JSON body." }); }
    try
    {
        var res = await downstream.PostAsync(config.ApprovalsBaseUrl, "/api/v1/approvals/for-payment", payload, correlationId, ct);
        return Results.Json(res.RawObject(), statusCode: res.StatusCode);
    }
    catch (DownstreamCallException ex)
    {
        return Results.Json(new { error = "Approval creation failed.", detail = ex.Message },
            statusCode: StatusCodes.Status502BadGateway);
    }
}).RequireAuthorization();
app.MapPost("/api/settlement/approvals/{requestId}/approve", async (
    string requestId, HttpContext ctx, DownstreamHttpClient downstream, ModuleConfig config, CancellationToken ct) =>
{
    var correlationId = ctx.Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
    ctx.Request.EnableBuffering();
    ctx.Request.Body.Position = 0;
    using var reader = new StreamReader(ctx.Request.Body, leaveOpen: true);
    var raw = await reader.ReadToEndAsync(ct);
    ctx.Request.Body.Position = 0;
    object payload;
    try { payload = string.IsNullOrWhiteSpace(raw) ? new { } : JsonSerializer.Deserialize<JsonElement>(raw); }
    catch (JsonException) { return Results.BadRequest(new { error = "Invalid JSON body." }); }
    try
    {
        var res = await downstream.PostAsync(
            config.ApprovalsBaseUrl,
            $"/api/v1/approvals/{Uri.EscapeDataString(requestId)}/approve",
            payload, correlationId, ct);
        return Results.Json(res.RawObject(), statusCode: res.StatusCode);
    }
    catch (DownstreamCallException ex)
    {
        return Results.Json(new { error = "Approval vote failed.", detail = ex.Message },
            statusCode: StatusCodes.Status502BadGateway);
    }
}).RequireAuthorization();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreIdBankSettlement", version = "1.6.2" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreIdBankSettlement", version = "1.6.2" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreIdBankSettlement", version = "1.6.2" }));
app.MapFallbackToFile("index.html");

app.Run();
=======
using Common.Fabric.Messaging;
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

var redisConnection =
    builder.Configuration.GetConnectionString("Redis") ??
    builder.Configuration["REDIS_CONNECTION_STRING"] ??
    builder.Configuration["KORENET_REDIS_URL"];
var managedRedisConnection = Common.Fabric.Configuration.RedisManagedServicePolicy.ValidateOrNull(redisConnection)
    ?? throw new KoreIdSettlementConfigurationException(
        "A managed Azure Redis connection is required for cross-replica settlement idempotency.");
builder.Services.AddStackExchangeRedisCache(options =>
{
    options.Configuration = managedRedisConnection;
    options.InstanceName = "koreid-bank-settlement:";
});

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
builder.Services.AddScoped<IForcedSettlementAttemptStore, ForcedSettlementAttemptStore>();
builder.Services.AddSingleton<SovereignAuthorizationService>();
builder.Services.AddScoped<ForceResettleOrchestrator>();

builder.WebHost.ConfigureKestrel(options => options.ListenAnyIP(8080));
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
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

        // Mint the downstream fleet JWT PER-REQUEST (BFF pattern): the caller's identity
        // is already proven by the M365 cookie above, so we sign a fresh short-lived token
        // here rather than relying on one stored in the cookie at login. This is robust
        // against stale/empty cookie tokens (e.g. sessions created before the signing
        // secret was available). Fall back to a cookie-stored token only if minting is
        // unavailable.
        var cfg = context.RequestServices.GetRequiredService<IConfiguration>();
        var fleetJwt = M365SsoEndpoints.MintFleetJwt(cfg, moduleConfig.AllowedUser)
                       ?? await M365SsoEndpoints.GetFleetJwtAsync(context);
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

var frontendApiBaseUrl =
    (app.Configuration["KoreIdSettlement:ApiBaseUrl"]
     ?? app.Configuration["KoreIdSettlement:PublicApiBaseUrl"]
     ?? "https://api.korenet.cloud").TrimEnd('/');

app.MapGet("/config.js", (HttpContext ctx) =>
{
    ctx.Response.Headers["Cache-Control"] = "no-store, no-cache, must-revalidate";
    ctx.Response.Headers["Pragma"] = "no-cache";
    return Results.Text(
        $"window.__KORENET_CONFIG__={JsonSerializer.Serialize(new
        {
            apiBaseUrl = frontendApiBaseUrl,
            allowedUser = moduleConfig.AllowedUser,
            environment = moduleConfig.Environment
        })};",
        "application/javascript");
});

app.MapGet("/api/info", () => new
{
    service = "KoreID Bank Settlement Control",
    version = "1.6.1",
    environment = moduleConfig.Environment,
    allowedUser = moduleConfig.AllowedUser,
    authentication = "M365 secure cookie + server-side fleet JWT + LICK",
    productionReady = true
});
app.MapGet("/api/settlement/rails", async (
    string koreId,
    IAccountResolutionService accountResolution,
    DownstreamHttpClient downstream,
    CancellationToken ct) =>
{
    var correlationId = Guid.NewGuid().ToString();
    if (string.IsNullOrWhiteSpace(koreId))
        return Results.BadRequest(new { status = "UNAVAILABLE", correlationId, detail = "koreId is required." });

    var account = await accountResolution.ResolveAsync(koreId.Trim(), null, correlationId, ct);
    if (!account.Resolved || string.IsNullOrWhiteSpace(account.Currency))
    {
        return Results.Json(new
        {
            status = "UNAVAILABLE",
            correlationId,
            rails = Array.Empty<object>(),
            detail = "Payment currency and beneficiary bank must be resolved before rail selection.",
        }, statusCode: StatusCodes.Status422UnprocessableEntity);
    }

    var response = await downstream.GetAsync(
        moduleConfig.SettlementOrchestrationBaseUrl,
        "/api/payment-rails",
        correlationId,
        ct);

    if (!response.IsSuccess)
    {
        return Results.Json(new
        {
            status = "UNAVAILABLE",
            correlationId,
            rails = Array.Empty<object>(),
            upstream = response.RawObject(),
        }, statusCode: StatusCodes.Status503ServiceUnavailable);
    }

    var bicCountry = account.BankBic is { Length: >= 6 } ? account.BankBic[4..6].ToUpperInvariant() : null;
    var currency = account.Currency.ToUpperInvariant();
    var eligibleCorridors = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "global" };
    if (bicCountry == "ZA" || currency == "ZAR") eligibleCorridors.Add("za");
    if (bicCountry == "US" || currency == "USD") eligibleCorridors.Add("us");
    if (currency == "EUR" || bicCountry is "AT" or "BE" or "CY" or "DE" or "EE" or "ES" or "FI" or "FR" or "GR" or "HR" or "IE" or "IT" or "LT" or "LU" or "LV" or "MT" or "NL" or "PT" or "SI" or "SK")
        eligibleCorridors.Add("eu");

    var rails = new List<object>();
    if (response.Body.ValueKind == JsonValueKind.Object &&
        response.Body.TryGetProperty("rails", out var railArray) &&
        railArray.ValueKind == JsonValueKind.Array)
    {
        foreach (var rail in railArray.EnumerateArray())
        {
            if (rail.ValueKind != JsonValueKind.Object) continue;
            var corridor = rail.TryGetProperty("corridor", out var c) ? c.GetString() : null;
            var status = rail.TryGetProperty("status", out var s) ? s.GetString() : null;
            if (string.IsNullOrWhiteSpace(corridor) || !eligibleCorridors.Contains(corridor)) continue;
            if (!string.IsNullOrWhiteSpace(status) && !string.Equals(status, "active", StringComparison.OrdinalIgnoreCase)) continue;

            rails.Add(JsonSerializer.Deserialize<object>(rail.GetRawText())!);
        }
    }

    return Results.Ok(new
    {
        status = rails.Count > 0 ? "LIVE" : "UNAVAILABLE",
        correlationId,
        koreId,
        paymentCurrency = account.Currency,
        beneficiaryBicCountry = bicCountry,
        rails,
        count = rails.Count,
    });
}).RequireAuthorization();

app.MapGet("/api/settlement/approvals/queue", async (
    HttpContext context,
    DownstreamHttpClient downstream,
    ModuleConfig config,
    CancellationToken cancellationToken) =>
{
    var correlationId = context.Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
    try
    {
        var response = await downstream.GetAsync(
            config.ApprovalsBaseUrl,
            "/api/v1/approvals/queue",
            correlationId,
            cancellationToken);
        return Results.Json(response.RawObject(), statusCode: response.StatusCode);
    }
    catch (DownstreamCallException ex)
    {
        return Results.Json(
            new { error = "Approvals queue unavailable.", detail = ex.Message, correlationId },
            statusCode: StatusCodes.Status502BadGateway);
    }
}).RequireAuthorization();

app.MapPost("/api/settlement/approvals/request", async (
    HttpContext context,
    DownstreamHttpClient downstream,
    ModuleConfig config,
    CancellationToken cancellationToken) =>
{
    var correlationId = context.Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
    JsonElement payload;
    try
    {
        payload = await context.Request.ReadFromJsonAsync<JsonElement>(cancellationToken: cancellationToken);
    }
    catch (JsonException)
    {
        return Results.BadRequest(new { error = "Invalid JSON body.", correlationId });
    }

    try
    {
        var response = await downstream.PostAsync(
            config.ApprovalsBaseUrl,
            "/api/v1/approvals/for-payment",
            payload,
            correlationId,
            cancellationToken);
        return Results.Json(response.RawObject(), statusCode: response.StatusCode);
    }
    catch (DownstreamCallException ex)
    {
        return Results.Json(
            new { error = "Approval creation failed.", detail = ex.Message, correlationId },
            statusCode: StatusCodes.Status502BadGateway);
    }
}).RequireAuthorization();

app.MapPost("/api/settlement/approvals/{requestId}/approve", async (
    string requestId,
    HttpContext context,
    DownstreamHttpClient downstream,
    ModuleConfig config,
    CancellationToken cancellationToken) =>
{
    var correlationId = context.Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
    JsonElement payload;
    try
    {
        payload = await context.Request.ReadFromJsonAsync<JsonElement>(cancellationToken: cancellationToken);
    }
    catch (JsonException)
    {
        return Results.BadRequest(new { error = "Invalid JSON body.", correlationId });
    }

    try
    {
        var response = await downstream.PostAsync(
            config.ApprovalsBaseUrl,
            $"/api/v1/approvals/{Uri.EscapeDataString(requestId)}/approve",
            payload,
            correlationId,
            cancellationToken);
        return Results.Json(response.RawObject(), statusCode: response.StatusCode);
    }
    catch (DownstreamCallException ex)
    {
        return Results.Json(
            new { error = "Approval vote failed.", detail = ex.Message, correlationId },
            statusCode: StatusCodes.Status502BadGateway);
    }
}).RequireAuthorization();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreIdBankSettlement", version = "1.6.1" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreIdBankSettlement", version = "1.6.1" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreIdBankSettlement", version = "1.6.1" }));
app.MapFallbackToFile("index.html");

app.Run();
>>>>>>> origin/main
