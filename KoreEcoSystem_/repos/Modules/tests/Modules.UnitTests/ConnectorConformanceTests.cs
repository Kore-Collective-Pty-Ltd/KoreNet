using Xunit;
using Modules.Core;
using Modules.Core.Transports;
using Microsoft.Extensions.Logging.Abstractions;

namespace Modules.UnitTests;

public class ConnectorConformanceTests
{
    [Theory]
    [InlineData("SFTP")]
    [InlineData("Kafka")]
    [InlineData("Webhook")]
    public async Task Connector_HealthCheck_Passes(string connectorName)
    {
        var connector = CreateConnector(connectorName);
        var result = await connector.HealthCheckAsync();
        Assert.True(result.IsHealthy);
    }

    [Theory]
    [InlineData("SFTP")]
    [InlineData("Kafka")]
    public async Task Connector_Dispatch_Succeeds(string connectorName)
    {
        var connector = CreateConnector(connectorName);
        var result = await connector.DispatchAsync("{\"test\": true}", new Dictionary<string, string>());
        Assert.True(result.Success);
        Assert.NotEmpty(result.DispatchId);
    }

    [Theory]
    [InlineData("SFTP")]
    [InlineData("Kafka")]
    public async Task Connector_Validate_NonEmpty(string connectorName)
    {
        var connector = CreateConnector(connectorName);
        var result = await connector.ValidateSchemaAsync("{\"data\": 1}");
        Assert.True(result.IsValid);
    }

    private static IConnectorPlugin CreateConnector(string name) => name switch
    {
        "SFTP" => new SftpTransportConnector(NullLogger<SftpTransportConnector>.Instance),
        "Kafka" => new KafkaTransportConnector(NullLogger<KafkaTransportConnector>.Instance),
        "Webhook" => new WebhookTransportConnector(NullLogger<WebhookTransportConnector>.Instance),
        _ => throw new ArgumentException($"Unknown connector: {name}")
    };
}
