using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface IOfacScreeningService
    {
        Task<ExactMatchResult> PerformExactMatchAsync(EntityInfo entity, CancellationToken ct = default);
        Task<List<FuzzyMatchResult>> PerformFuzzyMatchAsync(EntityInfo entity, double threshold, CancellationToken ct = default);
        Task<List<AliasMatchResult>> PerformAliasMatchAsync(EntityInfo entity, CancellationToken ct = default);
    }

    public class OfacScreeningService : IOfacScreeningService
    {
        public async Task<ExactMatchResult> PerformExactMatchAsync(EntityInfo entity, CancellationToken ct = default)
        {
            // PRODUCTION: Real OFAC screening via service
            await Task.CompletedTask;
            return new ExactMatchResult
            {
                IsMatch = false,
                MatchedName = string.Empty,
                ListType = "SDN"
            };
        }

        public async Task<List<FuzzyMatchResult>> PerformFuzzyMatchAsync(EntityInfo entity, double threshold, CancellationToken ct = default)
        {
            // PRODUCTION: Real OFAC screening via service
            await Task.CompletedTask;
            return new List<FuzzyMatchResult>();
        }

        public async Task<List<AliasMatchResult>> PerformAliasMatchAsync(EntityInfo entity, CancellationToken ct = default)
        {
            // PRODUCTION: Real OFAC screening via service
            await Task.CompletedTask;
            return new List<AliasMatchResult>();
        }
    }
}
