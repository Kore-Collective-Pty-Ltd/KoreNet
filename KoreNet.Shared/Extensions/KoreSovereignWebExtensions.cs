using KoreNet.Common.Extensions;
using KoreNet.Common.Interfaces;
using KoreNet.Shared.Middleware;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using System.Text;
using System.Text.Json;

namespace KoreNet.Shared.Extensions;

/// <summary>
/// Master sovereign web extensions for ASP.NET Core services.
/// Call AddKoreNetSovereign() in Program.cs to wire all cross-cutting concerns:
///   - Correlation context middleware
///   - Audit request logging
///   - Standardized /healthz and /readyz endpoints
///   - Structured error event bus
///   - KoreChain event bus
/// </summary>
public static class KoreSovereignWebExtensions
{
    private static readonly JsonSerializerOptions HealthJsonOpts = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = true
    };

    /// <summary>
    /// Adds all KoreNet sovereign services to the DI container.
    /// Call this in WebApplicationBuilder.Services.
    /// </summary>
    public static IServiceCollection AddKoreNetSovereign(
        this IServiceCollection services,
        IConfiguration configuration,
        string serviceName,
        string serviceVersion = "77.7.38")
    {
        // Core common services (correlation, event buses, logger factory)
        services.AddKoreNetCommon(configuration);

        // Store service metadata for health endpoints
        services.AddSingleton(new KoreServiceMetadata(serviceName, serviceVersion));

        // Standard .NET health checks
        services.AddHealthChecks()
            .AddCheck("self", () => Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy($"{serviceName} v{serviceVersion} is alive"));

        return services;
    }

    /// <summary>
    /// Registers correlation and audit middleware in the ASP.NET Core pipeline.
    /// Call this after app.UseRouting() but before app.UseAuthorization().
    /// </summary>
    public static IApplicationBuilder UseKoreNetSovereign(
        this IApplicationBuilder app,
        string serviceName = "korenet-service")
    {
        // 1. Correlation context — must be first
        app.UseMiddleware<CorrelationMiddleware>(serviceName);

        // 2. Audit logging
        app.UseMiddleware<AuditMiddleware>();

        return app;
    }

    /// <summary>
    /// Maps the /healthz and /readyz endpoints.
    /// Call this after app.UseRouting() — typically app.MapKoreNetHealth().
    /// </summary>
    public static IEndpointRouteBuilder MapKoreNetHealth(
        this IEndpointRouteBuilder endpoints,
        string? serviceVersion = null)
    {
        // /healthz — liveness: is the process alive?
        endpoints.MapHealthChecks("/healthz", new HealthCheckOptions
        {
            Predicate = _ => true,
            ResponseWriter = WriteHealthResponse
        });

        // /readyz — readiness: can the service handle traffic?
        endpoints.MapHealthChecks("/readyz", new HealthCheckOptions
        {
            Predicate = check => check.Tags.Contains("readiness"),
            ResponseWriter = WriteHealthResponse
        });

        // /health — alias for liveness (Kubernetes default)
        endpoints.MapHealthChecks("/health", new HealthCheckOptions
        {
            Predicate = _ => true,
            ResponseWriter = WriteHealthResponse
        });

        // /metrics/health — Prometheus-compatible summary
        endpoints.MapGet("/metrics/health", async ctx =>
        {
            ctx.Response.ContentType = "text/plain";
            await ctx.Response.WriteAsync(
                $"# HELP korenet_service_up Is the KoreNet service up\n" +
                $"# TYPE korenet_service_up gauge\n" +
                $"korenet_service_up{{service=\"{serviceVersion ?? "unknown"}\"}} 1\n" +
                $"korenet_service_uptime_seconds{{}} {(long)(DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds}\n");
        });

        return endpoints;
    }

    private static async Task WriteHealthResponse(HttpContext context, HealthReport report)
    {
        context.Response.ContentType = "application/json";
        context.Response.StatusCode = report.Status switch
        {
            HealthStatus.Healthy => StatusCodes.Status200OK,
            HealthStatus.Degraded => StatusCodes.Status200OK,
            _ => StatusCodes.Status503ServiceUnavailable
        };

        var meta = context.RequestServices.GetService<KoreServiceMetadata>();
        var correlationAccessor = context.RequestServices.GetService<ICorrelationContextAccessor>();

        var payload = new
        {
            status = report.Status.ToString().ToLowerInvariant(),
            serviceName = meta?.ServiceName ?? "unknown",
            version = meta?.ServiceVersion ?? "unknown",
            correlationId = correlationAccessor?.Context?.CorrelationId ?? Guid.NewGuid().ToString("N"),
            timestamp = DateTime.UtcNow,
            uptime = (long)(DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
            environment = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production",
            region = Environment.GetEnvironmentVariable("AZURE_REGION") ?? "southafricanorth",
            cluster = Environment.GetEnvironmentVariable("CLUSTER_NAME") ?? "korenetprod",
            components = report.Entries.ToDictionary(
                e => e.Key,
                e => new
                {
                    status = e.Value.Status.ToString().ToLowerInvariant(),
                    description = e.Value.Description,
                    duration = e.Value.Duration.TotalMilliseconds
                })
        };

        var json = JsonSerializer.Serialize(payload, HealthJsonOpts);
        await context.Response.WriteAsync(json, Encoding.UTF8);
    }
}

/// <summary>Service metadata registered in DI for health endpoint responses.</summary>
public sealed record KoreServiceMetadata(string ServiceName, string ServiceVersion);
