# KoreNet Cross-Module Integration Guide

## Overview

This guide explains how KoreNet modules communicate with each other through the Fabric layer using gRPC, RabbitMQ, and Redis.

## Architecture Summary

```
┌─────────────────────────────────────────────────────────────┐
│                    KoreNet Modules                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │ KoreID   │  │ KorePulse│  │KoreValues│  │Stablecoin│   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘   │
│       │             │              │             │          │
│       └─────────────┴──────────────┴─────────────┘          │
│                          │                                   │
└──────────────────────────┼───────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                   Fabric Layer (Common.Fabric)              │
│  ┌───────────┐  ┌──────────┐  ┌────────┐  ┌─────────────┐ │
│  │   gRPC    │  │ RabbitMQ │  │ Redis  │  │    LICK     │ │
│  │ Services  │  │ Message  │  │ Cache  │  │    HMAC     │ │
│  └─────┬─────┘  └────┬─────┘  └───┬────┘  └──────┬──────┘ │
└────────┼─────────────┼────────────┼───────────────┼─────────┘
         │             │            │               │
         ▼             ▼            ▼               ▼
┌─────────────────────────────────────────────────────────────┐
│              Infrastructure Services                         │
│  ┌──────────────┐  ┌────────────┐  ┌──────────────────────┐│
│  │ Fabric.Data  │  │  RabbitMQ  │  │  Redis Cluster       ││
│  │  gRPC:50051  │  │  :5672     │  │  :6379               ││
│  └──────────────┘  └────────────┘  └──────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

## Communication Patterns

### 1. Internal Module-to-Module Communication (via Fabric)

All internal KoreNet module communication uses:
- **gRPC** - Primary protocol for synchronous operations
- **RabbitMQ** - Message bus for asynchronous operations
- **Redis** - Distributed cache for shared state
- **LICK HMAC** - Authentication for all internal communications

### 2. External API Communication

External clients access KoreNet via:
- **REST API** - KoreNet.API at `https://api.korenet.cloud`
- **JWT Authentication** - Bearer tokens for API access

## Integration Components

### Fabric.Data gRPC Service

**Endpoint:** `fabric-data.korenet-prod.svc.cluster.local:50051`

**Key Services:**
- Vault operations (CreateVault, GetVault, UpdateVault)
- User management (CreateUser, GetUser)
- Value storage (SetValue, GetValue)
- Multi-signature validation
- Bank account pairing

