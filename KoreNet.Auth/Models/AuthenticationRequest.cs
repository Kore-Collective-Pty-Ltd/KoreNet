namespace KoreNet.Auth.Models;

/// <summary>
/// Authentication request model
/// </summary>
public class AuthenticationRequest
{
    public string Username { get; set; } = string.Empty;
    public string Password { get; set; } = string.Empty;
    public string? TwoFactorCode { get; set; }
    public bool RememberMe { get; set; }
}

/// <summary>
/// Token refresh request model
/// </summary>
public class TokenRefreshRequest
{
    public string RefreshToken { get; set; } = string.Empty;
}

/// <summary>
/// LICK signature request model
/// </summary>
public class LickSignatureRequest
{
    public string Payload { get; set; } = string.Empty;
    public string KeyDomain { get; set; } = "default";
    public string? Timestamp { get; set; }
}

/// <summary>
/// LICK verification request model
/// </summary>
public class LickVerificationRequest
{
    public string Payload { get; set; } = string.Empty;
    public string Signature { get; set; } = string.Empty;
    public string Timestamp { get; set; } = string.Empty;
    public string KeyDomain { get; set; } = "default";
}
