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

    public class WatchlistServiceStub : IWatchlistService
    {
        public Task RefreshAsync(CancellationToken ct = default) => Task.CompletedTask;
        public Task<bool> IsBlockedAsync(string name, string countryCode, CancellationToken ct = default) => Task.FromResult(false);
        public Task<double> ScoreAsync(string name, string candidate, CancellationToken ct = default) => Task.FromResult(0.0);
    }
}
