using System.Threading.Tasks;
using Fabric.Data.Protos;
using Grpc.Core;
using Fabric.Data.Repositories;
using Microsoft.Extensions.Logging;
namespace Fabric.Data.Services
{
    public class SequenceGrpcService : FabricData.FabricDataBase
    {
        private readonly ISequenceRepository _repo;
        private readonly ILogger<SequenceGrpcService> _logger;
        public SequenceGrpcService(ISequenceRepository repo, ILogger<SequenceGrpcService> logger)
        {
            _repo = repo;
            _logger = logger;
        }

        public override async Task<NextSeqResponse> NextSeq(NextSeqRequest req, ServerCallContext ctx)
        {
            try
            {

                var next = await _repo.NextAsync(req.SequenceName, "");
                return new NextSeqResponse { NextValue = next };
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "NextSeq failed");
                throw new RpcException(new Status(StatusCode.Internal, $"NextSeq failed: {ex.Message}"));
            }
        }
    }
}
