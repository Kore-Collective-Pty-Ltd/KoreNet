using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services;

namespace Common.Fabric.Extensions
{
    public static class UniversalLickServiceExtensions
    {
        public static async Task<LickAuthenticationResult> AuthenticateReleaseAsync(
            this IUniversalLickService service,
            string dealId,
            List<string> releaseCodes,
            CancellationToken ct = default)
        {
            var signatures = new List<Common.Fabric.Models.LickSignature>();
            
            foreach (var code in releaseCodes)
            {
                var signatureResult = await service.GenerateLickSignatureAsync(
                    $"RELEASE|{dealId}|{code}",
                    code,
                    ct);

                if (signatureResult.Success)
                {
                    signatures.Add(new Common.Fabric.Models.LickSignature
                    {
                        SignerId = code,
                        Signature = signatureResult.Signature,
                        Timestamp = signatureResult.Timestamp,
                        Payload = $"RELEASE|{dealId}|{code}"
                    });
                }
            }

            var multiSigResult = await service.ValidateMultiSignatureAsync(
                signatures,
                System.Math.Min(2, signatures.Count),
                ct);

            return new LickAuthenticationResult
            {
                IsAuthenticated = multiSigResult.IsValid,
                DealId = dealId,
                ValidatedSignatures = multiSigResult.ValidSignatures,
                AuthenticatedAt = System.DateTime.UtcNow
            };
        }

        public class LickAuthenticationResult
        {
            public bool IsAuthenticated { get; set; }
            public string DealId { get; set; } = string.Empty;
            public int ValidatedSignatures { get; set; }
            public System.DateTime AuthenticatedAt { get; set; }
        }
    }
}
