using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using static Fabric.Data.Protos.FabricData;

namespace KoreNet.API.Handlers
{
    public record UserRecord(string UserId, string Username, string Email, int DisplayNumber);

    public interface IIdentityHandler
    {
        Task<string> CreateUserAsync(string username, string email);
        Task<UserRecord> GetUserAsync(string userId);
        Task<bool> AuthenticateUserAsync(string userId, string token);
        Task<bool> UsernameExistsAsync(string username);
    }

    public class IdentityHandler : IIdentityHandler
    {
        private readonly Fabric.Data.Protos.FabricData.FabricDataClient _client;
        private readonly IAuthenticationService _authService;
        private readonly IAuditTrail _auditTrail;

        public IdentityHandler(Fabric.Data.Protos.FabricData.FabricDataClient client, IAuthenticationService authService, IAuditTrail auditTrail)
        {
            _client = client;
            _authService = authService;
            _auditTrail = auditTrail;
        }

        public async Task<string> CreateUserAsync(string username, string email)
        {
            await _auditTrail.LogAsync("CreateUser", new { username, email });
            
            var rsp = await _client.CreateUserAsync(new CreateUserRequest { Username = username, Email = email });
            if (!rsp.Success) throw new Exception("User creation failed");
            
            await _auditTrail.LogAsync("UserCreated", new { userId = rsp.UserId, username });
            return rsp.UserId;
        }

        public async Task<UserRecord> GetUserAsync(string userId)
        {
            await _auditTrail.LogAsync("GetUser", new { userId });
            
            var rsp = await _client.GetUserAsync(new GetUserRequest { UserId = userId });
            if (!rsp.Found) throw new KeyNotFoundException($"User {userId} not found");
            
            return new UserRecord(rsp.UserId, rsp.Username, rsp.Email, rsp.DisplayNumber);
        }

        public async Task<bool> AuthenticateUserAsync(string userId, string token)
        {
            await _auditTrail.LogAsync("AuthenticateUser", new { userId });
            return await _authService.ValidateTokenAsync(userId, token);
        }

        public async Task<bool> UsernameExistsAsync(string username)
        {
            try
            {
                var request = new GetUserByUsernameRequest { Username = username };
                var response = await _client.GetUserByUsernameAsync(request);
                return response.Found;
            }
            catch
            {
                return false;
            }
        }
    }
}
