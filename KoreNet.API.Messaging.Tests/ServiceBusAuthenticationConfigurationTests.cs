using KoreNet.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Messaging.Tests;

[CollectionDefinition("ServiceBusEnvironment", DisableParallelization = true)]
public sealed class ServiceBusEnvironmentCollection
{
}

[Collection("ServiceBusEnvironment")]
public class ServiceBusAuthenticationConfigurationTests
{
    [Theory]
    [InlineData("ServiceBus:NamespaceFqdn", "testnamespace.servicebus.windows.net")]
    [InlineData("ConnectionStrings:ServiceBus", ValidConnection)]
    public async Task EventBusConstructsWithoutNetwork(string key, string value)
    {
        using var guard = EnvVarGuard.ClearAll();
        await using var bus = new ServiceBusEventBus(Build((key, value)),
            Microsoft.Extensions.Logging.Abstractions.NullLogger<ServiceBusEventBus>.Instance,
            new KoreNet.Messaging.JsonMessageSerializer());
        Assert.Equal("AzureServiceBus", bus.ProviderName);
    }

    [Fact]
    public void EventBusRejectsInvalidConfigurationInsteadOfSilentlyDisabling()
    {
        using var guard = EnvVarGuard.ClearAll();
        Assert.Throws<InvalidOperationException>(() => new ServiceBusEventBus(
            Build(("ConnectionStrings:ServiceBus", "invalid")),
            Microsoft.Extensions.Logging.Abstractions.NullLogger<ServiceBusEventBus>.Instance,
            new KoreNet.Messaging.JsonMessageSerializer()));
    }

    private static IConfiguration Build(params (string Key, string? Value)[] values) =>
        new ConfigurationBuilder().AddInMemoryCollection(
            values.ToDictionary(value => value.Key, value => value.Value)).Build();

    [Theory]
    [InlineData("Messaging:ServiceBus:NamespaceFqdn")]
    [InlineData("ServiceBus:NamespaceFqdn")]
    [InlineData("SERVICE_BUS_NAMESPACE_FQDN")]
    [InlineData("AZURE_SERVICEBUS_FQDN")]
    public void NamespaceOnlyConfigurationIsAccepted(string key)
    {
        using var guard = EnvVarGuard.ClearAll();
        var result = ServiceBusAuthenticationConfiguration.Resolve(Build((key, "testnamespace.servicebus.windows.net")));
        Assert.Equal("testnamespace.servicebus.windows.net", result.NamespaceFqdn);
        Assert.Null(result.ConnectionString);
    }

    [Fact]
    public void NamespaceNameIsExpanded()
    {
        using var guard = EnvVarGuard.ClearAll();
        var result = ServiceBusAuthenticationConfiguration.Resolve(Build(("AZURE_SERVICEBUS_NAMESPACE", "testnamespace")));
        Assert.Equal("testnamespace.servicebus.windows.net", result.NamespaceFqdn);
    }

    [Theory]
    [InlineData("rabbitmq.korenet")]
    [InlineData("testnamespace.servicebus.windows.net.attacker.example")]
    [InlineData("https://testnamespace.servicebus.windows.net")]
    [InlineData("testnamespace.servicebus.windows.net:5671")]
    [InlineData("testnamespace.servicebus.windows.net/path")]
    [InlineData("servicebus.windows.net")]
    public void InvalidNamespaceDoesNotFallBackToConnectionString(string endpoint)
    {
        using var guard = EnvVarGuard.ClearAll();
        Assert.Throws<InvalidOperationException>(() => ServiceBusAuthenticationConfiguration.Resolve(Build(
            ("ServiceBus:NamespaceFqdn", endpoint), ("ConnectionStrings:ServiceBus", ValidConnection))));
    }

    private const string ValidConnection = "Endpoint=sb://testnamespace.servicebus.windows.net/;SharedAccessKeyName=test;SharedAccessKey=AAAA";

    [Fact]
    public void NamespaceTakesPriorityOverStaleConnectionString()
    {
        using var guard = EnvVarGuard.ClearAll();
        var result = ServiceBusAuthenticationConfiguration.Resolve(Build(
            ("ServiceBus:NamespaceFqdn", "testnamespace.servicebus.windows.net"),
            ("ConnectionStrings:ServiceBus", "malformed")));
        Assert.Null(result.ConnectionString);
    }

    [Fact]
    public void ManagedConnectionStringRemainsSupported()
    {
        using var guard = EnvVarGuard.ClearAll();
        var result = ServiceBusAuthenticationConfiguration.Resolve(Build(("ConnectionStrings:ServiceBus", ValidConnection)));
        Assert.Equal(ValidConnection, result.ConnectionString);
        Assert.Null(result.NamespaceFqdn);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("${SERVICEBUS}")]
    [InlineData("Endpoint=sb://testnamespace.servicebus.windows.net/")]
    [InlineData("Endpoint=sb://testnamespace.servicebus.windows.net.attacker.example/;SharedAccessKeyName=test;SharedAccessKey=AAAA")]
    [InlineData("Endpoint=sb://rabbitmq.korenet/;SharedAccessKeyName=test;SharedAccessKey=AAAA")]
    [InlineData("secret-value-do-not-echo")]
    public void MissingOrInvalidCredentialsFailWithoutEchoingInput(string? connection)
    {
        using var guard = EnvVarGuard.ClearAll();
        var error = Assert.Throws<InvalidOperationException>(() =>
            ServiceBusAuthenticationConfiguration.Resolve(Build(("ConnectionStrings:ServiceBus", connection))));
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("secret-value-do-not-echo", error.ToString());
    }
}