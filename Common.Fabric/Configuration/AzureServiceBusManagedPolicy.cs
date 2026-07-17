using System;

namespace Common.Fabric.Configuration
{
    /// <summary>
    /// Enforces Azure Service Bus (managed) for messaging — no in-cluster RabbitMQ pods.
    ///
    /// A connection string is "managed" only when its host is a sub-domain of
    /// servicebus.windows.net (the Azure-managed Service Bus host).  The bare
    /// "Endpoint=sb://..." prefix is NOT sufficient on its own — anything can
    /// claim that prefix, including in-cluster RabbitMQ (e.g.
    /// "Endpoint=sb://rabbitmq.korenet/...") which is precisely what this
    /// policy exists to keep out of production.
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

            // Reject FIRST: any connection string carrying a forbidden fragment
            // (RabbitMQ host name, raw amqp:// / amqps:// scheme, in-cluster
            // RabbitMQ port, etc.) is non-managed regardless of the rest of the
            // string.  This must run BEFORE the "looks like Azure Service Bus"
            // accept-list so that a hostile connection string like
            // "Endpoint=sb://rabbitmq.korenet/;SharedAccessKeyName=..." cannot
            // slip past on the SB- prefix alone.
            foreach (var fragment in ForbiddenFragments)
            {
                if (normalized.Contains(fragment, StringComparison.OrdinalIgnoreCase))
                    return false;
            }

            // Accept ONLY when the connection string targets an Azure-managed
            // Service Bus host (*.servicebus.windows.net).  A bare
            // "Endpoint=sb://..." prefix is NOT sufficient on its own — it just
            // declares the scheme; the host still has to be Azure-managed.
            if (normalized.Contains(ManagedHostFragment, StringComparison.OrdinalIgnoreCase))
                return true;

            return false;
        }

        public static string? ValidateOrNull(string? connectionString) =>
            string.IsNullOrWhiteSpace(connectionString) || !IsManagedServiceEndpoint(connectionString)
                ? null
                : connectionString;
    }
}
