using System;
using System.Collections.Generic;
using Azure.Core;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Configuration;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// (Slice G) Centralised <see cref="ServiceBusClient"/> factory that prefers Workload Identity
    /// (FQDN + <see cref="DefaultAzureCredential"/>) over connection strings, with a documented
    /// connection-string fallback for environments where Workload Identity is not yet provisioned.
    /// </summary>
    /// <remarks>
    /// Resolution order, per call:
    /// <list type="number">
    ///   <item><description>FQDN from the supplied configuration section keys.</description></item>
    ///   <item><description>FQDN from the configured FQDN env vars (defaults to
    ///     <c>SERVICE_BUS_NAMESPACE_FQDN</c> / <c>AZURE_SERVICEBUS_FQDN</c>, but callers
    ///     can pass a scoped list — required for distinct namespaces e.g. signal vs bond).</description></item>
    ///   <item><description>Connection string from the supplied configuration section keys
    ///     (and any explicit additional flat keys — required when the IConfiguration key the
    ///     deployment injects is NOT nested under the section).</description></item>
    ///   <item><description>Connection string from the configured env vars (defaults to
    ///     <c>AZURE_SERVICEBUS_CONNECTION_STRING</c> / <c>AZURE_SERVICE_BUS_CONNECTION_STRING</c> /
    ///     <c>SERVICEBUS_CONNECTION_STRING</c> / <c>SERVICE_BUS_CONNECTION_STRING</c> /
    ///     <c>MessageBus__ServiceBusConnectionString</c>, but callers can pass a scoped list).</description></item>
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
        // Default global env-var names. Callers operating against a distinct namespace
        // (e.g. the bond bus) MUST pass scoped names via ServiceBusClientFactoryOptions
        // or they will fall through to the SIGNAL bus env vars and silently misroute.
        internal static readonly IReadOnlyList<string> DefaultFqdnEnvVars = new[]
        {
            "SERVICE_BUS_NAMESPACE_FQDN",
            "AZURE_SERVICEBUS_FQDN",
        };

        internal static readonly IReadOnlyList<string> DefaultConnectionStringEnvVars = new[]
        {
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            "AZURE_SERVICE_BUS_CONNECTION_STRING",
            "SERVICEBUS_CONNECTION_STRING",
            "SERVICE_BUS_CONNECTION_STRING",
            "MessageBus__ServiceBusConnectionString",
        };

        internal static readonly IReadOnlyList<string> DefaultFqdnSectionKeys = new[]
        {
            "NamespaceFqdn",
            "ServiceBusNamespaceFqdn",
            "Fqdn",
        };

        internal static readonly IReadOnlyList<string> DefaultConnectionStringSectionKeys = new[]
        {
            "ConnectionString",
            "ServiceBusConnectionString",
        };

        /// <summary>
        /// Simple overload: looks up FQDN and connection string under <paramref name="configurationSection"/>
        /// using the default key names and global env vars.  Use this for the signal bus or any caller
        /// that is happy with the default global env-var fallback.
        /// </summary>
        /// <remarks>
        /// WARNING: do not use this overload for a SECONDARY namespace (e.g. the bond bus).  The default
        /// env vars (<c>AZURE_SERVICEBUS_CONNECTION_STRING</c>, <c>SERVICEBUS_CONNECTION_STRING</c>) point
        /// at the SIGNAL bus.  A bond caller whose section lookup misses will fall through to the signal
        /// env vars and silently misroute.  Use <see cref="Create(IConfiguration, ILogger, ServiceBusClientFactoryOptions)"/>
        /// with scoped env vars for any secondary namespace.
        /// </remarks>
        public static ServiceBusClient? Create(
            IConfiguration configuration,
            ILogger logger,
            string? configurationSection = null,
            string clientLabel = "service-bus")
        {
            return Create(configuration, logger, new ServiceBusClientFactoryOptions
            {
                ConfigurationSection = configurationSection,
                ClientLabel = clientLabel,
            });
        }

        /// <summary>
        /// Full overload: caller supplies an explicit options object describing config-key and
        /// env-var lookup, plus optional <see cref="ServiceBusClientOptions"/> for retry policy
        /// / transport.  Use this overload for the bond bus or any caller that needs a scoped
        /// env-var fallback or a custom retry policy.
        /// </summary>
        public static ServiceBusClient? Create(
            IConfiguration configuration,
            ILogger logger,
            ServiceBusClientFactoryOptions options)
        {
            ArgumentNullException.ThrowIfNull(configuration);
            ArgumentNullException.ThrowIfNull(logger);
            ArgumentNullException.ThrowIfNull(options);

            var fqdn = ResolveFqdn(configuration, options);
            if (!string.IsNullOrWhiteSpace(fqdn))
            {
                return TryConstruct(
                    () => options.ClientOptions is null
                        ? new ServiceBusClient(fqdn, CreateTokenCredential())
                        : new ServiceBusClient(fqdn, CreateTokenCredential(), options.ClientOptions),
                    logger,
                    options.ClientLabel,
                    mode: "Workload Identity",
                    detail: $"FQDN={fqdn}");
            }

            var rawConn = ResolveConnectionString(configuration, options);
            var managedConn = AzureServiceBusManagedPolicy.ValidateOrNull(rawConn);

            if (!string.IsNullOrWhiteSpace(managedConn))
            {
                return TryConstruct(
                    () => options.ClientOptions is null
                        ? new ServiceBusClient(managedConn)
                        : new ServiceBusClient(managedConn, options.ClientOptions),
                    logger,
                    options.ClientLabel,
                    mode: "connection-string fallback (managed endpoint)",
                    detail: null);
            }

            if (!string.IsNullOrWhiteSpace(rawConn))
            {
                logger.LogWarning(
                    "ServiceBusClientFactory[{Label}]: rejected connection string — does not point at " +
                    "an Azure managed Service Bus endpoint (production policy: no RabbitMQ / no in-cluster broker)",
                    options.ClientLabel);
            }
            else
            {
                logger.LogWarning(
                    "ServiceBusClientFactory[{Label}]: no Workload Identity FQDN and no managed " +
                    "connection string configured; client disabled",
                    options.ClientLabel);
            }

            return null;
        }

        /// <summary>
        /// Lookup variant for callers that already have the FQDN / connection string in hand
        /// (e.g. a legacy env-var fallback after the section lookup missed).  Goes through
        /// the same managed-endpoint policy and the same try/catch as <see cref="Create(IConfiguration, ILogger, ServiceBusClientFactoryOptions)"/>.
        /// </summary>
        public static ServiceBusClient? CreateFromExplicit(
            string? namespaceFqdn,
            string? connectionString,
            ILogger logger,
            string clientLabel = "service-bus",
            ServiceBusClientOptions? clientOptions = null)
        {
            ArgumentNullException.ThrowIfNull(logger);

            if (!string.IsNullOrWhiteSpace(namespaceFqdn))
            {
                return TryConstruct(
                    () => clientOptions is null
                        ? new ServiceBusClient(namespaceFqdn, CreateTokenCredential())
                        : new ServiceBusClient(namespaceFqdn, CreateTokenCredential(), clientOptions),
                    logger,
                    clientLabel,
                    mode: "Workload Identity",
                    detail: $"FQDN={namespaceFqdn}");
            }

            var managedConn = AzureServiceBusManagedPolicy.ValidateOrNull(connectionString);
            if (!string.IsNullOrWhiteSpace(managedConn))
            {
                return TryConstruct(
                    () => clientOptions is null
                        ? new ServiceBusClient(managedConn)
                        : new ServiceBusClient(managedConn, clientOptions),
                    logger,
                    clientLabel,
                    mode: "connection-string fallback (managed endpoint)",
                    detail: null);
            }

            logger.LogWarning(
                "ServiceBusClientFactory[{Label}]: no Workload Identity FQDN and no managed " +
                "connection string supplied; client disabled",
                clientLabel);
            return null;
        }

        private static TokenCredential CreateTokenCredential()
        {
            if (!string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE")))
            {
                return new WorkloadIdentityCredential();
            }
            return new DefaultAzureCredential();
        }

        private static ServiceBusClient? TryConstruct(
            Func<ServiceBusClient> factory,
            ILogger logger,
            string clientLabel,
            string mode,
            string? detail)
        {
            try
            {
                var client = factory();
                if (detail is null)
                {
                    logger.LogInformation(
                        "ServiceBusClientFactory[{Label}]: using {Mode}", clientLabel, mode);
                }
                else
                {
                    logger.LogInformation(
                        "ServiceBusClientFactory[{Label}]: using {Mode} ({Detail})",
                        clientLabel, mode, detail);
                }
                return client;
            }
            catch (Exception ex)
            {
                logger.LogError(ex,
                    "ServiceBusClientFactory[{Label}]: failed to construct ServiceBusClient via {Mode}; " +
                    "returning null (fail-closed)",
                    clientLabel, mode);
                return null;
            }
        }

        // appsettings/envsubst-style placeholders ("${VAR}", "#{VAR}#") mean the value was
        // never substituted. Treating them as real values shadows env-var fallbacks and
        // produces endpoints the managed-endpoint policy must reject — skip them instead.
        internal static bool IsUnresolvedPlaceholder(string? value)
        {
            if (string.IsNullOrWhiteSpace(value))
            {
                return false;
            }

            var trimmed = value.Trim();
            return trimmed.StartsWith("${", StringComparison.Ordinal)
                || trimmed.StartsWith("#{", StringComparison.Ordinal);
        }

        private static string? ResolveFqdn(IConfiguration configuration, ServiceBusClientFactoryOptions options)
        {
            if (!string.IsNullOrWhiteSpace(options.ConfigurationSection))
            {
                var section = configuration.GetSection(options.ConfigurationSection);
                foreach (var key in options.FqdnSectionKeys)
                {
                    var value = section[key];
                    if (!string.IsNullOrWhiteSpace(value) && !IsUnresolvedPlaceholder(value))
                    {
                        return value.Trim();
                    }
                }
            }

            foreach (var envVar in options.FqdnEnvVars)
            {
                var value = Environment.GetEnvironmentVariable(envVar);
                if (!string.IsNullOrWhiteSpace(value) && !IsUnresolvedPlaceholder(value))
                {
                    return value.Trim();
                }
            }

            return null;
        }

        private static string? ResolveConnectionString(
            IConfiguration configuration,
            ServiceBusClientFactoryOptions options)
        {
            if (!string.IsNullOrWhiteSpace(options.ConfigurationSection))
            {
                var section = configuration.GetSection(options.ConfigurationSection);
                foreach (var key in options.ConnectionStringSectionKeys)
                {
                    var value = section[key];
                    if (!string.IsNullOrWhiteSpace(value) && !IsUnresolvedPlaceholder(value))
                    {
                        return value;
                    }
                }
            }

            // Additional FLAT IConfiguration keys (not nested under the section).  Required
            // when the deployment injects e.g. "Events__ServiceBus__BondConnectionString"
            // which IConfiguration sees as "Events:ServiceBus:BondConnectionString" — a flat
            // sibling of the section, not a child of it.
            foreach (var key in options.AdditionalConnectionStringConfigKeys)
            {
                var value = configuration[key];
                if (!string.IsNullOrWhiteSpace(value) && !IsUnresolvedPlaceholder(value))
                {
                    return value;
                }
            }

            foreach (var envVar in options.ConnectionStringEnvVars)
            {
                var value = Environment.GetEnvironmentVariable(envVar);
                if (!string.IsNullOrWhiteSpace(value) && !IsUnresolvedPlaceholder(value))
                {
                    return value;
                }
            }

            return null;
        }
    }

    /// <summary>
    /// Options for <see cref="ServiceBusClientFactory.Create(IConfiguration, ILogger, ServiceBusClientFactoryOptions)"/>.
    /// All lists default to the global defaults; callers operating against a SECONDARY namespace
    /// (e.g. bond bus) MUST supply scoped lists or the section-miss fallback will silently misroute.
    /// </summary>
    public sealed class ServiceBusClientFactoryOptions
    {
        /// <summary>
        /// Configuration section prefix to look up FQDN / connection string under, e.g.
        /// <c>"Events:ServiceBus"</c>.  May be null.
        /// </summary>
        public string? ConfigurationSection { get; init; }

        /// <summary>
        /// Human-readable label used in log lines.
        /// </summary>
        public string ClientLabel { get; init; } = "service-bus";

        /// <summary>
        /// Key names within <see cref="ConfigurationSection"/> to look up the FQDN.  Defaults to
        /// <c>NamespaceFqdn</c> / <c>ServiceBusNamespaceFqdn</c> / <c>Fqdn</c>.
        /// </summary>
        public IReadOnlyList<string> FqdnSectionKeys { get; init; } =
            ServiceBusClientFactory.DefaultFqdnSectionKeys;

        /// <summary>
        /// Key names within <see cref="ConfigurationSection"/> to look up the connection string.
        /// Defaults to <c>ConnectionString</c> / <c>ServiceBusConnectionString</c>.
        /// </summary>
        public IReadOnlyList<string> ConnectionStringSectionKeys { get; init; } =
            ServiceBusClientFactory.DefaultConnectionStringSectionKeys;

        /// <summary>
        /// Additional FLAT IConfiguration keys (NOT nested under the section) to consult for the
        /// connection string after section lookup misses.  Required when the deployment injects
        /// e.g. <c>Events__ServiceBus__BondConnectionString</c> which IConfiguration sees as
        /// <c>Events:ServiceBus:BondConnectionString</c> — a flat sibling of the section, not a
        /// child of it.  Defaults to an empty list.
        /// </summary>
        public IReadOnlyList<string> AdditionalConnectionStringConfigKeys { get; init; } =
            Array.Empty<string>();

        /// <summary>
        /// Environment variable names to consult for the FQDN after configuration lookups miss.
        /// Defaults to the global signal-bus env vars
        /// (<c>SERVICE_BUS_NAMESPACE_FQDN</c> / <c>AZURE_SERVICEBUS_FQDN</c>).
        /// Callers operating against a secondary namespace MUST override this with a scoped list.
        /// </summary>
        public IReadOnlyList<string> FqdnEnvVars { get; init; } =
            ServiceBusClientFactory.DefaultFqdnEnvVars;

        /// <summary>
        /// Environment variable names to consult for the connection string after configuration
        /// lookups miss.  Defaults to the global signal-bus env vars.  Callers operating against
        /// a secondary namespace MUST override this with a scoped list (e.g.
        /// <c>AZURE_SERVICEBUS_BOND_CONNECTION_STRING</c>) or pass an empty list to disable the
        /// env-var fallback entirely.
        /// </summary>
        public IReadOnlyList<string> ConnectionStringEnvVars { get; init; } =
            ServiceBusClientFactory.DefaultConnectionStringEnvVars;

        /// <summary>
        /// Optional <see cref="Azure.Messaging.ServiceBus.ServiceBusClientOptions"/> to pass to
        /// the <see cref="ServiceBusClient"/> constructor.  Use this to preserve custom retry
        /// policy / transport type when migrating from manually-constructed clients.  Defaults
        /// to <c>null</c> (the SDK defaults apply: AmqpTcp transport, 3 retries, 0.8s base delay).
        /// </summary>
        public ServiceBusClientOptions? ClientOptions { get; init; }
    }
}
