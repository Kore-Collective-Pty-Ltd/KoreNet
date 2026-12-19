using System;
using System.Collections.Concurrent;
using System.Text;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Production Azure Service Bus-based PDF job queue for distributed PDF generation.
    /// Uses Azure Service Bus for reliable, persistent job queuing across instances.
    /// </summary>
    public class ServiceBusPdfJobQueue : IPdfJobQueue
    {
        private readonly ILogger<ServiceBusPdfJobQueue>? _logger;
        private readonly ServiceBusClient? _client;
        private readonly ServiceBusSender? _sender;
        private readonly ServiceBusReceiver? _receiver;
        private readonly ConcurrentDictionary<string, byte> _localCache = new();
        private readonly bool _isConfigured;

<<<<<<< origin/main
        // Azure Service Bus configuration — resolved from env so namespace migrations
        // (e.g. korenet-servicebus -> korenet-sbus-alias) don't require a rebuild.
        private static readonly string ServiceBusNamespace =
            Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN")
            ?? Environment.GetEnvironmentVariable("MessageBus__Namespace")
            ?? "korenet-sbus-alias.servicebus.windows.net";
=======
        // Azure Service Bus configuration. The namespace is deployment configuration,
        // never a hard-coded production endpoint.
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        private const string QueueName = "pdf-generation";

        private static string? GetEnvironmentVariable(params string[] names)
        {
            foreach (var name in names)
            {
                var value = Environment.GetEnvironmentVariable(name);
                if (!string.IsNullOrWhiteSpace(value))
                    return value;
            }
            return null;
        }

        public ServiceBusPdfJobQueue(ILogger<ServiceBusPdfJobQueue>? logger = null)
        {
            _logger = logger;

            try
            {
                var connectionString = GetEnvironmentVariable(
                    "SERVICEBUS_CONNECTION_STRING",
                    "AZURE_SERVICEBUS_CONNECTION_STRING",
                    "MessageBus__ServiceBusConnectionString");
                var namespaceFqdn = GetEnvironmentVariable(
                    "SERVICE_BUS_NAMESPACE_FQDN",
                    "SERVICEBUS_NAMESPACE_FQDN",
                    "MessageBus__NamespaceFqdn");
                var workloadIdentityProvisioned =
                    !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE"));

                if (!string.IsNullOrWhiteSpace(connectionString))
                {
                    _client = new ServiceBusClient(connectionString);
                    _logger?.LogInformation("ServiceBusPdfJobQueue initialized with connection string");
                }
                else if (workloadIdentityProvisioned && !string.IsNullOrWhiteSpace(namespaceFqdn))
                {
                    var managedIdentityClientId = Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");
                    var credential = !string.IsNullOrEmpty(managedIdentityClientId)
                        ? new DefaultAzureCredential(new DefaultAzureCredentialOptions { ManagedIdentityClientId = managedIdentityClientId })
                        : global::Common.Fabric.Security.AzureCredentialFactory.Create();
                    _client = new ServiceBusClient(namespaceFqdn, credential);
                    _logger?.LogInformation("ServiceBusPdfJobQueue initialized with workload identity for {Namespace}", namespaceFqdn);
                }
                else if (!string.IsNullOrWhiteSpace(namespaceFqdn))
                {
                    _client = new ServiceBusClient(namespaceFqdn, global::Common.Fabric.Security.AzureCredentialFactory.Create());
                    _logger?.LogInformation("ServiceBusPdfJobQueue initialized with DefaultAzureCredential for {Namespace}", namespaceFqdn);
                }
                else
                {
                    _logger?.LogWarning("ServiceBusPdfJobQueue is not configured: no Service Bus connection string or namespace FQDN is present");
                    _isConfigured = false;
                    return;
                }

                _sender = _client.CreateSender(QueueName);
                _receiver = _client.CreateReceiver(QueueName, new ServiceBusReceiverOptions
                {
                    ReceiveMode = ServiceBusReceiveMode.ReceiveAndDelete
                });
                _isConfigured = true;
            }
            catch (Exception ex)
            {
                _logger?.LogWarning(ex, "Failed to initialize Service Bus client - PDF queue will be unavailable");
                _isConfigured = false;
            }
        }

        public void Enqueue(string transferId)
        {
            if (string.IsNullOrEmpty(transferId))
                return;

            // Add to local cache for quick lookup
            if (!_localCache.TryAdd(transferId, 1))
            {
                _logger?.LogDebug("Transfer {TransferId} already queued (local cache)", transferId);
                return;
            }

            if (!_isConfigured || _sender == null)
            {
                _logger?.LogWarning("Service Bus is not configured - PDF job queued locally only for {TransferId}", transferId);
                return;
            }

            try
            {
                // Send message to Service Bus asynchronously (fire and forget for interface compatibility)
                Task.Run(async () =>
                {
                    try
                    {
                        var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(transferId))
                        {
                            MessageId = transferId,
                            Subject = "pdf-generation",
                            ContentType = "text/plain"
                        };

                        await _sender.SendMessageAsync(message);
                        _logger?.LogInformation("Enqueued PDF generation job for transfer {TransferId}", transferId);
                    }
                    catch (Exception ex)
                    {
                        _logger?.LogError(ex, "Failed to enqueue PDF job for transfer {TransferId}", transferId);
                    }
                });
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to start enqueue task for transfer {TransferId}", transferId);
            }
        }

        public bool TryDequeue(out string transferId)
        {
            transferId = string.Empty;

            if (!_isConfigured || _receiver == null)
            {
                // Fall back to local cache
                foreach (var key in _localCache.Keys)
                {
                    if (_localCache.TryRemove(key, out _))
                    {
                        transferId = key;
                        return true;
                    }
                }
                return false;
            }

            try
            {
                // Try to receive a message synchronously (blocking for interface compatibility)
                var task = Task.Run(async () =>
                {
                    var message = await _receiver.ReceiveMessageAsync(TimeSpan.FromMilliseconds(100));
                    return message;
                });

                var message = task.GetAwaiter().GetResult();
                if (message != null)
                {
                    transferId = Encoding.UTF8.GetString(message.Body);
                    _localCache.TryRemove(transferId, out _);
                    _logger?.LogDebug("Dequeued PDF generation job for transfer {TransferId}", transferId);
                    return true;
                }
            }
            catch (Exception ex)
            {
                _logger?.LogWarning(ex, "Failed to dequeue PDF job from Service Bus");
            }

            return false;
        }

        public bool IsQueued(string transferId)
        {
            // Check local cache first (fast path)
            if (_localCache.ContainsKey(transferId))
                return true;

            // For Service Bus, we can't efficiently check without consuming the message
            // So we rely on the local cache for this check
            return false;
        }
    }
}
