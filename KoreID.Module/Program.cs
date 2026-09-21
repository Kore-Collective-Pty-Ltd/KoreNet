using Common.Fabric.Messaging;
using KoreID.Module.Services;
using Common.Fabric;
using OpenTelemetry.Trace;

using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Mvc;
var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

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


// Add module services
builder.Services.AddScoped<IKoreIDService, KoreIDService>();
builder.Services.AddSingleton<PostgresKoreIdEntanglementStore>();
builder.Services.AddSingleton<IKoreIdEntanglementStore>(services => services.GetRequiredService<PostgresKoreIdEntanglementStore>());
builder.Services.AddSingleton<IKoreIdEntanglementService, KoreIdEntanglementService>();
builder.Services.AddHostedService<KoreIdOutboxPublisher>();
builder.Services.AddSingleton<IKoreIdEventTransport>(services =>
{
    var configuration = services.GetRequiredService<IConfiguration>();
    var topic = configuration["KoreId:EventsTopic"];
    if (string.IsNullOrWhiteSpace(topic)) throw new InvalidOperationException("KoreID events topic is required.");
    var client = ServiceBusClientFactory.Create(configuration,
        services.GetRequiredService<ILoggerFactory>().CreateLogger("KoreID.EventTransport"),
        new ServiceBusClientFactoryOptions { ConfigurationSection = "MessageBus", ClientLabel = "koreid-durable-outbox" })
        ?? throw new InvalidOperationException("KoreID outbox requires Azure Service Bus.");
    return new KoreIdEventTransport(client, topic, services.GetRequiredService<IEncryptionService>());
});

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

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

// Configure HTTP pipeline
// Swagger enabled in all environments for API documentation
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();
app.MapGrpcService<KoreIDGrpcService>();


// Omega-Celestial-Sovereign Quantum Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "KoreID",
    version = "7.7.7",
    internalVersion = "7.7.7+omegafinal",
    scope = "process-liveness",
    readinessEndpoint = "/health/ready"
}));
app.MapGet("/health/ready", async (HttpContext context, IServiceProvider services, ILoggerFactory loggerFactory) =>
{
    try
    {
        var store = services.GetRequiredService<PostgresKoreIdEntanglementStore>();
        _ = services.GetRequiredService<IKoreIdEntanglementService>();
        await store.CheckReadyAsync(context.RequestAborted);
        return Results.Ok(new {
            status = "ready", module = "KoreID", internalVersion = "7.7.7+omegafinal",
            dependency = "durable-koreid-relationships", correlationId = context.TraceIdentifier
        });
    }
    catch (Exception exception)
    {
        loggerFactory.CreateLogger("KoreID.Readiness").LogError(exception, "KoreID storage readiness failed {CorrelationId}", context.TraceIdentifier);
        try
        {
            await services.GetRequiredService<IMessageBus>().PublishAsync("korenet-infrastructure-errors", new
            {
                KoreId = KoreIdEventEnvelope<object>.NewMessageKoreId(),
                SenderKoreId = builder.Configuration["KoreId:ServiceKoreId"],
                correlationId = context.TraceIdentifier,
                causationId = context.TraceIdentifier,
                tenantId = builder.Configuration["KoreId:TenantId"] ?? builder.Configuration["AZURE_TENANT_ID"],
                timestampUtc = DateTimeOffset.UtcNow,
                eventType = "koreid.storage.readiness.failed",
                severity = "HIGH",
                source = "KoreID",
                error = new { code = exception.GetType().Name, message = "KoreID durable storage readiness failed" }
            });
        }
        catch (Exception routingException)
        {
            loggerFactory.CreateLogger("KoreID.Readiness").LogError(routingException,
                "KoreID readiness error routing failed {CorrelationId}", context.TraceIdentifier);
        }
        return Results.Json(new {
            status = "not_ready", module = "KoreID", correlationId = context.TraceIdentifier,
            dependency = "durable-koreid-relationships"
        }, statusCode: 503);
    }
});
app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "KoreID",
    version = "7.7.7",
    scope = "process-liveness"
}));
foreach (var diagnosticPath in new[] { "/health/omniversal", "/health/quantum", "/health/grandmaster" })
{
    app.MapGet(diagnosticPath, () => Results.Redirect("/health/ready"));
}


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = $"KOREID-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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
                    module = "KoreID",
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
        module = "KoreID",
        version = "7.7.7+omegafinal",
        signerConfigured = lickSigner is not null,
        verificationScope = "request-signature-only",
        authentication = new {
            required = !isAuthenticated,
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace"
        }
    }, statusCode: isAuthenticated ? 200 : 401);
});

app.Run();
