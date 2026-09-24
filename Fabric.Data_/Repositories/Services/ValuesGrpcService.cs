using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Fabric.Data.Data.Models;
using Grpc.Core;
using Fabric.Data.Repositories;
using Microsoft.Extensions.Logging;
namespace Fabric.Data.Services
{
    public class ValuesGrpcService : FabricData.FabricDataBase
    {
        private readonly IValueRepository _repo;
        private readonly ILogger<ValuesGrpcService> _logger;
        public ValuesGrpcService(IValueRepository repo, ILogger<ValuesGrpcService> logger)
        {
            _repo = repo;
            _logger = logger;
        }

        public override async Task<SetValueResponse> SetValue(SetValueRequest req, ServerCallContext ctx)
        {
            try
            {

                var record = await _repo.GetAsync(req.Key, "") ?? new ValueRecord { Key = req.Key };
                record.Value = req.Value;
                record.Updated = DateTime.UtcNow;
                await _repo.SetAsync(record);
                return new SetValueResponse { Success = true };
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "SetValue failed");
                throw new RpcException(new Status(StatusCode.Internal, $"SetValue failed: {ex.Message}"));
            }
        }

        public override async Task<GetValueResponse> GetValue(GetValueRequest req, ServerCallContext ctx)
        {
            try
            {

                var record = await _repo.GetAsync(req.Key, "");
                return record == null
                    ? new GetValueResponse { Found = false }
                    : new GetValueResponse { Found = true, Value = record.Value };
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "GetValue failed");
                throw new RpcException(new Status(StatusCode.Internal, $"GetValue failed: {ex.Message}"));
            }
        }
    }
}
