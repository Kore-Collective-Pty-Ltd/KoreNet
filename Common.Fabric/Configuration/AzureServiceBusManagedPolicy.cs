using System;

namespace Common.Fabric.Configuration
{
    /// <summary>
    /// Enforces Azure Service Bus (managed) for messaging — no in-cluster RabbitMQ pods.
    /// </summary>
    public static class AzureServiceBusManagedPolicy
    {
        public const string ManagedHostFragment = "servicebus.windows.net";

        private static readonly string[] ForbiddenFragments =
        {
            "rabbitmq",
            "amqp://",
            "amqps://",
            ":5672",
            "rabbitmq.korenet",
            "korenet-rabbitmq",
            ".svc.cluster.local:5672"
        };

        public static bool IsManagedServiceEndpoint(string? connectionString)
        {
            if (string.IsNullOrWhiteSpace(connectionString))
                return false;

            var normalized = connectionString.Trim();

            if (normalized.Contains(ManagedHostFragment, StringComparison.OrdinalIgnoreCase)
                || normalized.StartsWith("Endpoint=sb://", StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }

            foreach (var fragment in ForbiddenFragments)
            {
                if (normalized.Contains(fragment, StringComparison.OrdinalIgnoreCase))
                    return false;
            }

            return false;
        }

        public static string? ValidateOrNull(string? connectionString) =>
            string.IsNullOrWhiteSpace(connectionString) || !IsManagedServiceEndpoint(connectionString)
                ? null
                : connectionString;
    }
}
