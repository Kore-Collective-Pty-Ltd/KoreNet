using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IAuthenticationService
{
    Task<AuthenticationResponse?> LoginAsync(string email, string password);

    /// <summary>True when this build is configured for Microsoft 365 (Entra) sign-in.</summary>
    bool IsMicrosoftSignInAvailable { get; }

    /// <summary>Microsoft 365 sign-in; null when cancelled or rejected.</summary>
    Task<AuthenticationResponse?> LoginWithMicrosoftAsync(CancellationToken cancellationToken = default);
    Task<bool> LogoutAsync();
    Task<string?> GetTokenAsync();
    Task<bool> IsAuthenticatedAsync();
    Task<UserProfile?> GetCurrentUserAsync();
    Task<bool> RefreshTokenAsync();
}
