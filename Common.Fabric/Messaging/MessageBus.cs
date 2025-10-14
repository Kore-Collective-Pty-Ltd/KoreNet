using System;
using System.Text.Json;
using System.Threading.Tasks;
using RabbitMQ.Client;
using RabbitMQ.Client.Events;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;

namespace Common.Fabric.Messaging
{
    public class MessageBus : IMessageBus
    {
        private readonly IConnection? _connection;
        private readonly IModel? _channel;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly IRegulatoryComplianceService _complianceService;

        public MessageBus(IConfiguration config, IEncryptionService encryption, IAuditTrail auditTrail, IRegulatoryComplianceService complianceService)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
            _complianceService = complianceService;

            try
            {
                var factory = new ConnectionFactory()
                {
                    HostName = config["MessageBus:HostName"] ?? "localhost",
                    UserName = config["MessageBus:UserName"] ?? "guest",
                    Password = config["MessageBus:Password"] ?? "guest"
                };

                _connection = factory.CreateConnection();
                _channel = _connection.CreateModel();
            }
            catch (Exception ex)
            {
                Console.WriteLine($"MessageBus: RabbitMQ connection failed: {ex.Message}");
                Console.WriteLine("MessageBus: Running in offline mode for local development");
                _connection = null;
                _channel = null;
            }
        }

        public async Task PublishAsync<T>(string topic, T message)
        {
            await _auditTrail.LogAsync("MessagePublished", new { topic, messageType = typeof(T).Name });

            if (_channel == null)
            {
                Console.WriteLine($"MessageBus: Offline mode - skipping publish to topic: {topic}");
                return;
            }

            _channel.QueueDeclare(queue: topic, durable: true, exclusive: false, autoDelete: false, arguments: null);

            var messageBody = JsonSerializer.Serialize(message);
            var encryptedMessage = await _encryption.EncryptAsync(messageBody);
            var body = System.Text.Encoding.UTF8.GetBytes(encryptedMessage);

            var properties = _channel.CreateBasicProperties();
            properties.Persistent = true;

            _channel.BasicPublish(exchange: "", routingKey: topic, basicProperties: properties, body: body);
        }

        public async Task SubscribeAsync<T>(string topic, Func<T, Task> handler)
        {
            await _auditTrail.LogAsync("MessageSubscribed", new { topic, messageType = typeof(T).Name });

            if (_channel == null)
            {
                Console.WriteLine($"MessageBus: Offline mode - skipping subscribe to topic: {topic}");
                return;
            }

            _channel.QueueDeclare(queue: topic, durable: true, exclusive: false, autoDelete: false, arguments: null);

            var consumer = new EventingBasicConsumer(_channel);
            consumer.Received += async (model, ea) =>
            {
                var body = ea.Body.ToArray();
                var encryptedMessage = System.Text.Encoding.UTF8.GetString(body);
                var decryptedMessage = await _encryption.DecryptAsync(encryptedMessage);
                var message = JsonSerializer.Deserialize<T>(decryptedMessage);

                await handler(message);
                _channel.BasicAck(deliveryTag: ea.DeliveryTag, multiple: false);
            };

            _channel.BasicConsume(queue: topic, autoAck: false, consumer: consumer);
        }

        public async Task PublishVaultOperationAsync(string vaultId, string operation, object data)
        {
            var certificates = _complianceService?.GetRegulatoryComplianceCertificates();
            var vaultMessage = new
            {
                VaultId = vaultId,
                Operation = operation,
                Data = data,
                Timestamp = DateTime.UtcNow,
                RegulatoryComplianceCertificates = certificates
            };

            await PublishAsync("vault.operations", vaultMessage);
        }

        public async Task PublishSecurityEventAsync(string eventType, object data)
        {
            var certificates = _complianceService?.GetRegulatoryComplianceCertificates();
            var securityMessage = new
            {
                EventType = eventType,
                Data = data,
                Timestamp = DateTime.UtcNow,
                Severity = "HIGH",
                RegulatoryComplianceCertificates = certificates
            };

            await PublishAsync("security.events", securityMessage);
        }

        public void Dispose()
        {
            _channel?.Close();
            _connection?.Close();
        }
    }
}
