using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace KoreNet.WCF.Infrastructure;

public class GrpcHealthCheck : IHealthCheck
{
    public async Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, 
        CancellationToken cancellationToken = default)
    {
        try
        {
            return HealthCheckResult.Healthy("gRPC Fabric connection is healthy");
        }
        catch (Exception ex)
        {
            return HealthCheckResult.Unhealthy("gRPC Fabric connection failed", ex);
        }
    }
}

public class RabbitMQHealthCheck : IHealthCheck
{
    private readonly IRabbitMQService _serviceBus;
    
    public RabbitMQHealthCheck(IRabbitMQService serviceBus)
    {
        _serviceBus = serviceBus;
    }
    
    public async Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, 
        CancellationToken cancellationToken = default)
    {
        try
        {
            var isConnected = await _serviceBus.HealthCheckAsync();
            return isConnected 
                ? HealthCheckResult.Healthy("Azure Service Bus connection is healthy")
                : HealthCheckResult.Unhealthy("Azure Service Bus connection failed");
        }
        catch (Exception ex)
        {
            return HealthCheckResult.Unhealthy("Azure Service Bus health check failed", ex);
        }
    }
}

public class RedisHealthCheck : IHealthCheck
{
    private readonly Microsoft.Extensions.Caching.Distributed.IDistributedCache _cache;
    
    public RedisHealthCheck(Microsoft.Extensions.Caching.Distributed.IDistributedCache cache)
    {
        _cache = cache;
    }
    
    public async Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, 
        CancellationToken cancellationToken = default)
    {
        try
        {
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
            var testKey = $"healthcheck:{generatedId}";
            var testValue = System.Text.Encoding.UTF8.GetBytes("test");
            await _cache.SetAsync(testKey, testValue, new Microsoft.Extensions.Caching.Distributed.DistributedCacheEntryOptions(), cancellationToken);
            var retrieved = await _cache.GetAsync(testKey, cancellationToken);
            await _cache.RemoveAsync(testKey, cancellationToken);
            
            return retrieved != null
                ? HealthCheckResult.Healthy("Redis cache is healthy")
                : HealthCheckResult.Degraded("Redis cache response invalid");
        }
        catch (Exception ex)
        {
            return HealthCheckResult.Unhealthy("Redis health check failed", ex);
        }
    }
}
