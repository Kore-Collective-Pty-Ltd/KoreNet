using Common.Fabric.Configuration;
using Xunit;

namespace Common.Fabric.Tests.Configuration
{
    /// <summary>
    /// Coverage for <see cref="AzureServiceBusManagedPolicy.IsManagedServiceEndpoint"/>.
    /// The policy is intentionally narrow: only Azure-managed Service Bus
    /// (<c>*.servicebus.windows.net</c>) is acceptable for production
    /// messaging — in-cluster RabbitMQ, raw AMQP, and anything else must be
    /// rejected.  These tests pin that contract so a future change cannot
    /// silently re-broaden the accept-list.
    /// </summary>
    public class AzureServiceBusManagedPolicyTests
    {
        // ---------------------------------------------------------------
        // ACCEPT — Azure-managed Service Bus
        // ---------------------------------------------------------------

        [Theory]
        [InlineData("Endpoint=sb://korenet.servicebus.windows.net/;" +
                    "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=AAAA")]
        [InlineData("Endpoint=sb://korenet-bond.servicebus.windows.net/;" +
                    "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=BBBB")]
        [InlineData("korenet.servicebus.windows.net")]
        [InlineData("ENDPOINT=SB://KORENET.SERVICEBUS.WINDOWS.NET/;" +
                    "SHAREDACCESSKEYNAME=K;SHAREDACCESSKEY=C")]
        public void IsManagedServiceEndpoint_accepts_managed_servicebus_windows_net(string connectionString)
        {
            Assert.True(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(connectionString));
        }

        // ---------------------------------------------------------------
        // REJECT — in-cluster RabbitMQ, raw AMQP, etc.
        // ---------------------------------------------------------------

        // Regression for the silent-accept bug: the previous policy short-
        // circuited to "managed" as soon as the string started with
        // "Endpoint=sb://", which let an in-cluster RabbitMQ endpoint masquerade
        // as Azure-managed by prefixing itself with the SB- scheme.
        [Theory]
        [InlineData("Endpoint=sb://rabbitmq.korenet/;" +
                    "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=AAAA")]
        [InlineData("Endpoint=sb://korenet-rabbitmq/;" +
                    "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=AAAA")]
        [InlineData("Endpoint=sb://korenet-rabbitmq.korenet.svc.cluster.local:5672/")]
        [InlineData("Endpoint=sb://korenet-rabbitmq.servicebus.windows.net.korenet/;" +
                    "SharedAccessKeyName=K;SharedAccessKey=AAAA")]
        public void IsManagedServiceEndpoint_rejects_rabbitmq_endpoints_even_with_sb_prefix(string connectionString)
        {
            Assert.False(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(connectionString));
        }

        [Theory]
        [InlineData("amqp://korenet-rabbitmq:5672")]
        [InlineData("amqps://korenet-rabbitmq.korenet.svc.cluster.local:5672")]
        [InlineData("amqp://localhost:5672")]
        public void IsManagedServiceEndpoint_rejects_raw_amqp_schemes(string connectionString)
        {
            Assert.False(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(connectionString));
        }

        [Theory]
        [InlineData(null)]
        [InlineData("")]
        [InlineData("   ")]
        public void IsManagedServiceEndpoint_rejects_null_or_whitespace(string? connectionString)
        {
            Assert.False(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(connectionString));
        }

        [Theory]
        [InlineData("Endpoint=sb://some-other-host/;SharedAccessKeyName=K;SharedAccessKey=V")]
        [InlineData("HostName=korenet.example.com;Port=5672")]
        public void IsManagedServiceEndpoint_rejects_non_servicebus_windows_net_hosts(string connectionString)
        {
            // A bare "Endpoint=sb://..." prefix is NOT sufficient on its own —
            // only "*.servicebus.windows.net" hosts are accepted.
            Assert.False(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(connectionString));
        }

        // ---------------------------------------------------------------
        // ValidateOrNull contract
        // ---------------------------------------------------------------

        [Fact]
        public void ValidateOrNull_returns_connection_string_when_managed()
        {
            const string conn =
                "Endpoint=sb://korenet.servicebus.windows.net/;" +
                "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=AAAA";
            Assert.Equal(conn, AzureServiceBusManagedPolicy.ValidateOrNull(conn));
        }

        [Theory]
        [InlineData("Endpoint=sb://rabbitmq.korenet/;SharedAccessKeyName=K;SharedAccessKey=V")]
        [InlineData("amqp://korenet-rabbitmq:5672")]
        [InlineData("")]
        [InlineData(null)]
        public void ValidateOrNull_returns_null_when_not_managed(string? conn)
        {
            Assert.Null(AzureServiceBusManagedPolicy.ValidateOrNull(conn));
        }

        // ---------------------------------------------------------------
        // REJECT — right host, but the credential has been stripped
        // ---------------------------------------------------------------

        // Regression for the truncated-secret outage: korenet-secrets carried a
        // 102-char connection string that kept the endpoint and the key NAME but
        // had lost "SharedAccessKey=". Host-only validation passed it straight to
        // ServiceBusClient, which threw at construction and crashed every pod that
        // restarted.
        [Theory]
        [InlineData("Endpoint=sb://korenet-servicebus.servicebus.windows.net/;" +
                    "SharedAccessKeyName=RootManageSharedAccessKey")]
        [InlineData("Endpoint=sb://korenet-servicebus.servicebus.windows.net/;" +
                    "SharedAccessKeyName=RootManageSharedAccessKey;")]
        [InlineData("Endpoint=sb://korenet.servicebus.windows.net/;" +
                    "SharedAccessKeyName=K;SharedAccessKey=")]
        [InlineData("Endpoint=sb://korenet.servicebus.windows.net/;" +
                    "SharedAccessKeyName=K;SharedAccessKey=   ")]
        [InlineData("Endpoint=sb://korenet.servicebus.windows.net/;SharedAccessSignature=")]
        [InlineData("Endpoint=sb://korenet.servicebus.windows.net/")]
        public void rejects_managed_host_with_incomplete_credential(string connectionString)
        {
            Assert.False(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(connectionString));
            Assert.Null(AzureServiceBusManagedPolicy.ValidateOrNull(connectionString));
        }

        // "SharedAccessKeyName=" must never be mistaken for the key itself.
        [Fact]
        public void key_name_alone_is_not_a_credential()
        {
            const string keyNameOnly =
                "Endpoint=sb://korenet.servicebus.windows.net/;SharedAccessKeyName=SharedAccessKey";
            Assert.False(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(keyNameOnly));
        }

        [Theory]
        [InlineData("Endpoint=sb://korenet.servicebus.windows.net/;" +
                    "SharedAccessKeyName=K;SharedAccessKey=AAAA")]
        [InlineData("Endpoint=sb://korenet.servicebus.windows.net/;SharedAccessSignature=SharedAccessSignature%20sr")]
        [InlineData("korenet.servicebus.windows.net")]
        public void still_accepts_complete_credentials_and_bare_workload_identity_host(string connectionString)
        {
            Assert.True(AzureServiceBusManagedPolicy.IsManagedServiceEndpoint(connectionString));
        }
    }
}
