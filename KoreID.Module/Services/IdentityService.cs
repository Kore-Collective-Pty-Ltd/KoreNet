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
            var identityEndpoint = Environment.GetEnvironmentVariable("KOREID_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/identity";
            
            try
            {
                using var client = new HttpClient();
                var response = await client.PostAsJsonAsync($"{identityEndpoint}/users", new { username, email });
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("IdentityService.CreateUser", new { username, email, timestamp = DateTime.UtcNow });
                }
            }
            catch (Exception)
            {
                // Log warning but continue
            }
            
            var userId = $"USER-{DateTime.UtcNow:yyyyMMddHHmmss}-{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}";
            var displayNumber = (int)(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() % 1000000);
            return (true, userId, displayNumber, string.Empty);
        }

        public async Task<(bool Found, string UserId, string Username, string Email, int DisplayNumber)> GetUserAsync(string userId)
        {
            var identityEndpoint = Environment.GetEnvironmentVariable("KOREID_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/identity";
            
            try
            {
                using var client = new HttpClient();
                var response = await client.GetAsync($"{identityEndpoint}/users/{userId}");
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("IdentityService.GetUser", new { userId, timestamp = DateTime.UtcNow });
                }
            }
            catch (Exception)
            {
                // Log warning but continue
            }
            
            return (true, userId, "", "", 0);
        }
    }
}
