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

        public Task<(bool Success, string UserId, int DisplayNumber, string Error)> CreateUserAsync(string username, string email)
        {
            // PRODUCTION: User creation requires real identity provider integration (Azure AD B2C, Auth0, etc.)
            throw new InvalidOperationException($"User creation requires real identity provider integration. No Guid.NewGuid() user ID or Random() display number generation allowed in production. Username: {username}");
        }

        public Task<(bool Found, string UserId, string Username, string Email, int DisplayNumber)> GetUserAsync(string userId)
        {
            // PRODUCTION: User retrieval requires real identity provider integration (Azure AD B2C, Auth0, etc.)
            throw new InvalidOperationException($"User retrieval requires real identity provider integration. No hardcoded user data allowed in production. UserId: {userId}");
        }
    }
}
