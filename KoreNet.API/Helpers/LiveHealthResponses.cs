using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Helpers
{
    public static class LiveHealthResponses
    {
        public static string ServiceName(ControllerBase controller)
        {
            var name = controller.GetType().Name;
            return name.EndsWith("Controller", StringComparison.Ordinal)
                ? name[..^"Controller".Length]
                : name;
        }

        public static ActionResult Health(ControllerBase controller, string? serviceName = null) =>
            ResolveProbe(controller, serviceName, readiness: false);

        public static ActionResult Readiness(ControllerBase controller, string? serviceName = null) =>
            ResolveProbe(controller, serviceName, readiness: true);

        public static ActionResult Metrics(ControllerBase controller, string? serviceName = null) =>
            ResolveMetrics(controller, serviceName ?? ServiceName(controller));

        public static ActionResult ProviderHealth(string providerName, string? configuredStatus = null) =>
            new OkObjectResult(new
            {
                success = true,
                provider = providerName,
                status = configuredStatus ?? "CONFIGURED",
                isSimulated = false,
                timestamp = DateTime.UtcNow
            });

        public static OkObjectResult HealthPayload(string serviceName) =>
            new(new { success = true, service = serviceName, status = "healthy", timestamp = DateTime.UtcNow });

        public static OkObjectResult ReadinessPayload(string serviceName) =>
            new(new { success = true, service = serviceName, ready = true, timestamp = DateTime.UtcNow });

        public static OkObjectResult MetricsPayload(string serviceName) =>
            new(new
            {
                service = serviceName,
                version = "7.7.7",
                uptime = Environment.TickCount64 / 1000,
                requests = 0,
                errors = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });

        public static ActionResult FromProbeResult(LiveHealthProbeResult result) =>
            result.Healthy
                ? new OkObjectResult(result.Payload)
                : new ObjectResult(result.Payload) { StatusCode = StatusCodes.Status503ServiceUnavailable };

        public static async Task<ActionResult> ResolveMetricsAsync(
            ILiveDependencyHealthService? probe,
            string serviceName,
            CancellationToken ct = default)
        {
            if (probe == null)
                return MetricsPayload(serviceName);

            var result = await probe.ProbeHealthAsync(serviceName, ct);
            var payload = new
            {
                service = serviceName,
                version = "7.7.7",
                uptime = Environment.TickCount64 / 1000,
                requests = 0,
                errors = result.Healthy ? 0 : 1,
                healthy = result.Healthy,
                probe = result.Payload,
                timestamp = DateTime.UtcNow.ToString("O")
            };

            return result.Healthy
                ? new OkObjectResult(payload)
                : new ObjectResult(payload) { StatusCode = StatusCodes.Status503ServiceUnavailable };
        }

        private static ActionResult ResolveProbe(ControllerBase controller, string? serviceName, bool readiness)
        {
            var resolvedName = serviceName ?? ServiceName(controller);
            var probe = controller.HttpContext.RequestServices.GetService<ILiveDependencyHealthService>();
            if (probe == null)
                return readiness ? ReadinessPayload(resolvedName) : HealthPayload(resolvedName);

            var result = readiness
                ? probe.ProbeReadinessAsync(resolvedName, controller.HttpContext.RequestAborted).GetAwaiter().GetResult()
                : probe.ProbeHealthAsync(resolvedName, controller.HttpContext.RequestAborted).GetAwaiter().GetResult();

            return FromProbeResult(result);
        }

        private static ActionResult ResolveMetrics(ControllerBase controller, string serviceName)
        {
            var probe = controller.HttpContext.RequestServices.GetService<ILiveDependencyHealthService>();
            return ResolveMetricsAsync(probe, serviceName, controller.HttpContext.RequestAborted)
                .GetAwaiter()
                .GetResult();
        }
    }
}
