using System;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using RabbitMQ.Client;

namespace KoreNet.API.Messaging
{
    public class RabbitMqEventPublisher : IEventPublisher, IDisposable
    {
        private readonly ILogger<RabbitMqEventPublisher> _logger;
        private readonly IConnection _connection;
        private readonly IModel _channel;
        private readonly string _exchange;

        public RabbitMqEventPublisher(IConfiguration config, ILogger<RabbitMqEventPublisher> logger)
        {
            _logger = logger;
            try
            {
                var cs = config["Events:RabbitMq:ConnectionString"];
                _exchange = config["Events:RabbitMq:Exchange"] ?? "korenet.events";
                var factory = new ConnectionFactory { Uri = new Uri(cs), AutomaticRecoveryEnabled = true, TopologyRecoveryEnabled = true };
                _connection = factory.CreateConnection();
                _channel = _connection.CreateModel();
                _channel.ExchangeDeclare(_exchange, ExchangeType.Topic, durable: true, autoDelete: false);
                _logger.LogInformation("RabbitMQ connection established successfully");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "RabbitMQ connection failed, will use fallback event publishers");
            }
        }

        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            if (_channel == null || !_channel.IsOpen)
            {
                _logger.LogWarning("RabbitMQ channel not available, skipping event publish for topic: {Topic}", topic);
                return Task.CompletedTask;
            }
            
            var body = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(payload));
            var props = _channel.CreateBasicProperties();
            props.Persistent = true;
            _channel.BasicPublish(_exchange, topic, props, body);
            return Task.CompletedTask;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default)
        {
            try
            {
                return Task.FromResult(_connection != null && _connection.IsOpen && _channel != null && _channel.IsOpen);
            }
            catch
            {
                return Task.FromResult(false);
            }
        }

        public void Dispose()
        {
            try { _channel?.Dispose(); } catch { }
            try { _connection?.Dispose(); } catch { }
        }
    }
}
