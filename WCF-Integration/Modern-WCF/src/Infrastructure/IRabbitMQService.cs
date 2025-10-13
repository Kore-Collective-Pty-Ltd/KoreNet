namespace KoreNet.WCF.Infrastructure;

public interface IRabbitMQService
{
    Task PublishAsync<T>(string routingKey, T message);
    bool IsConnected();
    Task<bool> HealthCheckAsync();
}
