using KoreNet.Common.Enums;

namespace KoreNet.Auth.Models;

/// <summary>
/// KoreNet user identity model
/// </summary>
public class KoreNetUser
{
    public string Id { get; set; } = string.Empty;
    public string Username { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? DisplayName { get; set; }
    public KoreNetRole Role { get; set; } = KoreNetRole.Viewer;
    public List<string> Permissions { get; set; } = new();
    public List<string> VaultAccess { get; set; } = new();
    public JurisdictionType? Jurisdiction { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime? LastLoginAt { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Authentication result
/// </summary>
public class AuthenticationResult
{
    public bool IsAuthenticated { get; set; }
    public string? Token { get; set; }
    public string? RefreshToken { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public KoreNetUser? User { get; set; }
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Token validation result
/// </summary>
public class TokenValidationResult
{
    public bool IsValid { get; set; }
    public KoreNetUser? User { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime? ExpiresAt { get; set; }
}

/// <summary>
/// LICK signature result
/// </summary>
public class LickSignatureResult
{
    public bool IsValid { get; set; }
    public string? Signature { get; set; }
    public string? Timestamp { get; set; }
    public string? ErrorMessage { get; set; }
}
