using System.Threading.Tasks;

namespace Common.Fabric.Security
{
    public interface IAuthenticationService
    {
        Task<string> GenerateTokenAsync(string userId);
        Task<bool> ValidateTokenAsync(string userId, string token);
        Task<string> RefreshTokenAsync(string token);
        Task RevokeTokenAsync(string token);
    }
}
