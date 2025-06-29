using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Fabric.Data.Data.Models;
using Grpc.Core;
using Fabric.Data.Repositories;
namespace Fabric.Data.Services
{
    public class IdentityGrpcService : FabricData.FabricDataBase
    {
        private readonly IIdentityRepository _repo;
        public IdentityGrpcService(IIdentityRepository repo) => _repo = repo;

        public override async Task<CreateUserResponse> CreateUser(CreateUserRequest req, ServerCallContext ctx)
        {
            var id = Guid.NewGuid();
            var user = new IdentityRecord { Id = id, Username = req.Username, Email = req.Email, CreatedAt = DateTime.UtcNow }; 
            await _repo.CreateAsync(user);
            return new CreateUserResponse { Success = true, UserId = id.ToString(), DisplayNumber = 0 };
        }

        public override async Task<GetUserResponse> GetUser(GetUserRequest req, ServerCallContext ctx)
        {
            var id = Guid.Parse(req.UserId);
            var u = await _repo.GetAsync(id);
            return u == null
                ? new GetUserResponse { Found = false }
                : new GetUserResponse { Found = true, UserId = u.Id.ToString(), Username = u.Username, Email = u.Email, DisplayNumber = u.DisplayNumber };
        }
    }
}
