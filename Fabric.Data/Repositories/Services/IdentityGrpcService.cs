using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Fabric.Data.Data.Models;
using Grpc.Core;
using Fabric.Data.Repositories;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
namespace Fabric.Data.Services
{
    public class IdentityGrpcService : FabricData.FabricDataBase
    {
        private readonly IIdentityRepository _repo;
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<IdentityGrpcService> _logger;
        public IdentityGrpcService(IIdentityRepository repo, IKoreIdService koreIdService, ILogger<IdentityGrpcService> logger)
        {
            _repo = repo;
            _koreIdService = koreIdService;
            _logger = logger;
        }

        public override async Task<CreateUserResponse> CreateUser(CreateUserRequest req, ServerCallContext ctx)
        {
            try
            {

                var id = _koreIdService.GenerateEntityKoreId();
                var user = new IdentityRecord { Id = id, Username = req.Username, Email = req.Email, CreatedAt = DateTime.UtcNow };
                await _repo.CreateAsync(user);
                return new CreateUserResponse { Success = true, UserId = id };
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "CreateUser failed");
                throw new RpcException(new Status(StatusCode.Internal, $"CreateUser failed: {ex.Message}"));
            }
        }

        public override async Task<GetUserResponse> GetUser(GetUserRequest req, ServerCallContext ctx)
        {
            try
            {

                var u = await _repo.GetUserAsync(req.UserId);
                return u == null
                    ? new GetUserResponse { Found = false }
                    : new GetUserResponse { Found = true, UserId = u.Id, Username = u.Username, Email = u.Email };
                    }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "GetUser failed");
                throw new RpcException(new Status(StatusCode.Internal, $"GetUser failed: {ex.Message}"));
            }
        }
    }
}
