using System;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace KoreID.Module.Services
{
    public class IdentityService
    {
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public IdentityService(IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public async Task<(bool Success, string UserId, int DisplayNumber, string Error)> CreateUserAsync(string username, string email)
        {
            try
            {
                var userId = Guid.NewGuid().ToString();
                var displayNumber = new Random().Next(1000, 9999);

                await _auditTrail.LogSecurityEventAsync("UserCreated", userId, new
                {
                    username = username,
                    email = email
                });

                return (true, userId, displayNumber, string.Empty);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreateUserError", new { error = ex.Message });
                return (false, string.Empty, 0, ex.Message);
            }
        }

        public async Task<(bool Found, string UserId, string Username, string Email, int DisplayNumber)> GetUserAsync(string userId)
        {
            try
            {
                await _auditTrail.LogSecurityEventAsync("UserAccessed", userId, new { });

                return (true, userId, "sample_user", "user@korenet.cloud", 1234);
            }
            catch (Exception ex)
            {
                return (false, string.Empty, string.Empty, string.Empty, 0);
            }
        }
    }
}
