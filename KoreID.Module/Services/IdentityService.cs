using System;
using System.Threading.Tasks;
using Grpc.Core;
using FabricDataProtos = Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KoreID.Module.Services
{
    public class IdentityService : FabricDataProtos.FabricData.FabricDataBase
    {
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public IdentityService(IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public override async Task<FabricDataProtos.CreateUserResponse> CreateUser(FabricDataProtos.CreateUserRequest request, ServerCallContext context)
        {
            try
            {
                var userId = Guid.NewGuid().ToString();
                var displayNumber = new Random().Next(1000, 9999);

                await _auditTrail.LogSecurityEventAsync("UserCreated", userId, new
                {
                    username = request.Username,
                    email = request.Email,
                    requestedBy = context.Peer
                });

                return new FabricDataProtos.CreateUserResponse
                {
                    Success = true,
                    UserId = userId,
                    DisplayNumber = displayNumber
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreateUserError", new { error = ex.Message });
                return new FabricDataProtos.CreateUserResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public override async Task<FabricDataProtos.GetUserResponse> GetUser(FabricDataProtos.GetUserRequest request, ServerCallContext context)
        {
            try
            {
                await _auditTrail.LogSecurityEventAsync("UserAccessed", request.UserId, new
                {
                    requestedBy = context.Peer
                });

                return new FabricDataProtos.GetUserResponse
                {
                    Found = true,
                    UserId = request.UserId,
                    Username = "sample_user",
                    Email = "user@korenet.cloud",
                    DisplayNumber = 1234
                };
            }
            catch (Exception ex)
            {
                return new FabricDataProtos.GetUserResponse
                {
                    Found = false
                };
            }
        }
    }
}
