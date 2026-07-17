using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IAuthenticationService
{
    Task<AuthenticationResponse?> LoginAsync(string email, string password);
    Task<bool> LogoutAsync();
    Task<string?> GetTokenAsync();
    Task<bool> IsAuthenticatedAsync();
    Task<UserProfile?> GetCurrentUserAsync();
    Task<bool> RefreshTokenAsync();
}
