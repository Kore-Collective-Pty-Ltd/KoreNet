using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Helpers
{
    public static class LiveHealthResponses
    {
        private static readonly HashSet<string> ProcessOnlyLivenessServices = new(StringComparer.OrdinalIgnoreCase)
        {
            "Rails",
            "Ull"
        };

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
            string.IsNullOrWhiteSpace(configuredStatus)
                ? new ObjectResult(new
                {
                    success = false,
                    provider = providerName,
                    status = "PROBE_REQUIRED",
                    error = "LIVE_PROVIDER_HEALTH_PROBE_REQUIRED",
                    timestamp = DateTime.UtcNow
                }) { StatusCode = StatusCodes.Status503ServiceUnavailable }
                : new OkObjectResult(new
                {
                    success = true,
                    provider = providerName,
                    status = configuredStatus,
                    isSimulated = false,
                    timestamp = DateTime.UtcNow
                });

        public static ObjectResult UnavailablePayload(string serviceName, string reason) =>
            new(new
            {
                success = false,
                service = serviceName,
                status = "unavailable",
                error = reason,
                timestamp = DateTime.UtcNow
            }) { StatusCode = StatusCodes.Status503ServiceUnavailable };

        public static ObjectResult UnavailableReadinessPayload(string serviceName, string reason) =>
            new(new
            {
                success = false,
                service = serviceName,
                ready = false,
                error = reason,
                timestamp = DateTime.UtcNow
            }) { StatusCode = StatusCodes.Status503ServiceUnavailable };

        public static ObjectResult HealthPayload(string serviceName) =>
            UnavailablePayload(serviceName, "LIVE_HEALTH_PROBE_REQUIRED");

        public static ObjectResult ReadinessPayload(string serviceName) =>
            UnavailableReadinessPayload(serviceName, "LIVE_READINESS_PROBE_REQUIRED");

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

        /// <summary>
        /// Process-alive liveness for services with no dependency surface (e.g. Rails, Ull).
        /// Returns HTTP 200 so k8s/deploy liveness gates see the process, but the payload
        /// asserts process liveness only — it never claims dependency health.
        /// </summary>
        public static OkObjectResult ProcessAlive(string serviceName) =>
            new(new
            {
                success = true,
                service = serviceName,
                status = "alive",
                livenessOnly = true,
                mode = "dotnet-primary",
                note = "process liveness only — dependency health is not asserted on this endpoint",
                timestamp = DateTime.UtcNow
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
                return UnavailablePayload(serviceName, "LIVE_HEALTH_PROBE_SERVICE_NOT_REGISTERED");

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
            if (!readiness && ProcessOnlyLivenessServices.Contains(resolvedName))
                return ProcessAlive(resolvedName);

            var probe = controller.HttpContext.RequestServices.GetService<ILiveDependencyHealthService>();
            if (probe == null)
                return readiness
                    ? UnavailableReadinessPayload(resolvedName, "LIVE_HEALTH_PROBE_SERVICE_NOT_REGISTERED")
                    : UnavailablePayload(resolvedName, "LIVE_HEALTH_PROBE_SERVICE_NOT_REGISTERED");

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
