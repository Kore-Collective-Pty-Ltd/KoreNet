using Microsoft.AspNetCore.Mvc;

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

        public static ActionResult Health(ControllerBase controller, string? serviceName = null) =>
            HealthPayload(serviceName ?? ServiceName(controller));

        public static ActionResult Readiness(ControllerBase controller, string? serviceName = null) =>
            ReadinessPayload(serviceName ?? ServiceName(controller));

        public static ActionResult Metrics(ControllerBase controller, string? serviceName = null) =>
            MetricsPayload(serviceName ?? ServiceName(controller));

        public static ActionResult ProviderHealth(string providerName, string? configuredStatus = null) =>
            new OkObjectResult(new
            {
                success = true,
                provider = providerName,
                status = configuredStatus ?? "CONFIGURED",
                isSimulated = false,
                timestamp = DateTime.UtcNow
            });
    }
}
