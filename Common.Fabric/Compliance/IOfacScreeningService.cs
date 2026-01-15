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
            await Task.CompletedTask;
            // PRODUCTION: OFAC exact match screening requires real sanctions database integration
            throw new InvalidOperationException(
                $"OFAC exact match screening requires real sanctions database integration (OFAC SDN, UN, EU lists). " +
                $"No hardcoded IsMatch=false allowed in production. Entity: {entity?.Name}");
        }

        public async Task<List<FuzzyMatchResult>> PerformFuzzyMatchAsync(EntityInfo entity, double threshold, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: OFAC fuzzy match screening requires real sanctions database integration
            throw new InvalidOperationException(
                $"OFAC fuzzy match screening requires real sanctions database integration. " +
                $"No empty list returns allowed in production. Entity: {entity?.Name}, Threshold: {threshold}");
        }

        public async Task<List<AliasMatchResult>> PerformAliasMatchAsync(EntityInfo entity, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: OFAC alias match screening requires real sanctions database integration
            throw new InvalidOperationException(
                $"OFAC alias match screening requires real sanctions database integration. " +
                $"No empty list returns allowed in production. Entity: {entity?.Name}");
        }
    }
}
