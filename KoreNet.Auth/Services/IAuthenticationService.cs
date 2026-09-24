using KoreNet.Auth.Models;
using KoreNet.Common.Enums;

namespace KoreNet.Auth.Services;

/// <summary>
/// Authentication service interface
/// </summary>
public interface IAuthenticationService
{
    Task<AuthenticationResult> AuthenticateAsync(AuthenticationRequest request, CancellationToken cancellationToken = default);
    Task<TokenValidationResult> ValidateTokenAsync(string token, CancellationToken cancellationToken = default);
    Task<AuthenticationResult> RefreshTokenAsync(TokenRefreshRequest request, CancellationToken cancellationToken = default);
    Task<bool> RevokeTokenAsync(string token, CancellationToken cancellationToken = default);
}

/// <summary>
/// Role context service interface for managing current user role
/// </summary>
public interface IRoleContextService
{
    KoreNetRole CurrentRole { get; }
    KoreNetUser? CurrentUser { get; }
    void SetRole(KoreNetRole role);
    void SetUser(KoreNetUser user);
    bool HasPermission(string permission);
    bool HasVaultAccess(string vaultId);
}

/// <summary>
/// LICK signing service interface for internal service authentication
/// </summary>
public interface ILickSigningService
{
    Task<LickSignatureResult> SignAsync(LickSignatureRequest request, CancellationToken cancellationToken = default);
    Task<bool> VerifyAsync(LickVerificationRequest request, CancellationToken cancellationToken = default);
    string GenerateTimestamp();
}

/// <summary>
/// Authorization service interface
/// </summary>
public interface IAuthorizationService
{
    Task<bool> AuthorizeAsync(KoreNetUser user, string resource, string action, CancellationToken cancellationToken = default);
    Task<bool> AuthorizeVaultAccessAsync(KoreNetUser user, string vaultId, string action, CancellationToken cancellationToken = default);
    Task<bool> AuthorizeTransactionAsync(KoreNetUser user, decimal amount, string currency, CancellationToken cancellationToken = default);
}
