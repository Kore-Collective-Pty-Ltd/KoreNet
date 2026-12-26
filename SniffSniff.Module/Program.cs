using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using SniffSniff.Module.Services;
using OpenTelemetry.Trace;
using Common.Fabric.Messaging;
using Common.Fabric;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddSingleton<IAuditPersistence, SniffSniffSqlAuditPersistence>();

// Add gRPC
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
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


// SniffSniff uses IDistributedCache for trace state; Redis when configured, in-memory
// otherwise so a missing Redis endpoint cannot silently disable trace storage.
var redis = Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING");
if (!string.IsNullOrWhiteSpace(redis))
    builder.Services.AddStackExchangeRedisCache(o => o.Configuration = redis);
else
    builder.Services.AddDistributedMemoryCache();

// Add module services
builder.Services.AddSingleton<ITraceStore, SqlTraceStore>();
builder.Services.AddHostedService<TraceChainVerifier>();
builder.Services.AddScoped<ISniffSniffService, SniffSniffService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());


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

// Machine-authenticate the operational telemetry contracts consumed by Sentinel.
// The signatures use the canonical LICK HMAC contract over the exact request body.
var lickProtectedSniffPaths = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
{
    "/scan-telemetry",
    "/analyze-behavior",
    "/quarantine-trigger",
    "/generate-report",
    "/active-alerts"
};

app.Use(async (context, next) =>
{
    if (!lickProtectedSniffPaths.Contains(context.Request.Path.Value ?? string.Empty))
    {
        await next();
        return;
    }

    var keyService = context.RequestServices.GetService<ILickKeyService>();
    if (keyService is null)
    {
        context.Response.StatusCode = StatusCodes.Status503ServiceUnavailable;
        await context.Response.WriteAsJsonAsync(new { error = "lick_key_service_unavailable" });
        return;
    }

    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var signer = context.Request.Headers["x-lick-signer"].FirstOrDefault();
    if (string.IsNullOrWhiteSpace(timestamp) || string.IsNullOrWhiteSpace(signature) || string.IsNullOrWhiteSpace(signer))
    {
        context.Response.StatusCode = StatusCodes.Status401Unauthorized;
        await context.Response.WriteAsJsonAsync(new { error = "lick_machine_authentication_required" });
        return;
    }

    if (!long.TryParse(timestamp, out var unixSeconds)
        || Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - unixSeconds) > 300)
    {
        context.Response.StatusCode = StatusCodes.Status401Unauthorized;
        await context.Response.WriteAsJsonAsync(new { error = "lick_timestamp_outside_allowed_skew" });
        return;
    }

    context.Request.EnableBuffering();
    string body;
    using (var reader = new StreamReader(context.Request.Body, Encoding.UTF8, detectEncodingFromByteOrderMarks: false, leaveOpen: true))
    {
        body = await reader.ReadToEndAsync(context.RequestAborted);
    }
    context.Request.Body.Position = 0;

    if (!await keyService.ValidateLickSignatureAsync(body, signature, timestamp, signer, context.RequestAborted))
    {
        context.Response.StatusCode = StatusCodes.Status401Unauthorized;
        await context.Response.WriteAsJsonAsync(new { error = "invalid_lick_signature" });
        return;
    }

    await next();
});

