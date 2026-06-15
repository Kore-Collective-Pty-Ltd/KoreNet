using System;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services.Idempotency
{
    public interface ISettlementIdempotencyStore
    {
        Task<(bool exists, OrchestrationResult? result)> TryGetAsync(string scope, string key);
        Task SetAsync(string scope, string key, OrchestrationResult result, TimeSpan ttl);
    }
}
