using System.Reflection;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Controllers;
using Microsoft.AspNetCore.Mvc.Filters;

namespace KoreNet.API.Filters;

public sealed class ProductionOperationalActionFilter : IAsyncActionFilter
{
    public async Task OnActionExecutionAsync(ActionExecutingContext context, ActionExecutionDelegate next)
    {
        if (context.ActionDescriptor is not ControllerActionDescriptor descriptor)
        {
            await next();
            return;
        }

        if (UnifiedGatewayHealthProbePolicy.IsProbe(context.HttpContext))
        {
            await next();
            return;
        }

        if (!TryResolveOperationalAction(descriptor, context, out var kind))
        {
            await next();
            return;
        }

        var guard = context.HttpContext.RequestServices.GetRequiredService<IProductionOperationalGuard>();
        var serviceName = descriptor.ControllerName;
        var ct = context.HttpContext.RequestAborted;
        var requestBody = descriptor.Parameters.Count > 0
            ? context.ActionArguments.Values.FirstOrDefault(v => v is not CancellationToken)
            : null;

        context.Result = kind switch
        {
            OperationalActionKind.Health => await guard.HealthAsync(serviceName, ct),
            OperationalActionKind.Readiness => await guard.ReadinessAsync(serviceName, ct),
            OperationalActionKind.Metrics => await guard.MetricsAsync(serviceName, ct),
            OperationalActionKind.GfoExecute => await guard.GfoExecuteAsync(serviceName, requestBody, ct),
            OperationalActionKind.CrossIntegrationSync => await guard.CrossIntegrationSyncAsync(serviceName, requestBody, ct),
            OperationalActionKind.OrchestratorExecute => await guard.OrchestratorExecuteAsync(serviceName, requestBody, ct),
            _ => await guard.ReadinessAsync(serviceName, ct)
        };
    }

    private static bool TryResolveOperationalAction(
        ControllerActionDescriptor descriptor,
        ActionExecutingContext context,
        out OperationalActionKind kind)
    {
        kind = default;
        var actionName = descriptor.ActionName;
        var path = context.HttpContext.Request.Path.Value ?? string.Empty;

        if (Matches(actionName, path, "health", OperationalActionKind.Health, out kind)
            || Matches(actionName, path, "readiness", OperationalActionKind.Readiness, out kind)
            || Matches(actionName, path, "metrics", OperationalActionKind.Metrics, out kind))
        {
            return descriptor.MethodInfo.GetCustomAttribute<SkipProductionOperationalGuardAttribute>() == null;
        }

        if (actionName.Contains("GfoExecute", StringComparison.OrdinalIgnoreCase)
            || path.Contains("/gfo/execute", StringComparison.OrdinalIgnoreCase))
        {
            kind = OperationalActionKind.GfoExecute;
            return descriptor.MethodInfo.GetCustomAttribute<SkipProductionOperationalGuardAttribute>() == null;
        }

        if (actionName.Contains("CrossIntegrationSync", StringComparison.OrdinalIgnoreCase)
            || path.Contains("/cross-integration/sync", StringComparison.OrdinalIgnoreCase))
        {
            kind = OperationalActionKind.CrossIntegrationSync;
            return descriptor.MethodInfo.GetCustomAttribute<SkipProductionOperationalGuardAttribute>() == null;
        }

        if (actionName.Contains("OrchestratorExecute", StringComparison.OrdinalIgnoreCase)
            || path.Contains("/orchestrator/execute", StringComparison.OrdinalIgnoreCase))
        {
            kind = OperationalActionKind.OrchestratorExecute;
            return descriptor.MethodInfo.GetCustomAttribute<SkipProductionOperationalGuardAttribute>() == null;
        }

        return false;
    }

    private static bool Matches(
        string actionName,
        string path,
        string token,
        OperationalActionKind kind,
        out OperationalActionKind resolvedKind)
    {
        resolvedKind = kind;
        if (!actionName.Contains(token, StringComparison.OrdinalIgnoreCase)
            && !path.Contains($"/{token}", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        return kind is OperationalActionKind.Health
            or OperationalActionKind.Readiness
            or OperationalActionKind.Metrics;
    }

    private enum OperationalActionKind
    {
        Health,
        Readiness,
        Metrics,
        GfoExecute,
        CrossIntegrationSync,
        OrchestratorExecute
    }
}

[AttributeUsage(AttributeTargets.Method)]
public sealed class SkipProductionOperationalGuardAttribute : Attribute;