**Example gRPC Call (C#):**
```csharp
using Fabric.Data.Protos;
using Grpc.Net.Client;

var channel = GrpcChannel.ForAddress("http://fabric-data:50051");
var client = new FabricData.FabricDataClient(channel);

var request = new GetVaultRequest { VaultId = "KV-MASTER-EUR-500B" };
var response = await client.GetVaultAsync(request);

if (response.Found)
{
    Console.WriteLine($"Vault: {response.VaultId}");
    Console.WriteLine($"Balance: {response.Balance} {response.Currency}");
}
```

### RabbitMQ Message Bus

**Endpoint:** `korenet-rabbitmq:5672`

**Configuration:**
- Username: `korenet`
- Password: `korenet-prod-rabbitmq`
- Exchange: Direct
- Queues: Topic-based

**Key Topics:**
- `vault.operations` - Vault state changes
- `security.events` - Security alerts
- `payment.processing` - Payment notifications
- `compliance.events` - Regulatory events

**Example Message Publishing (C#):**
```csharp
using Common.Fabric.Messaging;

public class VaultService
{
    private readonly IMessageBus _messageBus;
    
    public VaultService(IMessageBus messageBus)
    {
        _messageBus = messageBus;
    }
    
    public async Task NotifyVaultUpdate(string vaultId, double balance)
    {
        await _messageBus.PublishVaultOperationAsync(
            vaultId,
            "balance_updated",
            new { NewBalance = balance, Timestamp = DateTime.UtcNow }
        );
    }
}
```

**Example Message Subscription (C#):**
```csharp
await _messageBus.SubscribeAsync<VaultUpdateMessage>(
    "vault.operations",
    async (message) =>
    {
        Console.WriteLine($"Vault {message.VaultId}: {message.Operation}");
        await ProcessVaultUpdate(message);
    }
);
```

### Redis Cache

**Endpoint:** `korenet-redis-master:6379`

**Configuration:**
- Authentication: Enabled (secret: `redis-auth`)
- TLS: Enabled
- Architecture: Replication (master + replicas)

**Use Cases:**
- Session state
- Temporary vault locks
- Rate limiting
- Distributed locking

**Example Redis Usage (C#):**
```csharp
using StackExchange.Redis;

var redis = ConnectionMultiplexer.Connect(
    "korenet-redis-master:6379,password=<secret>,ssl=true"
);

var db = redis.GetDatabase();

// Set vault state
await db.StringSetAsync($"vault:{vaultId}:state", "locked", TimeSpan.FromMinutes(5));

// Get vault state
var state = await db.StringGetAsync($"vault:{vaultId}:state");
```

### LICK HMAC Authentication

LICK (Lightweight Integrity Check Key) provides HMAC-based authentication for internal service communication.

**Configuration:**
- Secret stored in Azure Key Vault: `koreconfigsa`
- Secret name: `KORE_LICK_HMAC_KEY`
- Algorithm: HMAC-SHA256

**Implementation Pattern:**

```csharp
using Common.Fabric.Security;

public class LICKAuthenticatedRequest
{
    private readonly ILICKKeyService _lickService;
    
    public async Task<HttpResponseMessage> SendAuthenticatedRequest(string endpoint, object payload)
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var jsonPayload = JsonSerializer.Serialize(payload);
        
        // Generate LICK signature
        var signature = await _lickService.GenerateSignature(jsonPayload, timestamp);
        
        var request = new HttpRequestMessage(HttpMethod.Post, endpoint);
        request.Headers.Add("x-lick-ts", timestamp);
        request.Headers.Add("x-lick-sig", signature);
        request.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
        request.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");
        
        return await _httpClient.SendAsync(request);
    }
}
```

## Module Integration Examples

### Example 1: KoreID → Fabric.Data (User Creation)

```csharp
// In KoreID.Module
public class KoreIDService
{
    private readonly FabricData.FabricDataClient _fabricClient;
    
    public async Task<string> CreateIdentity(string username, string email)
    {
        var request = new CreateUserRequest
        {
            Username = username,
            Email = email,
            PasswordHash = HashPassword(password)
        };
        
        var response = await _fabricClient.CreateUserAsync(request);
        
        if (response.Success)
        {
            return response.UserId;
        }
        
        throw new Exception($"User creation failed: {response.Error}");
    }
}
```

### Example 2: KoreValues → MessageBus (Value Change Notification)

```csharp
// In KoreValues.Module
public class ValuesService
{
    private readonly IMessageBus _messageBus;
    
    public async Task UpdateValue(string key, string value, string owner)
    {
        // Store in Fabric
        await _fabricClient.SetValueAsync(new SetValueRequest
        {
            Key = key,
            Value = value,
            Owner = owner
        });
        
        // Notify other modules
        await _messageBus.PublishAsync("values.updated", new
        {
            Key = key,
            Owner = owner,
            Timestamp = DateTime.UtcNow
        });
    }
}
```

### Example 3: Stablecoin → Multiple Systems (Minting Operation)

```csharp
// In Stablecoin.Module
public class StablecoinMintService
{
    private readonly FabricData.FabricDataClient _fabricClient;
    private readonly IMessageBus _messageBus;
    private readonly IDatabase _redis;
    
    public async Task<string> MintStablecoin(string vaultId, double amount)
    {
        // 1. Acquire distributed lock via Redis
        var lockKey = $"mint:lock:{vaultId}";
        var lockAcquired = await _redis.LockTakeAsync(lockKey, "mint-op", TimeSpan.FromSeconds(30));
        
        if (!lockAcquired)
        {
            throw new Exception("Cannot acquire mint lock");
        }
        
        try
        {
            // 2. Update vault via gRPC
            var updateResponse = await _fabricClient.UpdateVaultAsync(new UpdateVaultRequest
            {
                VaultId = vaultId,
                Delta = amount
            });
            
            if (!updateResponse.Success)
            {
                throw new Exception($"Vault update failed: {updateResponse.Error}");
            }
            
            // 3. Publish event via RabbitMQ
            await _messageBus.PublishAsync("stablecoin.minted", new
            {
                VaultId = vaultId,
                Amount = amount,
                Timestamp = DateTime.UtcNow,
                TransactionId = Guid.NewGuid().ToString()
            });
            
            // 4. Cache result in Redis
            await _redis.StringSetAsync(
                $"stablecoin:last_mint:{vaultId}",
                JsonSerializer.Serialize(new { Amount = amount, Time = DateTime.UtcNow }),
                TimeSpan.FromHours(1)
            );
            
            return "Mint successful";
        }
        finally
        {
            // 5. Release lock
            await _redis.LockReleaseAsync(lockKey, "mint-op");
        }
    }
}
```

## Dependency Injection Setup

### Module Startup Configuration

```csharp
using Common.Fabric;
using Grpc.Net.Client;

public class Startup
{
    public void ConfigureServices(IServiceCollection services, IConfiguration configuration)
    {
        // Add Common.Fabric services
        services.AddCommonFabric(configuration);
        
        // Add gRPC client
        services.AddGrpcClient<FabricData.FabricDataClient>(options =>
        {
            options.Address = new Uri("http://fabric-data:50051");
        });
        
        // Add module-specific services
        services.AddScoped<IKoreIDService, KoreIDService>();
        
        // Configure RabbitMQ
        configuration["MessageBus:HostName"] = "korenet-rabbitmq";
        configuration["MessageBus:UserName"] = "korenet";
        configuration["MessageBus:Password"] = Environment.GetEnvironmentVariable("RABBITMQ_PASSWORD");
    }
}
```

## Environment Variables

### Required for Module Integration

```bash
# Fabric gRPC
FABRIC_GRPC_ENDPOINT=fabric-data:50051

# RabbitMQ
MESSAGEBUS_HOSTNAME=korenet-rabbitmq
MESSAGEBUS_PORT=5672
MESSAGEBUS_USERNAME=korenet
MESSAGEBUS_PASSWORD=<from-secret>

# Redis
REDIS_ENDPOINT=korenet-redis-master:6379
REDIS_PASSWORD=<from-secret>
REDIS_SSL=true

# LICK Authentication
LICK_HMAC_KEY=<from-azure-keyvault>

# PostgreSQL
DB_HOST=korenet-postgresql
DB_PORT=5432
DB_NAME=korenet
DB_USER=korenet
DB_PASSWORD=<from-secret>
```

## Health Checks

Each module should implement health checks for:

```csharp
public class HealthCheckService
{
    public async Task<bool> CheckFabricConnectivity()
    {
        try
        {
            var response = await _fabricClient.GetValueAsync(new GetValueRequest
            {
                Key = "healthcheck",
                Owner = "system"
            });
            return true;
        }
        catch
        {
            return false;
        }
    }
    
    public async Task<bool> CheckRabbitMQConnectivity()
    {
        // MessageBus health check
        return _messageBus != null;
    }
    
    public async Task<bool> CheckRedisConnectivity()
    {
        try
        {
            return await _redis.PingAsync();
        }
        catch
        {
            return false;
        }
    }
}
```

## Testing Integration

### Integration Test Example

```csharp
using Xunit;

public class CrossModuleIntegrationTests
{
    [Fact]
    public async Task TestVaultCreationAndRetrieval()
    {
        // Arrange
        var fabricClient = CreateFabricClient();
        var vaultId = $"TEST-{Guid.NewGuid()}";
        
        // Act - Create vault
        var createResponse = await fabricClient.CreatePayLockXVaultAsync(new CreatePayLockXVaultRequest
        {
            OwnerId = "test-user",
            InitialBalance = 1000.00,
            Currency = "USD",
            VaultName = "Test Vault"
        });
        
        Assert.True(createResponse.Success);
        
        // Act - Retrieve vault
        var getResponse = await fabricClient.GetVaultAsync(new GetVaultRequest
        {
            VaultId = createResponse.VaultId
        });
        
        // Assert
        Assert.True(getResponse.Found);
        Assert.Equal(1000.00, getResponse.Balance);
        Assert.Equal("USD", getResponse.Currency);
    }
}
```

## Monitoring and Observability

### Key Metrics to Track

1. **gRPC Metrics**
   - Request latency
   - Error rates
   - Active connections

2. **RabbitMQ Metrics**
   - Queue depth
   - Message rate
   - Consumer count

3. **Redis Metrics**
   - Cache hit rate
   - Memory usage
   - Connection count

### Logging Pattern

```csharp
using Common.Fabric.Logging;

public class ModuleService
{
    private readonly IStructuredLogger _logger;
    
    public async Task PerformOperation()
    {
        await _logger.LogAsync("OperationStarted", new
        {
            Module = "KoreID",
            Operation = "CreateUser",
            Timestamp = DateTime.UtcNow
        });
        
        try
        {
            // Operation logic
            
            await _logger.LogAsync("OperationCompleted", new
            {
                Module = "KoreID",
                Operation = "CreateUser",
                Duration = stopwatch.ElapsedMilliseconds
            });
        }
        catch (Exception ex)
        {
            await _logger.LogAsync("OperationFailed", new
            {
                Module = "KoreID",
                Operation = "CreateUser",
                Error = ex.Message,
                StackTrace = ex.StackTrace
            });
            throw;
        }
    }
}
```

## Troubleshooting

### Common Issues

1. **gRPC Connection Failures**
   - Check DNS resolution: `nslookup fabric-data`
   - Verify service exists: `kubectl get svc fabric-data -n korenet-prod`
   - Check network policies

2. **RabbitMQ Connection Issues**
   - Verify credentials in secrets
   - Check RabbitMQ pod status
   - Review connection logs

3. **Redis Connection Problems**
   - Verify TLS configuration
   - Check password in secret
   - Confirm Redis master is running

4. **LICK Authentication Failures**
   - Verify Azure Key Vault access
   - Check HMAC key retrieval
   - Validate signature generation

## Production Checklist

- [ ] All modules registered with Common.Fabric
- [ ] gRPC clients configured with proper endpoints
- [ ] RabbitMQ connections with credentials from secrets
- [ ] Redis configured with TLS and authentication
- [ ] LICK HMAC keys retrieved from Azure Key Vault
- [ ] Health checks implemented for all integrations
- [ ] Logging configured for all cross-module calls
- [ ] Monitoring dashboards configured
- [ ] Integration tests passing
- [ ] Load testing completed

## Resources

- **Fabric.Data Proto Definitions:** `/Fabric.Data/Protos/korefabric.proto`
- **Common.Fabric Library:** `/Common.Fabric/`
- **Integration Orchestrator:** `/ops/scripts/cross-module-integration-orchestrator.py`
- **Production Configuration:** `/Infrastructure/helm/prod-values-akskoreneet.yaml`

## Support

For integration issues, run the integration orchestrator:

```bash
python3 /home/ubuntu/repos/KoreNet/ops/scripts/cross-module-integration-orchestrator.py
```

This will generate a comprehensive report of all integration points and their status.
