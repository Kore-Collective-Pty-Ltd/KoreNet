using System;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Configuration;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Messaging
{
    /// <summary>
    /// (Slice G) Centralised <see cref="ServiceBusClient"/> factory that prefers Workload Identity
    /// (FQDN + <see cref="DefaultAzureCredential"/>) over connection strings, with a documented
    /// connection-string fallback for environments where Workload Identity is not yet provisioned.
    /// </summary>
    /// <remarks>
    /// Resolution order, per call:
    /// <list type="number">
    ///   <item>
    ///     <description>
    ///       FQDN from the supplied configuration section: <c>{section}:NamespaceFqdn</c> or
    ///       <c>{section}:ServiceBusNamespaceFqdn</c>.
    ///     </description>
    ///   </item>
    ///   <item>
    ///     <description>
    ///       FQDN from process environment: <c>SERVICE_BUS_NAMESPACE_FQDN</c> or
    ///       <c>AZURE_SERVICEBUS_FQDN</c>.
    ///     </description>
    ///   </item>
    ///   <item>
    ///     <description>
    ///       Connection string from the supplied configuration section: <c>{section}:ConnectionString</c>
    ///       or <c>{section}:ServiceBusConnectionString</c>.  Rejected if it points at an
    ///       in-cluster RabbitMQ endpoint (see <see cref="AzureServiceBusManagedPolicy"/>).
    ///     </description>
    ///   </item>
    ///   <item>
    ///     <description>
    ///       Connection string from process environment, in order: <c>AZURE_SERVICEBUS_CONNECTION_STRING</c>,
    ///       <c>SERVICEBUS_CONNECTION_STRING</c>, <c>MessageBus__ServiceBusConnectionString</c>.  Rejected
    ///       if it points at RabbitMQ (production policy: managed Service Bus only).
    ///     </description>
    ///   </item>
    /// </list>
    /// <para>
    /// If no FQDN and no managed connection string is found, the factory returns <c>null</c>.  Callers
    /// must treat <c>null</c> as a hard fail and log a warning so the operator can see the publisher
    /// is disabled (do NOT silently retry).
    /// </para>
    /// <para>
    /// Token acquisition is lazy: <see cref="DefaultAzureCredential"/> does not authenticate until the
    /// first send/receive.  If the workload identity is misconfigured at runtime, the SDK surfaces
    /// <see cref="ServiceBusException"/> on the next operation — never silently — which honours the
    /// "fail-closed on token failure" requirement.
    /// </para>
    /// </remarks>
    public static class ServiceBusClientFactory
    {
        /// <summary>
        /// Builds a <see cref="ServiceBusClient"/> using Workload Identity if an FQDN is configured,
        /// otherwise falls back to a managed-Service-Bus connection string.  Returns <c>null</c> when
        /// neither is configured.
        /// </summary>
        /// <param name="configuration">Application configuration.</param>
        /// <param name="logger">Logger used to record which authentication mode was selected.</param>
        /// <param name="configurationSection">
        ///   Optional configuration prefix to look up FQDN / connection string under.  E.g.
        ///   <c>"Events:ServiceBus"</c>.  When non-empty, <c>{section}:NamespaceFqdn</c> and
        ///   <c>{section}:ConnectionString</c> are consulted before environment variables.
        /// </param>
        /// <param name="clientLabel">
        ///   Human-readable label used in log lines so operators can tell which publisher selected
        ///   which auth mode.  Defaults to <c>"service-bus"</c>.
        /// </param>
        /// <returns>
        ///   A configured client, or <c>null</c> if no usable configuration was found.  Caller is
        ///   responsible for disposing the returned client.
        /// </returns>
        public static ServiceBusClient? Create(
            IConfiguration configuration,
            ILogger logger,
            string? configurationSection = null,
            string clientLabel = "service-bus")
        {
            ArgumentNullException.ThrowIfNull(configuration);
            ArgumentNullException.ThrowIfNull(logger);

            var fqdn = ResolveFqdn(configuration, configurationSection);
            if (!string.IsNullOrWhiteSpace(fqdn))
            {
                logger.LogInformation(
                    "ServiceBusClientFactory[{Label}]: using Workload Identity (FQDN={Fqdn})",
                    clientLabel,
                    fqdn);
                return new ServiceBusClient(fqdn, new DefaultAzureCredential());
            }

            var rawConn = ResolveConnectionString(configuration, configurationSection);
            var managedConn = AzureServiceBusManagedPolicy.ValidateOrNull(rawConn);

            if (!string.IsNullOrWhiteSpace(managedConn))
            {
                logger.LogInformation(
                    "ServiceBusClientFactory[{Label}]: using connection-string fallback (managed endpoint)",
                    clientLabel);
                return new ServiceBusClient(managedConn);
            }

            if (!string.IsNullOrWhiteSpace(rawConn))
            {
                logger.LogWarning(
                    "ServiceBusClientFactory[{Label}]: rejected connection string — does not point at " +
                    "an Azure managed Service Bus endpoint (production policy: no RabbitMQ / no in-cluster broker)",
                    clientLabel);
            }
            else
            {
                logger.LogWarning(
                    "ServiceBusClientFactory[{Label}]: no Workload Identity FQDN and no managed " +
                    "connection string configured; client disabled",
                    clientLabel);
            }

            return null;
        }

        /// <summary>
        /// Lookup variant for callers that already have a section-bound options object containing
        /// an FQDN and an optional connection string.  Behaves identically to <see cref="Create"/>
        /// but does not consult <paramref name="configuration"/>.  Useful for hosted services that
        /// resolve options once via <c>IOptions&lt;T&gt;</c>.
        /// </summary>
        public static ServiceBusClient? CreateFromExplicit(
            string? namespaceFqdn,
            string? connectionString,
            ILogger logger,
            string clientLabel = "service-bus")
        {
            ArgumentNullException.ThrowIfNull(logger);

            if (!string.IsNullOrWhiteSpace(namespaceFqdn))
            {
                logger.LogInformation(
                    "ServiceBusClientFactory[{Label}]: using Workload Identity (FQDN={Fqdn})",
                    clientLabel,
                    namespaceFqdn);
                return new ServiceBusClient(namespaceFqdn, new DefaultAzureCredential());
            }

            var managedConn = AzureServiceBusManagedPolicy.ValidateOrNull(connectionString);
            if (!string.IsNullOrWhiteSpace(managedConn))
            {
                logger.LogInformation(
                    "ServiceBusClientFactory[{Label}]: using connection-string fallback (managed endpoint)",
                    clientLabel);
                return new ServiceBusClient(managedConn);
            }

            logger.LogWarning(
                "ServiceBusClientFactory[{Label}]: no Workload Identity FQDN and no managed " +
                "connection string supplied; client disabled",
                clientLabel);
            return null;
        }

        private static string? ResolveFqdn(IConfiguration configuration, string? configurationSection)
        {
            if (!string.IsNullOrWhiteSpace(configurationSection))
            {
                var section = configuration.GetSection(configurationSection);
                var fromSection = section["NamespaceFqdn"]
                    ?? section["ServiceBusNamespaceFqdn"]
                    ?? section["Fqdn"];
                if (!string.IsNullOrWhiteSpace(fromSection))
                {
                    return fromSection.Trim();
                }
            }

            var fromEnv = Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_FQDN");
            return string.IsNullOrWhiteSpace(fromEnv) ? null : fromEnv.Trim();
        }

        private static string? ResolveConnectionString(IConfiguration configuration, string? configurationSection)
        {
            if (!string.IsNullOrWhiteSpace(configurationSection))
            {
                var section = configuration.GetSection(configurationSection);
                var fromSection = section["ConnectionString"]
                    ?? section["ServiceBusConnectionString"];
                if (!string.IsNullOrWhiteSpace(fromSection))
                {
                    return fromSection;
                }
            }

            return Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("MessageBus__ServiceBusConnectionString");
        }
    }
}
