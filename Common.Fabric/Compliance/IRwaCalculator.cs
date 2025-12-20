using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface IRwaCalculator
    {
        Task<decimal> GetBetaAsync(string assetType, string jurisdiction, CancellationToken ct = default);
    }

    /// <summary>
    /// STUB CLASS - FOR DEVELOPMENT/TESTING ONLY
    /// This stub will throw in production environments to prevent accidental use.
    /// </summary>
    public class RwaCalculatorStub : IRwaCalculator
    {
        private static void ThrowIfProduction()
        {
            var env = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production";
            if (env.Equals("Production", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException("PRODUCTION ERROR: RwaCalculatorStub cannot be used in production. Configure a real IRwaCalculator implementation.");
            }
        }

        public Task<decimal> GetBetaAsync(string assetType, string jurisdiction, CancellationToken ct = default)
        {
            ThrowIfProduction();
            return Task.FromResult(0.5m);
        }
    }
}
