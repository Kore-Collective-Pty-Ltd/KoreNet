using RabbitMQ.Client;
using RabbitMQ.Client.Events;
using KoreNet.API.Messaging;
using System.Text;
using System.Text.Json;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Background service that listens for transaction events on RabbitMQ
    /// </summary>
    public class TransactionEventListenerService : BackgroundService
    {
        private readonly IServiceProvider _serviceProvider;
        private readonly IConfiguration _configuration;
        private readonly ILogger<TransactionEventListenerService> _logger;
        private IConnection? _connection;
        private IModel? _channel;

        public TransactionEventListenerService(
            IServiceProvider serviceProvider,
            IConfiguration configuration,
            ILogger<TransactionEventListenerService> logger)
        {
            _serviceProvider = serviceProvider;
            _configuration = configuration;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var rabbitMqConfig = _configuration.GetConnectionString("RabbitMQ");
            if (string.IsNullOrEmpty(rabbitMqConfig))
            {
                _logger.LogWarning("RabbitMQ connection string not configured, skipping transaction event listener");
                return;
            }

            try
            {
                await InitializeRabbitMQAsync(rabbitMqConfig);
                await StartListeningAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to start transaction event listener");
            }
        }

        private async Task InitializeRabbitMQAsync(string connectionString)
        {
            await Task.CompletedTask; // For async signature

            var factory = new ConnectionFactory();
            factory.Uri = new Uri(connectionString);
            
            _connection = factory.CreateConnection();
            _channel = _connection.CreateModel();

            // Declare exchanges and queues for transaction events
            var exchanges = new[]
            {
                "korenet.vault.events",
                "korenet.bank.events", 
                "korenet.compliance.events",
                "korenet.settlement.events"
            };

            foreach (var exchange in exchanges)
            {
                _channel.ExchangeDeclare(exchange, ExchangeType.Topic, durable: true);
            }

            // Declare queue for transaction processor
            var queueName = "korenet.transaction.processor";
            _channel.QueueDeclare(queueName, durable: true, exclusive: false, autoDelete: false);

            // Bind to relevant topics
            var bindings = new[]
            {
                ("korenet.vault.events", "vault.transfer.*"),
                ("korenet.bank.events", "bank.transfer.*"),
                ("korenet.compliance.events", "compliance.check.*"),
                ("korenet.settlement.events", "settlement.*")
            };

            foreach (var (exchange, routingKey) in bindings)
            {
                _channel.QueueBind(queueName, exchange, routingKey);
            }

            _logger.LogInformation("RabbitMQ initialized for transaction event listening");
        }

        private async Task StartListeningAsync(CancellationToken stoppingToken)
        {
            if (_channel == null)
            {
                _logger.LogError("Channel not initialized");
                return;
            }

            var consumer = new EventingBasicConsumer(_channel);
            consumer.Received += async (model, ea) =>
            {
                try
                {
                    using var scope = _serviceProvider.CreateScope();
                    var handler = scope.ServiceProvider.GetRequiredService<TransactionEventHandler>();

                    var body = ea.Body.ToArray();
                    var message = Encoding.UTF8.GetString(body);
                    var routingKey = ea.RoutingKey;

                    _logger.LogDebug("Received message: {RoutingKey}", routingKey);

                    await handler.HandleAsync(routingKey, message);

                    // Acknowledge the message
                    _channel.BasicAck(ea.DeliveryTag, false);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to process message: {RoutingKey}", ea.RoutingKey);
                    
                    // Reject the message and requeue it
                    _channel.BasicNack(ea.DeliveryTag, false, true);
                }
            };

            _channel.BasicConsume("korenet.transaction.processor", false, consumer);

            _logger.LogInformation("Started listening for transaction events");

            // Keep the service running until cancellation is requested
            // Use Task.Delay with infinite timeout to properly yield the thread
            try
            {
                await Task.Delay(Timeout.InfiniteTimeSpan, stoppingToken);
            }
            catch (OperationCanceledException)
            {
                // Expected when stoppingToken is cancelled
                _logger.LogInformation("Transaction event listener stopping");
            }
        }

        public override void Dispose()
        {
            _channel?.Close();
            _channel?.Dispose();
            _connection?.Close();
            _connection?.Dispose();
            base.Dispose();
        }
    }
}
