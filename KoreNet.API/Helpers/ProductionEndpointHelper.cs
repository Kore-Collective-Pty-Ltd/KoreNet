using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Helpers
{
    /// <summary>
    /// Shared helper for controllers that previously returned synthetic 503 stubs.
    /// </summary>
    public static class ProductionEndpointHelper
    {
        public static IActionResult Resolve(ControllerBase controller, string operation) =>
            controller.HttpContext.RequestServices
                .GetRequiredService<IProductionEndpointResolver>()
                .Resolve(operation, LiveHealthResponses.ServiceName(controller));

        public static Task<IActionResult> ResolveAsync(
            ControllerBase controller,
            string operation,
            object? request = null,
            CancellationToken ct = default) =>
            controller.HttpContext.RequestServices
                .GetRequiredService<IProductionEndpointResolver>()
                .ResolveAsync(operation, LiveHealthResponses.ServiceName(controller), request, ct);

        public static Task<IActionResult> GfoExecuteAsync(
            ControllerBase controller,
            object? request = null,
            CancellationToken ct = default) =>
            ResolveAsync(controller, "gfo/execute", request, ct);

        public static Task<IActionResult> CrossIntegrationSyncAsync(
            ControllerBase controller,
            object? request = null,
            CancellationToken ct = default) =>
            ResolveAsync(controller, "cross-integration/sync", request, ct);

        public static Task<IActionResult> OrchestratorExecuteAsync(
            ControllerBase controller,
            object? request = null,
            CancellationToken ct = default) =>
            ResolveAsync(controller, "orchestrator/execute", request, ct);

        public static Task<IActionResult> CrossIntegrationStatusAsync(
            ControllerBase controller,
            CancellationToken ct = default) =>
            ResolveAsync(controller, "payment/cross-integration/status", null, ct);
    }
}
