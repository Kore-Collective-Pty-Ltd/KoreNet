using System.Text.RegularExpressions;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;

namespace KoreNet.Messaging.ServiceBus;

public sealed record ServiceBusAuthenticationConfiguration(string? NamespaceFqdn, string? ConnectionString)
{
    private static readonly Regex NamespacePattern = new(
        @"\A[a-z][a-z0-9-]{4,48}[a-z0-9]\.servicebus\.windows\.net\z",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    public static ServiceBusAuthenticationConfiguration Resolve(IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);
        var namespaceFqdn = FirstReal(
            configuration["Messaging:ServiceBus:NamespaceFqdn"],
            configuration["ServiceBus:NamespaceFqdn"],
            configuration["SERVICE_BUS_NAMESPACE_FQDN"],
            configuration["AZURE_SERVICEBUS_FQDN"],
            Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN"),
            Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_FQDN"));
        var namespaceName = FirstReal(configuration["AZURE_SERVICEBUS_NAMESPACE"],
            Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_NAMESPACE"));
        if (namespaceFqdn is null && namespaceName is not null)
            namespaceFqdn = $"{namespaceName}.servicebus.windows.net";

        if (namespaceFqdn is not null)
        {
            if (!NamespacePattern.IsMatch(namespaceFqdn))
                throw new InvalidOperationException("Azure Service Bus namespace must be a managed namespace FQDN without a scheme, path or port.");
            return new(namespaceFqdn, null);
        }

        var connectionString = FirstReal(
            configuration.GetConnectionString("ServiceBus"),
            configuration["Messaging:ServiceBus:ConnectionString"],
            configuration["ServiceBus:ConnectionString"],
            configuration["AzureServiceBus:ConnectionString"],
            configuration["MessageBus:ServiceBusConnectionString"],
            configuration["MessageBus:ConnectionString"],
            configuration["SERVICEBUS_CONNECTION_STRING"],
            configuration["AZURE_SERVICEBUS_CONNECTION_STRING"],
            Environment.GetEnvironmentVariable("ConnectionStrings__ServiceBus"),
            Environment.GetEnvironmentVariable("ServiceBus__ConnectionString"),
            Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING"),
            Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING"));
        if (connectionString is null)
            throw new InvalidOperationException("Azure Service Bus authentication is required. Configure a managed namespace FQDN for Azure credentials or a complete Service Bus connection string.");

        bool valid;
        try
        {
            var properties = ServiceBusConnectionStringProperties.Parse(connectionString);
            var endpoint = properties.Endpoint;
            valid = endpoint.Scheme == "sb" && NamespacePattern.IsMatch(endpoint.Host)
                && endpoint.IsDefaultPort && endpoint.AbsolutePath == "/"
                && string.IsNullOrEmpty(endpoint.UserInfo) && string.IsNullOrEmpty(endpoint.Query)
                && string.IsNullOrEmpty(endpoint.Fragment)
                && ((!string.IsNullOrWhiteSpace(properties.SharedAccessKeyName)
                        && !string.IsNullOrWhiteSpace(properties.SharedAccessKey))
                    || !string.IsNullOrWhiteSpace(properties.SharedAccessSignature));
        }
        catch (Exception error) when (error is ArgumentException or FormatException)
        {
            throw new InvalidOperationException("Azure Service Bus connection string is malformed.");
        }
        if (!valid)
            throw new InvalidOperationException("Azure Service Bus connection string requires a managed endpoint and complete authentication fields.");
        return new(null, connectionString);
    }

    private static string? FirstReal(params string?[] candidates)
    {
        foreach (var candidate in candidates)
        {
            var value = candidate?.Trim();
            if (string.IsNullOrEmpty(value) || value.StartsWith("${", StringComparison.Ordinal)
                || value.StartsWith("#{", StringComparison.Ordinal)
                || value.Equals("placeholder", StringComparison.OrdinalIgnoreCase))
                continue;
            return value;
        }
        return null;
    }
}