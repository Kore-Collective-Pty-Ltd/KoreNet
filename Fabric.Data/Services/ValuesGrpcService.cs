using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Fabric.Data.Data.Models;
using Grpc.Core;
using Fabric.Data.Repositories;
namespace Fabric.Data.Services
{
    public class ValuesGrpcService : FabricData.FabricDataBase
    {
        private readonly IValueRepository _repo;
        public ValuesGrpcService(IValueRepository repo) => _repo = repo;

        public override async Task<SetValueResponse> SetValue(SetValueRequest req, ServerCallContext ctx)
        {
            var record = await _repo.GetAsync(req.Key, req.Owner) ?? new ValueRecord { Key = req.Key, Owner = req.Owner };
            record.Value = req.Value;
            record.Updated = DateTime.UtcNow;
            await _repo.SetAsync(record);
            return new SetValueResponse { Success = true };
        }

        public override async Task<GetValueResponse> GetValue(GetValueRequest req, ServerCallContext ctx)
        {
            var record = await _repo.GetAsync(req.Key, req.Owner);
            return record == null
                ? new GetValueResponse { Found = false }
                : new GetValueResponse { Found = true, Value = record.Value };
        }
    }
}
