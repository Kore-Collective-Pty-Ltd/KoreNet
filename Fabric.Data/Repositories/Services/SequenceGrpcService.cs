using System.Threading.Tasks;
using Fabric.Data.Protos;
using Grpc.Core;
using Fabric.Data.Repositories;
namespace Fabric.Data.Services
{
    public class SequenceGrpcService : FabricData.FabricDataBase
    {
        private readonly ISequenceRepository _repo;
        public SequenceGrpcService(ISequenceRepository repo) => _repo = repo;

        public override async Task<NextSeqResponse> NextSeq(NextSeqRequest req, ServerCallContext ctx)
        {
            var next = await _repo.NextAsync(req.SequenceName, "");
            return new NextSeqResponse { NextValue = next };
        }
    }
}
