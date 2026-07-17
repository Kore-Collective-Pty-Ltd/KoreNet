using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Models;
using Common.Fabric.Services;

namespace Common.Fabric.Extensions
{
    public static class ReconciliationServiceExtensions
    {
        public static async Task<Services.ReconciliationResult> ReconcileTransactionAsync(
            this IReconciliationService service,
            string dealId,
            CancellationToken ct = default)
        {
            var request = new ReconciliationRequest
            {
                Category = "DEAL",
                FromDate = System.DateTime.UtcNow.AddDays(-1),
                ToDate = System.DateTime.UtcNow,
                VaultId = dealId,
                Region = "GLOBAL"
            };

            var result = await service.ReconcileTransactionsAsync(request);
            
            return new Services.ReconciliationResult
            {
                IsReconciled = result.IsReconciled
            };
        }
    }
}
