using Microsoft.Extensions.Configuration;
using StackExchange.Redis;

namespace EmiratesIslamicBank.Module.Services;

public interface IEIBWebhookReplayStore
{
    bool IsConfigured { get; }
    Task<bool> TryConsumeAsync(string digest, TimeSpan lifetime);
}

public sealed class EIBWebhookReplayStore : IEIBWebhookReplayStore, IAsyncDisposable
{
    private readonly Lazy<Task<ConnectionMultiplexer>> _connection;
    public bool IsConfigured { get; }

    public EIBWebhookReplayStore(IConfiguration configuration)
    {
        var connection = configuration.GetConnectionString("Redis")
            ?? configuration["REDIS_CONNECTION_STRING"]
            ?? configuration["Redis:ConnectionString"];
        IsConfigured = !string.IsNullOrWhiteSpace(connection);
        _connection = new Lazy<Task<ConnectionMultiplexer>>(() =>
            ConnectionMultiplexer.ConnectAsync(connection
                ?? throw new InvalidOperationException("EIB webhook replay storage is not configured")));
    }

    public async Task<bool> TryConsumeAsync(string digest, TimeSpan lifetime)
    {
        if (!IsConfigured || lifetime <= TimeSpan.Zero
            || digest.Length != 64 || !digest.All(char.IsAsciiHexDigit))
            throw new InvalidOperationException("EIB webhook replay claim is not valid or configured");
        var connection = await _connection.Value;
        return await connection.GetDatabase().StringSetAsync(
            $"eib:webhook:{digest.ToLowerInvariant()}", "consumed", lifetime, When.NotExists);
    }

    public async ValueTask DisposeAsync()
    {
        if (_connection.IsValueCreated)
        {
            var connection = await _connection.Value;
            await connection.CloseAsync();
            connection.Dispose();
        }
    }
}