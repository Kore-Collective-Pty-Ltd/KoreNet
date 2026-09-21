using System.Net;
using StackExchange.Redis;

namespace KoreNet.RedisVerifier;

public static class Program
{
    public static async Task<int> Main(string[] args)
    {
        try
        {
            if (args.Length != 0)
                return 2;
            var buffer = new char[16385];
            var length = 0;
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
            while (length < buffer.Length)
            {
                var read = await Console.In.ReadAsync(buffer.AsMemory(length), deadline.Token);
                if (read == 0)
                    break;
                length += read;
            }
            if (length == 0 || length == buffer.Length)
                return 2;
            var options = Parse(new string(buffer, 0, length));
            Array.Clear(buffer);
            var connectionTask = ConnectionMultiplexer.ConnectAsync(options);
            ConnectionMultiplexer connection;
            try
            {
                connection = await connectionTask.WaitAsync(deadline.Token);
            }
            catch
            {
                _ = connectionTask.ContinueWith(completed =>
                {
                    if (completed.IsCompletedSuccessfully)
                        completed.Result.Dispose();
                    else
                        _ = completed.Exception;
                }, TaskScheduler.Default);
                throw;
            }
            using (connection)
                await connection.GetDatabase().PingAsync().WaitAsync(deadline.Token);
            Console.WriteLine("REDIS_VERIFIED");
            return 0;
        }
        catch
        {
            Console.Error.WriteLine("REDIS_VERIFICATION_FAILED");
            return 1;
        }
    }

    public static ConfigurationOptions Parse(string value)
    {
        var options = ConfigurationOptions.Parse(value, ignoreUnknown: false);
        if (options.EndPoints.Count != 1 || options.EndPoints[0] is not DnsEndPoint endpoint ||
            !string.Equals(endpoint.Host, "korenet-redis.redis.cache.windows.net", StringComparison.OrdinalIgnoreCase) ||
            endpoint.Port != 6380 || !options.Ssl || string.IsNullOrWhiteSpace(options.Password) ||
            (!string.IsNullOrEmpty(options.SslHost) &&
             !string.Equals(options.SslHost, endpoint.Host, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException("Redis configuration outside fixed canonical endpoint");
        options.SslHost = endpoint.Host;
        options.SslProtocols = System.Security.Authentication.SslProtocols.Tls12 | System.Security.Authentication.SslProtocols.Tls13;
        options.AbortOnConnectFail = true;
        options.ConnectRetry = 0;
        options.ConnectTimeout = 5000;
        options.AsyncTimeout = 5000;
        options.SyncTimeout = 5000;
        options.AllowAdmin = false;
        return options;
    }
}