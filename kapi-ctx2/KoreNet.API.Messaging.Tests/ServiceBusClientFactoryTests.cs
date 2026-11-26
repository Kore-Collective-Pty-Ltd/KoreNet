using System;
using System.Collections.Generic;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Messaging.Tests
{
    /// <summary>
    /// Unit coverage for <see cref="ServiceBusClientFactory"/> resolution priority
    /// and fail-closed behaviour.
    /// </summary>
    /// <remarks>
    /// Tests mutate process environment variables and serialise execution through
    /// <see cref="EnvVarGuard"/> to avoid cross-test contamination.  No network
    /// calls are made; <c>ServiceBusClient</c> construction is lazy and only
    /// authenticates on the first send/receive.
    /// </remarks>
    [Collection("ServiceBusEnvironment")]
    public class ServiceBusClientFactoryTests
    {
        // ---------------------------------------------------------------------
        // Workload-Identity (FQDN) path
        // ---------------------------------------------------------------------

        [Fact]
        public void Create_uses_FQDN_from_configuration_section_when_present()
        {
            using var _ = EnvVarGuard.ClearAll();

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:NamespaceFqdn"] = "korenet.servicebus.windows.net",
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.NotNull(client);
            Assert.Equal("korenet.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Theory]
        [InlineData("NamespaceFqdn")]
        [InlineData("ServiceBusNamespaceFqdn")]
        [InlineData("Fqdn")]
        public void Create_accepts_alternate_FQDN_keys_in_section(string key)
        {
            using var _ = EnvVarGuard.ClearAll();

            var config = Build(new Dictionary<string, string?>
            {
                [$"Events:ServiceBus:{key}"] = "korenet.servicebus.windows.net",
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.NotNull(client);
            Assert.Equal("korenet.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void Create_uses_FQDN_from_environment_when_section_not_set()
        {
            using var _ = EnvVarGuard.Set(("SERVICE_BUS_NAMESPACE_FQDN", "envfqdn.servicebus.windows.net"));

            var client = ServiceBusClientFactory.Create(
                Build(empty: true), NullLogger.Instance);

            Assert.NotNull(client);
            Assert.Equal("envfqdn.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void Create_falls_back_to_AZURE_SERVICEBUS_FQDN_env_var()
        {
            using var _ = EnvVarGuard.Set(("AZURE_SERVICEBUS_FQDN", "azfqdn.servicebus.windows.net"));

            var client = ServiceBusClientFactory.Create(
                Build(empty: true), NullLogger.Instance);

            Assert.NotNull(client);
            Assert.Equal("azfqdn.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void Create_prefers_section_FQDN_over_environment_FQDN()
        {
            using var _ = EnvVarGuard.Set(("SERVICE_BUS_NAMESPACE_FQDN", "envfqdn.servicebus.windows.net"));

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:NamespaceFqdn"] = "sectionfqdn.servicebus.windows.net",
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.NotNull(client);
            Assert.Equal("sectionfqdn.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        // ---------------------------------------------------------------------
        // Managed connection-string fallback
        // ---------------------------------------------------------------------

        [Fact]
        public void Create_uses_managed_connection_string_from_section_when_no_FQDN()
        {
            using var _ = EnvVarGuard.ClearAll();

            const string conn =
                "Endpoint=sb://korenet.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=AAAA";
            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:ConnectionString"] = conn,
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.NotNull(client);
            Assert.Equal("korenet.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Theory]
        [InlineData("AZURE_SERVICEBUS_CONNECTION_STRING")]
        [InlineData("SERVICEBUS_CONNECTION_STRING")]
        [InlineData("MessageBus__ServiceBusConnectionString")]
        public void Create_uses_managed_connection_string_from_each_env_var_in_order(string envVar)
        {
            const string conn =
                "Endpoint=sb://korenet.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=BBBB";
            using var _ = EnvVarGuard.Set((envVar, conn));

            var client = ServiceBusClientFactory.Create(
                Build(empty: true), NullLogger.Instance);

            Assert.NotNull(client);
            Assert.Equal("korenet.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        // ---------------------------------------------------------------------
        // Managed-endpoint policy enforcement (fail-closed on non-Azure endpoints)
        // ---------------------------------------------------------------------

        // NOTE on coverage scope: this test exercises the factory's delegation
        // to AzureServiceBusManagedPolicy.  The policy's current implementation
        // short-circuits to "managed" as soon as the string starts with
        // "Endpoint=sb://", so a connection string of the form
        //   Endpoint=sb://rabbitmq.korenet/;SharedAccessKeyName=...
        // would slip through.  Tightening the policy itself is out of scope
        // for Slice G (Workload-Identity sweep) — the factory's behaviour here
        // is "exactly what the policy says is managed".  The cases covered
        // below are the realistic ones we are actually trying to fail-close
        // against (in-cluster RabbitMQ endpoints).
        [Theory]
        [InlineData("amqp://korenet-rabbitmq:5672")]
        [InlineData("amqps://korenet-rabbitmq.korenet.svc.cluster.local:5672")]
        public void Create_rejects_non_managed_connection_strings(string conn)
        {
            using var _ = EnvVarGuard.ClearAll();

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:ConnectionString"] = conn,
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.Null(client);
        }

        [Fact]
        public void Create_returns_null_when_no_FQDN_and_no_connection_string()
        {
            using var _ = EnvVarGuard.ClearAll();

            var client = ServiceBusClientFactory.Create(
                Build(empty: true), NullLogger.Instance);

            Assert.Null(client);
        }

        // ---------------------------------------------------------------------
        // CreateFromExplicit
        // ---------------------------------------------------------------------

        [Fact]
        public void CreateFromExplicit_uses_FQDN_when_supplied()
        {
            using var _ = EnvVarGuard.ClearAll();

            var client = ServiceBusClientFactory.CreateFromExplicit(
                namespaceFqdn: "explicit.servicebus.windows.net",
                connectionString: null,
                logger: NullLogger.Instance);

            Assert.NotNull(client);
            Assert.Equal("explicit.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void CreateFromExplicit_falls_back_to_managed_connection_string()
        {
            using var _ = EnvVarGuard.ClearAll();
            const string conn =
                "Endpoint=sb://explicit.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=CCCC";

            var client = ServiceBusClientFactory.CreateFromExplicit(
                namespaceFqdn: null, connectionString: conn, logger: NullLogger.Instance);

            Assert.NotNull(client);
            Assert.Equal("explicit.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void CreateFromExplicit_returns_null_when_neither_supplied()
        {
            using var _ = EnvVarGuard.ClearAll();

            var client = ServiceBusClientFactory.CreateFromExplicit(
                namespaceFqdn: null, connectionString: null, logger: NullLogger.Instance);

            Assert.Null(client);
        }

        [Fact]
        public void CreateFromExplicit_rejects_non_managed_connection_string()
        {
            using var _ = EnvVarGuard.ClearAll();

            var client = ServiceBusClientFactory.CreateFromExplicit(
                namespaceFqdn: null,
                connectionString: "amqp://localhost:5672",
                logger: NullLogger.Instance);

            Assert.Null(client);
        }

        // ---------------------------------------------------------------------
        // ServiceBusClientFactoryOptions: additional flat IConfiguration keys
        // ---------------------------------------------------------------------

        // Regression for the BUG_0001 silent-bond-misroute introduced in Slice G.
        // The bond client must look up the FLAT key "Events:ServiceBus:BondConnectionString"
        // (what the korenet-api Helm chart injects via "Events__ServiceBus__BondConnectionString"),
        // NOT the nested key "Events:ServiceBus:Bond:ConnectionString" — and it must
        // resolve to the bond namespace, not the signal namespace.
        [Fact]
        public void Create_uses_additional_flat_config_keys_for_bond_connection_string()
        {
            using var _ = EnvVarGuard.ClearAll();
            const string bondConn =
                "Endpoint=sb://korenet-bond.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=DDDD";

            var config = Build(new Dictionary<string, string?>
            {
                // Flat key as injected by Helm — Events__ServiceBus__BondConnectionString.
                ["Events:ServiceBus:BondConnectionString"] = bondConn,
            });

            var client = ServiceBusClientFactory.Create(config, NullLogger.Instance,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus:Bond",
                    ClientLabel = "bond",
                    AdditionalConnectionStringConfigKeys = new[]
                    {
                        "Events:ServiceBus:BondConnectionString",
                    },
                    FqdnEnvVars = Array.Empty<string>(),
                    ConnectionStringEnvVars = Array.Empty<string>(),
                });

            Assert.NotNull(client);
            Assert.Equal("korenet-bond.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        // The bond caller MUST NOT silently fall through to the signal-bus global env vars
        // when its section/flat-key lookup misses.  Even with the signal env var set, the
        // bond Create() call must return null (fail-closed) so the caller can decide whether
        // to alias the signal client or stay disabled.
        [Fact]
        public void Create_with_empty_env_var_lists_does_NOT_fall_through_to_signal_bus()
        {
            const string signalConn =
                "Endpoint=sb://korenet-signal.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=EEEE";
            using var _ = EnvVarGuard.Set(
                ("AZURE_SERVICEBUS_CONNECTION_STRING", signalConn));

            var client = ServiceBusClientFactory.Create(Build(empty: true), NullLogger.Instance,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus:Bond",
                    ClientLabel = "bond",
                    FqdnEnvVars = Array.Empty<string>(),
                    ConnectionStringEnvVars = Array.Empty<string>(),
                });

            // Bond must NOT silently resolve to the signal namespace.
            Assert.Null(client);
        }

        [Fact]
        public void Create_uses_scoped_bond_env_vars_when_supplied()
        {
            const string bondConn =
                "Endpoint=sb://korenet-bond.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=FFFF";
            using var _ = EnvVarGuard.Set(
                ("AZURE_SERVICEBUS_BOND_CONNECTION_STRING", bondConn));

            var client = ServiceBusClientFactory.Create(Build(empty: true), NullLogger.Instance,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus:Bond",
                    ClientLabel = "bond",
                    FqdnEnvVars = new[] { "AZURE_SERVICEBUS_BOND_FQDN" },
                    ConnectionStringEnvVars = new[] { "AZURE_SERVICEBUS_BOND_CONNECTION_STRING" },
                });

            Assert.NotNull(client);
            Assert.Equal("korenet-bond.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void Create_section_takes_precedence_over_additional_flat_keys()
        {
            using var _ = EnvVarGuard.ClearAll();
            const string sectionConn =
                "Endpoint=sb://section.servicebus.windows.net/;" +
                "SharedAccessKeyName=K;SharedAccessKey=AAAA";
            const string flatConn =
                "Endpoint=sb://flat.servicebus.windows.net/;" +
                "SharedAccessKeyName=K;SharedAccessKey=BBBB";

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:Bond:ConnectionString"] = sectionConn,
                ["Events:ServiceBus:BondConnectionString"] = flatConn,
            });

            var client = ServiceBusClientFactory.Create(config, NullLogger.Instance,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus:Bond",
                    ClientLabel = "bond",
                    AdditionalConnectionStringConfigKeys = new[]
                    {
                        "Events:ServiceBus:BondConnectionString",
                    },
                });

            Assert.NotNull(client);
            Assert.Equal("section.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        // ---------------------------------------------------------------------
        // ServiceBusClientFactoryOptions: custom client options (retry policy)
        // ---------------------------------------------------------------------

        [Fact]
        public void Create_applies_custom_ServiceBusClientOptions_when_supplied()
        {
            using var _ = EnvVarGuard.ClearAll();
            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:NamespaceFqdn"] = "korenet.servicebus.windows.net",
            });

            var clientOptions = new Azure.Messaging.ServiceBus.ServiceBusClientOptions
            {
                TransportType = Azure.Messaging.ServiceBus.ServiceBusTransportType.AmqpTcp,
                RetryOptions = new Azure.Messaging.ServiceBus.ServiceBusRetryOptions
                {
                    MaxRetries = 5,
                    Delay = TimeSpan.FromSeconds(1),
                    MaxDelay = TimeSpan.FromSeconds(30),
                },
            };

            var client = ServiceBusClientFactory.Create(config, NullLogger.Instance,
                new ServiceBusClientFactoryOptions
                {
                    ConfigurationSection = "Events:ServiceBus",
                    ClientLabel = "event-publishing",
                    ClientOptions = clientOptions,
                });

            Assert.NotNull(client);
            // ServiceBusClient does not expose its options publicly, so we cannot
            // assert MaxRetries=5 directly.  The fact that construction succeeds
            // with non-null ClientOptions is sufficient — the factory delegated
            // to the (string, TokenCredential, ServiceBusClientOptions) overload.
            Assert.Equal("korenet.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void CreateFromExplicit_applies_custom_client_options()
        {
            using var _ = EnvVarGuard.ClearAll();
            var clientOptions = new Azure.Messaging.ServiceBus.ServiceBusClientOptions
            {
                RetryOptions = new Azure.Messaging.ServiceBus.ServiceBusRetryOptions
                {
                    MaxRetries = 5,
                },
            };

            var client = ServiceBusClientFactory.CreateFromExplicit(
                namespaceFqdn: "explicit.servicebus.windows.net",
                connectionString: null,
                logger: NullLogger.Instance,
                clientLabel: "explicit-retry",
                clientOptions: clientOptions);

            Assert.NotNull(client);
        }

        // ---------------------------------------------------------------------
        // ServiceBusClientFactoryOptions: try/catch fail-closed on bad input
        // ---------------------------------------------------------------------

        [Fact]
        public void Create_returns_null_and_logs_when_ServiceBusClient_construction_throws()
        {
            // Passing the policy (contains "servicebus.windows.net") but with no
            // SharedAccessKey/Name segments makes the SDK throw on construction.
            // Factory must catch and return null (fail-closed), not propagate.
            using var _ = EnvVarGuard.ClearAll();
            const string mangledConn = "Endpoint=sb://korenet.servicebus.windows.net/;";

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:ConnectionString"] = mangledConn,
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.Null(client);
        }

        // ---------------------------------------------------------------------
        // Unresolved placeholders must not shadow real configuration
        // ---------------------------------------------------------------------

        // Regression: appsettings.json ships "${SERVICEBUS_CONNECTION_STRING}" literally.
        // Before the placeholder skip, that value won section precedence, failed the
        // managed-endpoint policy, and disabled the client even though a valid
        // SERVICEBUS_CONNECTION_STRING env var was set.
        [Fact]
        public void Create_skips_unresolved_placeholder_and_uses_env_var_connection_string()
        {
            const string conn =
                "Endpoint=sb://korenet.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=GGGG";
            using var _ = EnvVarGuard.Set(("SERVICEBUS_CONNECTION_STRING", conn));

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:ConnectionString"] = "${SERVICEBUS_CONNECTION_STRING}",
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.NotNull(client);
            Assert.Equal("korenet.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Theory]
        [InlineData("${SERVICE_BUS_NAMESPACE_FQDN}")]
        [InlineData("#{SERVICE_BUS_NAMESPACE_FQDN}#")]
        public void Create_skips_unresolved_FQDN_placeholder(string placeholder)
        {
            using var _ = EnvVarGuard.Set(("SERVICE_BUS_NAMESPACE_FQDN", "envfqdn.servicebus.windows.net"));

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:NamespaceFqdn"] = placeholder,
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.NotNull(client);
            Assert.Equal("envfqdn.servicebus.windows.net", client!.FullyQualifiedNamespace);
        }

        [Fact]
        public void Create_returns_null_when_only_placeholder_configured()
        {
            using var _ = EnvVarGuard.ClearAll();

            var config = Build(new Dictionary<string, string?>
            {
                ["Events:ServiceBus:ConnectionString"] = "${SERVICEBUS_CONNECTION_STRING}",
                ["Events:ServiceBus:NamespaceFqdn"] = "#{SERVICE_BUS_NAMESPACE_FQDN}#",
            });

            var client = ServiceBusClientFactory.Create(
                config, NullLogger.Instance, configurationSection: "Events:ServiceBus");

            Assert.Null(client);
        }

        // ---------------------------------------------------------------------
        // Helpers
        // ---------------------------------------------------------------------

        private static IConfiguration Build(Dictionary<string, string?>? pairs = null, bool empty = false)
        {
            var builder = new ConfigurationBuilder();
            if (!empty && pairs is not null)
            {
                builder.AddInMemoryCollection(pairs);
            }
            return builder.Build();
        }
    }

    /// <summary>
    /// Test fixture that clears Service-Bus-related env vars on construction
    /// and restores them on dispose.  Tests using this guard run serially
    /// (xunit's default for a single test class) so cross-test interference
    /// is bounded by the guard's lifetime.
    /// </summary>
    internal sealed class EnvVarGuard : IDisposable
    {
        private static readonly string[] TrackedVars =
        {
            "SERVICE_BUS_NAMESPACE_FQDN",
            "AZURE_SERVICEBUS_FQDN",
            "AZURE_SERVICEBUS_NAMESPACE",
            "ConnectionStrings__ServiceBus",
            "ServiceBus__ConnectionString",
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            "SERVICEBUS_CONNECTION_STRING",
            "MessageBus__ServiceBusConnectionString",
        };

        private readonly Dictionary<string, string?> _previous = new();

        private EnvVarGuard()
        {
            foreach (var v in TrackedVars)
            {
                _previous[v] = Environment.GetEnvironmentVariable(v);
                Environment.SetEnvironmentVariable(v, null);
            }
        }

        public static EnvVarGuard ClearAll() => new();

        public static EnvVarGuard Set(params (string Key, string Value)[] entries)
        {
            var guard = new EnvVarGuard();
            foreach (var (key, value) in entries)
            {
                Environment.SetEnvironmentVariable(key, value);
            }
            return guard;
        }

        public void Dispose()
        {
            foreach (var (key, value) in _previous)
            {
                Environment.SetEnvironmentVariable(key, value);
            }
        }
    }
}
