using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Fabric.Data.Data.Models;
using Grpc.Core;
using Fabric.Data.Repositories;
using Common.Fabric.Services;
namespace Fabric.Data.Services
{
    public class IdentityGrpcService : FabricData.FabricDataBase
    {
        private readonly IIdentityRepository _repo;
        private readonly IKoreIdService _koreIdService;
        public IdentityGrpcService(IIdentityRepository repo, IKoreIdService koreIdService) 
        { 
            _repo = repo; 
            _koreIdService = koreIdService;
        }

        public override async Task<CreateUserResponse> CreateUser(CreateUserRequest req, ServerCallContext ctx)
        {
            var id = _koreIdService.GenerateEntityKoreId();
            var user = new IdentityRecord { Id = id, Username = req.Username, Email = req.Email, CreatedAt = DateTime.UtcNow };
            await _repo.CreateAsync(user);
            return new CreateUserResponse { Success = true, UserId = id };
        }

        public override async Task<GetUserResponse> GetUser(GetUserRequest req, ServerCallContext ctx)
        {
            var u = await _repo.GetUserAsync(req.UserId);
            return u == null
                ? new GetUserResponse { Found = false }
                : new GetUserResponse { Found = true, UserId = u.Id, Username = u.Username, Email = u.Email };
        }
    }
}