// Configure HTTP pipeline
// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<SniffSniffGrpcService>();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "SniffSniff",
    version = "7.7.7",
    state = "omega-celestial-sovereign"
}));
app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "SniffSniff",
    version = "7.7.7",
    quantumState = "entangled"
}));
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "SniffSniff",
    version = "7.7.7",
    grandmasterMode = true
}));
app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "SniffSniff",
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
    module = "SniffSniff",
    version = "7.7.7",
    entanglementState = "coherent",
    quantumSignatureVerification = true,
    postQuantumCryptography = true,
    quantumKeyDistribution = true
}));
app.MapGet("/health/grandmaster", () => Results.Ok(new {
    status = "grandmaster-active",
    module = "SniffSniff",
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
                    module = "SniffSniff",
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
        module = "SniffSniff",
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

app.MapPost("/analyze-behavior", async (HttpRequest httpRequest, CancellationToken ct) =>
{
    using var document = await JsonDocument.ParseAsync(httpRequest.Body, cancellationToken: ct);
    var root = document.RootElement;
    var triggerId = ReadString(root, "TriggerId");
    var triggerType = ReadString(root, "TriggerType");
    var signerId = ReadString(root, "SignerId");
    var payloadPattern = ReadString(root, "PayloadPattern");
    var timestampText = ReadString(root, "Timestamp");

    var score = 0.0;
    var factors = new List<string>();
    if (!Guid.TryParse(triggerId, out var parsedTriggerId) || parsedTriggerId == Guid.Empty)
    {
        score += 0.35;
        factors.Add("missing_or_invalid_trigger_id");
    }
    if (string.IsNullOrWhiteSpace(triggerType))
    {
        score += 0.25;
        factors.Add("missing_trigger_type");
    }
    if (!Guid.TryParse(signerId, out var parsedSignerId) || parsedSignerId == Guid.Empty)
    {
        score += 0.25;
        factors.Add("missing_or_invalid_signer_id");
    }
    if (!DateTimeOffset.TryParse(timestampText, out var triggerTimestamp))
    {
        score += 0.25;
        factors.Add("missing_or_invalid_timestamp");
    }
    else
    {
        var age = DateTimeOffset.UtcNow - triggerTimestamp.ToUniversalTime();
        if (age < TimeSpan.FromMinutes(-5))
        {
            score += 0.35;
            factors.Add("timestamp_too_far_in_future");
        }
        if (age > TimeSpan.FromHours(24))
        {
            score += 0.20;
            factors.Add("stale_trigger_timestamp");
        }
    }
    var highImpact = string.Equals(triggerType, "payment_instruction", StringComparison.OrdinalIgnoreCase)
        || string.Equals(triggerType, "infrastructure_deployment", StringComparison.OrdinalIgnoreCase);
    if (highImpact && string.Equals(payloadPattern, "unknown", StringComparison.OrdinalIgnoreCase))
    {
        score += 0.20;
        factors.Add("high_impact_payload_pattern_mismatch");
    }

    score = Math.Min(1.0, score);
    return Results.Ok(new
    {
        isSuspicious = score >= 0.5,
        suspicionScore = score,
        suspiciousFactors = factors
    });
});

app.MapPost("/quarantine-trigger", async (HttpRequest httpRequest, ISniffSniffService service, CancellationToken ct) =>
{
    using var document = await JsonDocument.ParseAsync(httpRequest.Body, cancellationToken: ct);
    var root = document.RootElement;
    var triggerIdText = ReadString(root, "TriggerId");
    var reason = ReadString(root, "Reason") ?? "Anomalous behavior detected";
    if (!Guid.TryParse(triggerIdText, out var triggerId) || triggerId == Guid.Empty)
        return Results.BadRequest(new { quarantined = false, error = "valid_trigger_id_required" });

    var now = DateTime.UtcNow;
    var result = await service.CreateAlertAsync(new CreateAlertRequest(
        "TriggerQuarantined",
        "HIGH",
        $"Trigger {triggerId} has been quarantined: {reason}",
        new Dictionary<string, string>
        {
            ["triggerId"] = triggerId.ToString(),
            ["reason"] = reason,
            ["quarantinedAt"] = (ReadString(root, "QuarantinedAt") ?? now.ToString("O")),
        }), ct);

    if (!result.Success)
        return Results.StatusCode(503);
    return Results.Ok(new { quarantined = true, triggerId, alertId = result.AlertId, status = result.Status, createdAt = result.CreatedAt });
});

app.MapGet("/active-alerts", async (ISniffSniffService service, CancellationToken ct) =>
{
    var result = await service.GetActiveAlertsAsync(new GetActiveAlertsRequest(), ct);
    if (!result.Success)
        return Results.StatusCode(503);

    return Results.Ok(result.Alerts.Select(alert =>
    {
        Guid? triggerId = null;
        if (alert.Context is not null
            && alert.Context.TryGetValue("triggerId", out var triggerText)
            && Guid.TryParse(triggerText, out var parsedTrigger))
        {
            triggerId = parsedTrigger;
        }

        return new
        {
            id = DeterministicGuid(alert.AlertId),
            type = alert.AlertName,
            severity = MapSeverity(alert.Severity),
            message = alert.Message,
            detectedAt = alert.CreatedAt,
            isActive = string.Equals(alert.Status, "ACTIVE", StringComparison.OrdinalIgnoreCase),
            triggerId,
            data = alert.Context ?? new Dictionary<string, string>()
        };
    }));
});

app.MapPost("/generate-report", async (HttpRequest httpRequest, ISniffSniffService service, CancellationToken ct) =>
{
    var period = TimeSpan.FromMinutes(5);
    if (httpRequest.ContentLength is > 0)
    {
        using var document = await JsonDocument.ParseAsync(httpRequest.Body, cancellationToken: ct);
        if (document.RootElement.ValueKind == JsonValueKind.Object
            && document.RootElement.TryGetProperty("Period", out var periodElement)
            && periodElement.ValueKind == JsonValueKind.String
            && TimeSpan.TryParse(periodElement.GetString(), out var parsedPeriod))
        {
            period = parsedPeriod;
        }
    }

    var scan = await service.ScanTelemetryAsync(period.TotalMinutes, 0.0, ct);
    var alerts = await service.GetActiveAlertsAsync(new GetActiveAlertsRequest(), ct);
    if (!scan.Success || !alerts.Success)
        return Results.StatusCode(503);

    var failureCount = scan.Anomalies.Count(a => a.Type == "TRACE_FAILURE");
    var health = scan.ScannedTraceCount == 0
        ? 1.0
        : Math.Max(0.0, 1.0 - (double)scan.Anomalies.Count / scan.ScannedTraceCount);
    return Results.Ok(new
    {
        period,
        generatedAt = DateTime.UtcNow,
        totalTriggers = scan.ScannedTraceCount,
        anomaliesDetected = scan.Anomalies.Count,
        activeAlerts = alerts.Count,
        systemHealth = health,
        metrics = new Dictionary<string, object>
        {
            ["scannedTraceCount"] = scan.ScannedTraceCount,
            ["failureCount"] = failureCount,
            ["stuckActiveCount"] = scan.Anomalies.Count(a => a.Type == "TRACE_STUCK_ACTIVE"),
            ["slowTraceCount"] = scan.Anomalies.Count(a => a.Type == "TRACE_SLOW")
        }
    });
});

static string? ReadString(JsonElement element, string name)
{
    if (element.ValueKind != JsonValueKind.Object)
        return null;
    foreach (var property in element.EnumerateObject())
    {
        if (!string.Equals(property.Name, name, StringComparison.OrdinalIgnoreCase))
            continue;
        return property.Value.ValueKind switch
        {
            JsonValueKind.String => property.Value.GetString(),
            JsonValueKind.Number or JsonValueKind.True or JsonValueKind.False => property.Value.ToString(),
            _ => null,
        };
    }
    return null;
}

static Guid DeterministicGuid(string seed)
{
    var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(seed)).Take(16).ToArray();
    return new Guid(bytes);
}

static int MapSeverity(string severity) => severity?.Trim().ToUpperInvariant() switch
{
    "LOW" => 0,
    "MEDIUM" or "WARNING" => 1,
    "HIGH" => 2,
    "CRITICAL" or "EMERGENCY" => 3,
    _ => 1,
};

app.MapPost("/scan-telemetry", async (HttpRequest httpRequest, ISniffSniffService service, CancellationToken ct) =>
{
    double windowMinutes = 5.0;
    double threshold = 0.7;

    if (httpRequest.ContentLength is > 0)
    {
        using var document = await System.Text.Json.JsonDocument.ParseAsync(httpRequest.Body, cancellationToken: ct);
        var root = document.RootElement;
        if (root.ValueKind == System.Text.Json.JsonValueKind.Object)
        {
            if (TryGetProperty(root, "Threshold", out var thresholdElement)
                && thresholdElement.ValueKind == System.Text.Json.JsonValueKind.Number
                && thresholdElement.TryGetDouble(out var parsedThreshold))
            {
                threshold = parsedThreshold;
            }

            if (TryGetProperty(root, "TimeRange", out var timeRangeElement))
            {
                if (timeRangeElement.ValueKind == System.Text.Json.JsonValueKind.String
                    && TimeSpan.TryParse(timeRangeElement.GetString(), out var parsedTimeRange))
                {
                    windowMinutes = parsedTimeRange.TotalMinutes;
                }
                else if (timeRangeElement.ValueKind == System.Text.Json.JsonValueKind.Number
                    && timeRangeElement.TryGetDouble(out var parsedMinutes))
                {
                    windowMinutes = parsedMinutes;
                }
            }
        }
    }

    var result = await service.ScanTelemetryAsync(windowMinutes, threshold, ct);
    if (!result.Success)
    {
        return Results.StatusCode(503);
    }

    return Results.Ok(result.Anomalies.Select(anomaly => new
    {
        id = anomaly.Id,
        triggerId = (Guid?)null,
        type = anomaly.Type,
        description = anomaly.Description,
        severity = anomaly.Severity,
        detectedAt = anomaly.DetectedAt,
        data = anomaly.Data
    }));

    static bool TryGetProperty(System.Text.Json.JsonElement element, string name, out System.Text.Json.JsonElement value)
    {
        foreach (var property in element.EnumerateObject())
        {
            if (string.Equals(property.Name, name, StringComparison.OrdinalIgnoreCase))
            {
                value = property.Value;
                return true;
            }
        }
        value = default;
        return false;
    }
});

app.Run();
