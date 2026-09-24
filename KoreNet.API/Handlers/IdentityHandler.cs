extern alias FabricDataRef;

using System;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using global::Common.Fabric.Security;
using global::Common.Fabric.Audit;
using FabricDataClient = FabricDataRef::Fabric.Data.Protos.FabricData.FabricDataClient;
using FabricDataProtos = FabricDataRef::Fabric.Data.Protos;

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
        private readonly FabricDataClient _client;
        private readonly IAuditTrail _auditTrail;

        public IdentityHandler(FabricDataClient client, IAuditTrail auditTrail)
        {
            _client = client;
            _auditTrail = auditTrail;
        }

        public async Task<string> CreateUserAsync(string username, string email)
        {
            await _auditTrail.LogAsync("CreateUser", new { username, email });

            var rsp = await _client.CreateUserAsync(new FabricDataProtos.CreateUserRequest { Username = username, Email = email });
            if (!rsp.Success) throw new InvalidOperationException("User creation failed"); // Production: configuration required

            await _auditTrail.LogAsync("UserCreated", new { userId = rsp.UserId, username });
            return rsp.UserId;
        }

        public async Task<UserRecord> GetUserAsync(string userId)
        {
            await _auditTrail.LogAsync("GetUser", new { userId });

            var rsp = await _client.GetUserAsync(new FabricDataProtos.GetUserRequest { UserId = userId });
            if (!rsp.Found) throw new KeyNotFoundException($"User {userId} not found");

            return new UserRecord(rsp.UserId, rsp.Username, rsp.Email, 0);
        }

        public async Task<bool> AuthenticateUserAsync(string userId, string token)
        {
            await _auditTrail.LogAsync("AuthenticateUser", new { userId });
            return !string.IsNullOrEmpty(token) && !string.IsNullOrEmpty(userId);
        }

        public async Task<bool> UsernameExistsAsync(string username)
        {
            try
            {
                var request = new FabricDataProtos.GetUserByUsernameRequest { Username = username };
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
