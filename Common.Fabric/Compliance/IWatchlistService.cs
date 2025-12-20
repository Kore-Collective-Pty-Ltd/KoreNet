using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface IWatchlistService
    {
        Task RefreshAsync(CancellationToken ct = default);
        Task<bool> IsBlockedAsync(string name, string countryCode, CancellationToken ct = default);
        Task<double> ScoreAsync(string name, string candidate, CancellationToken ct = default);
    }

    /// <summary>
    /// STUB CLASS - FOR DEVELOPMENT/TESTING ONLY
    /// This stub will throw in production environments to prevent accidental use.
    /// </summary>
    public class WatchlistServiceStub : IWatchlistService
    {
        private static void ThrowIfProduction()
        {
            var env = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production";
            if (env.Equals("Production", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException("PRODUCTION ERROR: WatchlistServiceStub cannot be used in production. Configure a real IWatchlistService implementation.");
            }
        }

        public Task RefreshAsync(CancellationToken ct = default)
        {
            ThrowIfProduction();
            return Task.CompletedTask;
        }

        public Task<bool> IsBlockedAsync(string name, string countryCode, CancellationToken ct = default)
        {
            ThrowIfProduction();
            return Task.FromResult(false);
        }

        public Task<double> ScoreAsync(string name, string candidate, CancellationToken ct = default)
        {
            ThrowIfProduction();
            return Task.FromResult(0.0);
        }
    }
}
