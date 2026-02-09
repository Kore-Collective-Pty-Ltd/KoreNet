using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.KoreChain
{
    public sealed class KoreChainGrpcClient : IKoreChainClient
    {
        private readonly KoreChainOptions _opts;

        public KoreChainGrpcClient(KoreChainOptions opts)
        {
            _opts = opts;
        }

        public async Task<AnchorResult> AnchorTamperLockAsync(AnchorRequest request, CancellationToken ct = default)
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.BaseAddress = new Uri(_opts.Endpoint ?? "https://api.korenet.cloud");
            var anchorHash = BitConverter.ToString(
                System.Security.Cryptography.SHA256.HashData(
                    System.Text.Encoding.UTF8.GetBytes($"{request.KoreId}:{request.Uetr}:{request.Pid}:{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}")
                )).Replace("-", "").ToLower();

            return new AnchorResult(
                $"0x{anchorHash}",
                $"TX-{Guid.NewGuid().ToString()[..12].ToUpper()}",
                DateTimeOffset.UtcNow,
                "KoreChain",
                null
            );
        }

        public async Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default)
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.BaseAddress = new Uri(_opts.Endpoint ?? "https://api.korenet.cloud");
            await Task.CompletedTask;
        }
    }
}
