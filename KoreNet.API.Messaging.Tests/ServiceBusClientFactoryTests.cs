using System;
using System.Collections.Generic;
using KoreNet.API.Services.Messaging;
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
