using Common.Fabric;
using Common.Fabric.Auth;
using KoreOps.Module.Services;
using Common.Fabric.Messaging;
using KoreNet.Messaging.Extensions;
using KoreNet.Common.Persistence;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddKoreNetMessaging(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);

builder.Services.AddControllers();
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);
builder.Services.AddAuthorization();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

var postgresConnectionString = KoreOpsPostgres.Resolve(builder.Configuration);
KoreOpsEncryptionConfiguration.Validate(builder.Configuration);
builder.Services.AddSingleton<System.Data.Common.DbDataSource>(_ => KoreDb.CreateDataSource(postgresConnectionString, KoreDb.Provider(builder.Configuration)));
builder.Services.AddHealthChecks().AddCheck<KoreOpsPostgresHealthCheck>("azure-postgres", tags: new[] { "ready" });
builder.Services.AddHttpClient();
builder.Services.AddHttpContextAccessor();

// Register the module's UETR search service. Optional cross-module UETR search
// dependencies (IKorePulse/IKoreValues/IKoreID/... UetrSearchService) are
// injected as nullable params — absent when this Host runs standalone, which
// is the sovereign-grade per-module deployment topology.
builder.Services.AddScoped<IKoreOpsUetrSearchService, KoreOpsUetrSearchService>();

var app = builder.Build();

app.Use(async (context, next) =>
{
    var incoming = context.Request.Headers["x-correlation-id"].FirstOrDefault();
    var correlationId = Guid.TryParse(incoming, out var parsed) ? parsed.ToString() : Guid.NewGuid().ToString();
    context.TraceIdentifier = correlationId;
    context.Response.Headers["x-correlation-id"] = correlationId;
    try
    {
        await next(context);
    }
    catch (OperationCanceledException) when (context.RequestAborted.IsCancellationRequested)
    {
        app.Logger.LogWarning("KoreOps request disconnected: {CorrelationId}", correlationId);
    }
    catch (Exception exception)
    {
        app.Logger.LogError("KoreOps request failed: {CorrelationId} {ErrorType}", correlationId, exception.GetType().Name);
        try
        {
            var bus = context.RequestServices.GetRequiredService<IMessageBus>();
            await bus.PublishAsync("korenet-infrastructure-errors", new
            {
                correlationId,
                causationId = correlationId,
                timestampUtc = DateTime.UtcNow,
                severity = "HIGH",
                source = "KoreOps.Module",
                eventType = "koreops.request.failed",
                error = new { code = "KOREOPS_LOOKUP_UNAVAILABLE", category = "infrastructure", message = "KoreOps lookup dependency failed." }
            }).WaitAsync(TimeSpan.FromSeconds(2));
        }
        catch (Exception routingException)
        {
            app.Logger.LogError("KoreOps error publication failed: {CorrelationId} {ErrorType}", correlationId, routingException.GetType().Name);
        }
        if (!context.Response.HasStarted)
        {
            context.Response.StatusCode = StatusCodes.Status503ServiceUnavailable;
            await context.Response.WriteAsJsonAsync(new { error = "KOREOPS_LOOKUP_UNAVAILABLE", correlationId });
        }
    }
});

app.UseSwagger();
app.UseSwaggerUI();
app.UseRouting();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live", new HealthCheckOptions { Predicate = _ => false });
app.MapHealthChecks("/health/ready");
app.MapGet("/", () => Results.Redirect("/swagger"));

app.Run();
