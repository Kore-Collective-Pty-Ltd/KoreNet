using System.Text.Json;
using KoreNet.Common.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Services;

/// <summary>
/// Azure Service Bus implementation of the error event bus.
/// All errors are logged and shown (console). When a valid connection string is provided,
/// errors are also sent on the Azure Service Bus event bus.
/// When the connection string is null (graceful degradation mode), errors are only logged locally.
/// </summary>
public class AzureServiceBusErrorEventBus : IErrorEventBus, IAsyncDisposable
{
    private readonly ILogger<AzureServiceBusErrorEventBus> _logger;
    private readonly string? _connectionString;
    private readonly string _topicName;
    private readonly object _initLock = new();
    private volatile object? _client;
    private volatile object? _sender;
    private static readonly HttpClient _httpClient = new();
    private readonly JsonSerializerOptions _jsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false
    };

    public AzureServiceBusErrorEventBus(
        ILogger<AzureServiceBusErrorEventBus> logger,
        string? connectionString,
        string topicName = "korenet-errors")
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _connectionString = connectionString;
        _topicName = topicName;
    }

    public async Task PublishErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default)
    {
        // Step 1: ALWAYS log the error
        _logger.LogError(
            "ERROR [{Severity}] {ServiceName}/{Operation}: {ErrorMessage} | ErrorId={ErrorId} CorrelationId={CorrelationId}",
            errorEvent.Severity,
            errorEvent.ServiceName,
            errorEvent.Operation,
            errorEvent.ErrorMessage,
            errorEvent.ErrorId,
            errorEvent.CorrelationId ?? "none");

        // Step 2: ALWAYS show the error (console output)
        Console.Error.WriteLine(
            $"[{errorEvent.Timestamp:O}] [{errorEvent.Severity}] {errorEvent.ServiceName}/{errorEvent.Operation}: {errorEvent.ErrorMessage}");

        // Step 3: Send on the Azure Service Bus event bus if configured
        if (!string.IsNullOrWhiteSpace(_connectionString))
            await SendToServiceBusAsync(errorEvent, cancellationToken);
        else
            _logger.LogWarning(
                "Error event {ErrorId} was NOT sent to Service Bus — connection string is not configured. " +
                "This error is only available in local logs.",
                errorEvent.ErrorId);
    }

    public async Task PublishErrorAsync(Exception exception, string serviceName, string operation, CancellationToken cancellationToken = default)
    {
        var errorEvent = ErrorEvent.FromException(exception, serviceName, operation);
        await PublishErrorAsync(errorEvent, cancellationToken);
    }

    public async Task PublishCriticalErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default)
    {
        errorEvent.Severity = "Critical";
        errorEvent.Metadata["priority"] = "high";
        errorEvent.Metadata["requires_immediate_attention"] = "true";

        // Step 1: ALWAYS log critical error
        _logger.LogCritical(
            "CRITICAL ERROR {ServiceName}/{Operation}: {ErrorMessage} | ErrorId={ErrorId}",
            errorEvent.ServiceName,
            errorEvent.Operation,
            errorEvent.ErrorMessage,
            errorEvent.ErrorId);

        // Step 2: ALWAYS show critical error
        Console.Error.WriteLine(
            $"[{errorEvent.Timestamp:O}] [CRITICAL] {errorEvent.ServiceName}/{errorEvent.Operation}: {errorEvent.ErrorMessage}");

        // Step 3: Send on the Azure Service Bus event bus if configured
        if (!string.IsNullOrWhiteSpace(_connectionString))
            await SendToServiceBusAsync(errorEvent, cancellationToken);
        else
            _logger.LogCritical(
                "CRITICAL error event {ErrorId} was NOT sent to Service Bus — connection string is not configured. " +
                "This critical alert is only available in local logs. Set AZURE_SERVICEBUS_CONNECTION_STRING to enable event bus delivery.",
                errorEvent.ErrorId);
    }

    private async Task SendToServiceBusAsync(ErrorEvent errorEvent, CancellationToken cancellationToken)
    {
        try
        {
            var messageBody = JsonSerializer.Serialize(errorEvent, _jsonOptions);

            // Use reflection-free approach: construct the ServiceBus message via dynamic loading
            // This avoids hard dependency on Azure.Messaging.ServiceBus in the Common library
            var assembly = AppDomain.CurrentDomain.GetAssemblies()
                .FirstOrDefault(a => a.GetName().Name == "Azure.Messaging.ServiceBus");

            if (assembly != null)
            {
                await SendViaServiceBusAssemblyAsync(assembly, messageBody, errorEvent, cancellationToken);
            }
            else
            {
                await SendViaHttpAsync(messageBody, errorEvent, cancellationToken);
            }

            _logger.LogInformation(
                "Error event {ErrorId} published to Service Bus topic {Topic}",
                errorEvent.ErrorId, _topicName);
        }
        catch (Exception ex)
        {
            // Even if Service Bus send fails, we still logged and showed the error above.
            // Log the send failure but do not throw - the error was already logged and shown.
            _logger.LogError(ex,
                "Failed to send error event {ErrorId} to Service Bus. Error was still logged and shown.",
                errorEvent.ErrorId);
        }
    }

    private async Task SendViaServiceBusAssemblyAsync(
        System.Reflection.Assembly assembly,
        string messageBody,
        ErrorEvent errorEvent,
        CancellationToken cancellationToken)
    {
        var clientType = assembly.GetType("Azure.Messaging.ServiceBus.ServiceBusClient");
        var messageType = assembly.GetType("Azure.Messaging.ServiceBus.ServiceBusMessage");

        if (clientType == null || messageType == null)
        {
            await SendViaHttpAsync(messageBody, errorEvent, cancellationToken);
            return;
        }

        if (_sender == null)
        {
            lock (_initLock)
            {
                if (_sender == null)
                {
                    object? newClient = null;
                    try
                    {
                        newClient = Activator.CreateInstance(clientType, _connectionString);
                        var createSenderMethod = clientType.GetMethod("CreateSender", new[] { typeof(string) });
                        var newSender = createSenderMethod?.Invoke(newClient, new object[] { _topicName });
                        if (newSender != null)
                        {
                            _client = newClient;
                            _sender = newSender;
                        }
                        else
                        {
                            (newClient as IDisposable)?.Dispose();
                        }
                    }
                    catch
                    {
                        (newClient as IDisposable)?.Dispose();
                        throw;
                    }
                }
            }
        }

        if (_sender != null)
        {
            var message = Activator.CreateInstance(messageType, messageBody);
            var subjectProp = messageType.GetProperty("Subject");
            subjectProp?.SetValue(message, $"error.{errorEvent.Severity.ToLowerInvariant()}.{errorEvent.ServiceName}");

            var contentTypeProp = messageType.GetProperty("ContentType");
            contentTypeProp?.SetValue(message, "application/json");

            var appPropsProp = messageType.GetProperty("ApplicationProperties");
            if (appPropsProp?.GetValue(message) is IDictionary<string, object> appProps)
            {
                appProps["errorId"] = errorEvent.ErrorId;
                appProps["serviceName"] = errorEvent.ServiceName;
                appProps["severity"] = errorEvent.Severity;
                appProps["region"] = errorEvent.Region;
                appProps["cluster"] = errorEvent.Cluster;
            }

            var sendMethod = _sender.GetType().GetMethod("SendMessageAsync",
                new[] { messageType, typeof(CancellationToken) })
                ?? throw new InvalidOperationException(
                    $"SendMessageAsync method not found on {_sender.GetType().FullName}");
            var task = (Task?)sendMethod.Invoke(_sender, new[] { message, cancellationToken });
            if (task != null) await task;
        }
        else
        {
            await SendViaHttpAsync(messageBody, errorEvent, cancellationToken);
        }
    }

    private async Task SendViaHttpAsync(string messageBody, ErrorEvent errorEvent, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(_connectionString))
            throw new InvalidOperationException("Cannot send error to Service Bus via HTTP: connection string is not configured.");

        // Extract namespace from connection string for HTTP REST API
        var parts = _connectionString.Split(';');
        string? endpoint = null;
        string? keyName = null;
        string? key = null;

        foreach (var part in parts)
        {
            if (part.StartsWith("Endpoint=sb://", StringComparison.OrdinalIgnoreCase))
                endpoint = part.Substring("Endpoint=".Length).TrimEnd('/');
            else if (part.StartsWith("SharedAccessKeyName=", StringComparison.OrdinalIgnoreCase))
                keyName = part.Substring("SharedAccessKeyName=".Length);
            else if (part.StartsWith("SharedAccessKey=", StringComparison.OrdinalIgnoreCase))
                key = part.Substring("SharedAccessKey=".Length);
        }

        if (endpoint == null || keyName == null || key == null)
        {
            throw new InvalidOperationException(
                "Cannot send error to Service Bus via HTTP: connection string missing Endpoint, SharedAccessKeyName, or SharedAccessKey");
        }

        var httpEndpoint = endpoint.Replace("sb://", "https://");
        var url = $"{httpEndpoint}/{_topicName}/messages";

        var resourceUri = httpEndpoint.Replace("https://", "") + "/" + _topicName;
        var sasToken = GenerateSasToken(resourceUri, keyName, key);
        using var request = new HttpRequestMessage(HttpMethod.Post, url);
        request.Headers.Add("Authorization", sasToken);
        request.Headers.Add("BrokerProperties", JsonSerializer.Serialize(new
        {
            Label = $"error.{errorEvent.Severity.ToLowerInvariant()}.{errorEvent.ServiceName}",
            MessageId = errorEvent.ErrorId
        }));

        var content = new StringContent(messageBody, System.Text.Encoding.UTF8, "application/json");
        request.Content = content;

        using var response = await _httpClient.SendAsync(request, cancellationToken);
        response.EnsureSuccessStatusCode();
    }

    private static string GenerateSasToken(string resourceUri, string keyName, string key)
    {
        var expiry = DateTimeOffset.UtcNow.AddHours(1).ToUnixTimeSeconds();
        var stringToSign = Uri.EscapeDataString(resourceUri) + "\n" + expiry;
        using var hmac = new System.Security.Cryptography.HMACSHA256(Convert.FromBase64String(key));
        var signature = Convert.ToBase64String(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(stringToSign)));
        return $"SharedAccessSignature sr={Uri.EscapeDataString(resourceUri)}&sig={Uri.EscapeDataString(signature)}&se={expiry}&skn={keyName}";
    }

    public async ValueTask DisposeAsync()
    {
        if (_sender is IAsyncDisposable senderDisposable)
            await senderDisposable.DisposeAsync();
        if (_client is IAsyncDisposable clientDisposable)
            await clientDisposable.DisposeAsync();
        _sender = null;
        _client = null;
    }
}
