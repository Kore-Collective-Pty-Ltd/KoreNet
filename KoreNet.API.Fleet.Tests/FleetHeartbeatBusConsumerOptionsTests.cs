using System;
using System.Collections.Generic;
using KoreNet.API.Services.Fleet;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Fleet.Tests
{
    public class FleetHeartbeatBusConsumerOptionsTests
    {
        // ---- defaults ---------------------------------------------------------

        [Fact]
        public void Defaults_when_no_configuration_or_env_present()
        {
            ClearEnv();
            var configuration = BuildConfiguration(new Dictionary<string, string?>());

            var options = FleetHeartbeatBusConsumerOptions.FromConfiguration(configuration);

            Assert.True(options.Enabled);
            Assert.Equal("sentinel-events", options.HeartbeatTopic);
            Assert.Equal("korenet-fleet-heartbeat-consumer", options.SubscriptionName);
            Assert.Equal(1, options.MaxConcurrentCalls);
            Assert.Equal(1800, options.MaxHeartbeatAgeSeconds);
            Assert.True(string.IsNullOrEmpty(options.ServiceBusNamespaceFqdn));
            Assert.True(string.IsNullOrEmpty(options.ServiceBusConnectionString));
        }

        [Fact]
        public void Reads_explicit_configuration_overrides()
        {
            ClearEnv();
            var configuration = BuildConfiguration(new Dictionary<string, string?>
            {
                ["Fleet:HeartbeatConsumer:Enabled"]                   = "false",
                ["Fleet:HeartbeatConsumer:HeartbeatTopic"]            = "custom-topic",
                ["Fleet:HeartbeatConsumer:SubscriptionName"]          = "custom-subscription",
                ["Fleet:HeartbeatConsumer:MaxConcurrentCalls"]        = "8",
                ["Fleet:HeartbeatConsumer:MaxHeartbeatAgeSeconds"]    = "60",
                ["Fleet:HeartbeatConsumer:ServiceBusNamespaceFqdn"]   = "korenet.servicebus.windows.net",
                ["Fleet:HeartbeatConsumer:ServiceBusConnectionString"] = "Endpoint=sb://...",
            });

            var options = FleetHeartbeatBusConsumerOptions.FromConfiguration(configuration);

            Assert.False(options.Enabled);
            Assert.Equal("custom-topic", options.HeartbeatTopic);
            Assert.Equal("custom-subscription", options.SubscriptionName);
            Assert.Equal(8, options.MaxConcurrentCalls);
            Assert.Equal(60, options.MaxHeartbeatAgeSeconds);
            Assert.Equal("korenet.servicebus.windows.net", options.ServiceBusNamespaceFqdn);
            Assert.Equal("Endpoint=sb://...", options.ServiceBusConnectionString);
        }

        // ---- env-var fallback -------------------------------------------------

        [Fact]
        public void Falls_back_to_SERVICE_BUS_NAMESPACE_FQDN_env_var()
        {
            ClearEnv();
            Environment.SetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN",
                "fallback.servicebus.windows.net");

            try
            {
                var options = FleetHeartbeatBusConsumerOptions.FromConfiguration(
                    BuildConfiguration(new Dictionary<string, string?>()));

                Assert.Equal("fallback.servicebus.windows.net", options.ServiceBusNamespaceFqdn);
            }
            finally
            {
                ClearEnv();
            }
        }

        [Fact]
        public void Falls_back_to_AZURE_SERVICEBUS_FQDN_env_var()
        {
            ClearEnv();
            Environment.SetEnvironmentVariable("AZURE_SERVICEBUS_FQDN",
                "azure-fqdn.servicebus.windows.net");

            try
            {
                var options = FleetHeartbeatBusConsumerOptions.FromConfiguration(
                    BuildConfiguration(new Dictionary<string, string?>()));

                Assert.Equal("azure-fqdn.servicebus.windows.net", options.ServiceBusNamespaceFqdn);
            }
            finally
            {
                ClearEnv();
            }
        }

        [Fact]
        public void Falls_back_to_connection_string_env_var()
        {
            ClearEnv();
            Environment.SetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING",
                "Endpoint=sb://fallback.servicebus.windows.net/;...");

            try
            {
                var options = FleetHeartbeatBusConsumerOptions.FromConfiguration(
                    BuildConfiguration(new Dictionary<string, string?>()));

                Assert.Equal(
                    "Endpoint=sb://fallback.servicebus.windows.net/;...",
                    options.ServiceBusConnectionString);
            }
            finally
            {
                ClearEnv();
            }
        }

        [Fact]
        public void Explicit_configuration_wins_over_env_var()
        {
            ClearEnv();
            Environment.SetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN",
                "env.servicebus.windows.net");

            try
            {
                var options = FleetHeartbeatBusConsumerOptions.FromConfiguration(
                    BuildConfiguration(new Dictionary<string, string?>
                    {
                        ["Fleet:HeartbeatConsumer:ServiceBusNamespaceFqdn"] = "config.servicebus.windows.net",
                    }));

                Assert.Equal("config.servicebus.windows.net", options.ServiceBusNamespaceFqdn);
            }
            finally
            {
                ClearEnv();
            }
        }

        // ---- helpers ----------------------------------------------------------

        private static IConfiguration BuildConfiguration(Dictionary<string, string?> entries) =>
            new ConfigurationBuilder().AddInMemoryCollection(entries).Build();

        private static void ClearEnv()
        {
            Environment.SetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN", null);
            Environment.SetEnvironmentVariable("AZURE_SERVICEBUS_FQDN", null);
            Environment.SetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING", null);
            Environment.SetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING", null);
            Environment.SetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING", null);
        }
    }
}
