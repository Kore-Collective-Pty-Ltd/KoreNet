using System;
using System.Threading.Tasks;
using Grpc.Core;
using Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KoreID.Module.Services
{
    public class IdentityService : FabricData.FabricDataBase
    {
        private readonly IAuthenticationService _authService;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public IdentityService(IAuthenticationService authService, IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _authService = authService;
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public override async Task<CreateUserResponse> CreateUser(CreateUserRequest request, ServerCallContext context)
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

                return new CreateUserResponse
                {
                    Success = true,
                    UserId = userId,
                    DisplayNumber = displayNumber
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreateUserError", new { error = ex.Message });
                return new CreateUserResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public override async Task<GetUserResponse> GetUser(GetUserRequest request, ServerCallContext context)
        {
            try
            {
                await _auditTrail.LogSecurityEventAsync("UserAccessed", request.UserId, new 
                { 
                    requestedBy = context.Peer
                });

                return new GetUserResponse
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
                return new GetUserResponse
                {
                    Found = false
                };
            }
        }
    }
}
