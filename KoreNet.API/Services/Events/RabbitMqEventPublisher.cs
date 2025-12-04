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
        private IConnection _connection;
        private IModel _channel;
        private readonly string _exchange;
        private readonly string _connectionString;
        private readonly ConnectionFactory _factory;

        public RabbitMqEventPublisher(IConfiguration config, ILogger<RabbitMqEventPublisher> logger)
        {
            _logger = logger;
            _connectionString = config["Events:RabbitMq:ConnectionString"];
            _exchange = config["Events:RabbitMq:Exchange"] ?? "korenet.events";
            _factory = new ConnectionFactory { Uri = new Uri(_connectionString), AutomaticRecoveryEnabled = true, TopologyRecoveryEnabled = true, RequestedConnectionTimeout = TimeSpan.FromSeconds(5) };
            
            try
            {
                _connection = _factory.CreateConnection();
                _channel = _connection.CreateModel();
                _channel.ExchangeDeclare(_exchange, ExchangeType.Topic, durable: true, autoDelete: false);
                _logger.LogInformation("RabbitMQ connection established successfully");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to connect to RabbitMQ on startup. Will retry on publish.");
                _connection = null;
                _channel = null;
            }
        }

        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            try
            {
                EnsureConnection();
                if (_channel == null || !_channel.IsOpen)
                {
                    _logger.LogWarning("RabbitMQ channel not available, skipping publish for topic: {Topic}", topic);
                    return Task.CompletedTask;
                }
                
                var body = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(payload));
                var props = _channel.CreateBasicProperties();
                props.Persistent = true;
                _channel.BasicPublish(_exchange, topic, props, body);
                return Task.CompletedTask;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to publish to RabbitMQ topic: {Topic}", topic);
                return Task.CompletedTask;
            }
        }
        
        private void EnsureConnection()
        {
            if (_connection != null && _connection.IsOpen && _channel != null && _channel.IsOpen)
            {
                return;
            }
            
            try
            {
                _connection?.Dispose();
                _channel?.Dispose();
                _connection = _factory.CreateConnection();
                _channel = _connection.CreateModel();
                _channel.ExchangeDeclare(_exchange, ExchangeType.Topic, durable: true, autoDelete: false);
                _logger.LogInformation("RabbitMQ connection re-established");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to re-establish RabbitMQ connection");
                _connection = null;
                _channel = null;
            }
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
