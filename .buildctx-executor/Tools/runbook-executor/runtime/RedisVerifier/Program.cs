using System.Net;
using StackExchange.Redis;

namespace KoreNet.RedisVerifier;

public static class Program
{
    // Exit codes are the only diagnostic channel: the connection string must never reach stdout, stderr or logs.
    public const int ExitVerified = 0;
    public const int ExitUnknownFailure = 1;
    public const int ExitInputRejected = 2;
    public const int ExitConfigRejected = 3;
    public const int ExitAuthFailed = 4;
    public const int ExitConnectFailed = 5;
    public const int ExitTimeout = 6;

    public static async Task<int> Main(string[] args)
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        ConfigurationOptions options;
        try
        {
            if (args.Length != 0)
                return ExitInputRejected;
            var buffer = new char[16385];
            var length = 0;
            while (length < buffer.Length)
            {
                var read = await Console.In.ReadAsync(buffer.AsMemory(length), deadline.Token);
                if (read == 0)
                    break;
                length += read;
            }
            if (length == 0 || length == buffer.Length)
                return ExitInputRejected;
            options = Parse(new string(buffer, 0, length));
            Array.Clear(buffer);
        }
        catch (OperationCanceledException)
        {
            return Report(ExitTimeout, "REDIS_TIMEOUT");
        }
        catch
        {
            return Report(ExitConfigRejected, "REDIS_CONFIG_REJECTED");
        }

        try
        {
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
            return ExitVerified;
        }
        catch (RedisConnectionException failure)
        {
            return failure.FailureType == ConnectionFailureType.AuthenticationFailure
                ? Report(ExitAuthFailed, "REDIS_AUTH_FAILED")
                : Report(ExitConnectFailed, "REDIS_CONNECT_FAILED");
        }
        catch (Exception failure) when (failure is OperationCanceledException or TimeoutException)
        {
            return Report(ExitTimeout, "REDIS_TIMEOUT");
        }
        catch
        {
            return Report(ExitUnknownFailure, "REDIS_VERIFICATION_FAILED");
        }
    }

    private static int Report(int code, string category)
    {
        Console.Error.WriteLine(category);
        return code;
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