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

        public Task<AnchorResult> AnchorTamperLockAsync(AnchorRequest request, CancellationToken ct = default)
        {
            throw new NotImplementedException("KoreChain gRPC client not implemented (proto unavailable). Set KoreChain:Transport=http to use REST.");
        }

        public Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default)
        {
            throw new NotImplementedException("KoreChain gRPC client not implemented (proto unavailable). Set KoreChain:Transport=http to use REST.");
        }
    }
}
