using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Models;

namespace Common.Fabric.Services
{
    public static class ReconciliationServiceExtensions
    {
        public static async Task<dynamic> ReconcileTransactionAsync(
            this IReconciliationService service,
            string transactionId,
            CancellationToken ct = default)
        {
            var request = new ReconciliationRequest
            {
                Category = "transaction",
                FromDate = DateTime.UtcNow.AddDays(-30),
                ToDate = DateTime.UtcNow,
                TransactionTypes = new List<string> { transactionId }
            };
            var result = await service.ReconcileTransactionsAsync(request);
            return new { IsReconciled = result.IsReconciled };
        }
    }

    public static class UniversalLickServiceExtensions
    {
        public static async Task<LickAuthenticationResult> AuthenticateReleaseAsync(
            this IUniversalLickService service,
            string releaseId,
            List<string> releaseCodes,
            CancellationToken ct = default)
        {
            var payload = $"{releaseId}:{string.Join(",", releaseCodes)}";
            var signerId = "system-release-authority";
            
            var signatureResult = await service.GenerateLickSignatureAsync(payload, signerId, ct);
            
            return new LickAuthenticationResult
            {
                IsAuthenticated = signatureResult.Success,
                ReleaseId = releaseId,
                Signature = signatureResult.Signature,
                Timestamp = DateTime.UtcNow,
                ErrorMessage = signatureResult.ErrorMessage
            };
        }
    }

    public class LickAuthenticationResult
    {
        public bool IsAuthenticated { get; set; }
        public string ReleaseId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
