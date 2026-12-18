using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using KoreNet.Auth.Models;
using KoreNet.Common.Enums;
using KoreNet.Config.Options;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Tokens;

namespace KoreNet.Auth.Services;

/// <summary>
/// JWT token service for generating and validating tokens
/// </summary>
public class JwtTokenService
{
    private readonly KoreNetOptions _options;
    private readonly JwtSecurityTokenHandler _tokenHandler;
    
    public JwtTokenService(IOptions<KoreNetOptions> options)
    {
        _options = options.Value;
        _tokenHandler = new JwtSecurityTokenHandler();
    }
    
    /// <summary>
    /// Generates a JWT token for the specified user
    /// </summary>
    public string GenerateToken(KoreNetUser user)
    {
        var securityKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(_options.Security.JwtSecret));
        var credentials = new SigningCredentials(securityKey, SecurityAlgorithms.HmacSha256);
        
        var claims = new List<Claim>
        {
            new(ClaimTypes.NameIdentifier, user.Id),
            new(ClaimTypes.Name, user.Username),
            new(ClaimTypes.Email, user.Email),
            new(ClaimTypes.Role, user.Role.ToString()),
            new("korenet_role", user.Role.ToString()),
        };
        
        // Add permissions as claims
        foreach (var permission in user.Permissions)
        {
            claims.Add(new Claim("permission", permission));
        }
        
        // Add vault access as claims
        foreach (var vaultId in user.VaultAccess)
        {
            claims.Add(new Claim("vault_access", vaultId));
        }
        
        if (user.Jurisdiction.HasValue)
        {
            claims.Add(new Claim("jurisdiction", user.Jurisdiction.Value.ToString()));
        }
        
        var token = new JwtSecurityToken(
            issuer: _options.Security.JwtIssuer,
            audience: _options.Security.JwtAudience,
            claims: claims,
            expires: DateTime.UtcNow.AddMinutes(_options.Security.JwtExpirationMinutes),
            signingCredentials: credentials
        );
        
        return _tokenHandler.WriteToken(token);
    }
    
    /// <summary>
    /// Validates a JWT token and returns the user information
    /// </summary>
    public Models.TokenValidationResult ValidateToken(string token)
    {
        try
        {
            var securityKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(_options.Security.JwtSecret));
            
            var validationParameters = new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidateAudience = true,
                ValidateLifetime = true,
                ValidateIssuerSigningKey = true,
                ValidIssuer = _options.Security.JwtIssuer,
                ValidAudience = _options.Security.JwtAudience,
                IssuerSigningKey = securityKey,
                ClockSkew = TimeSpan.FromMinutes(5)
            };
            
            var principal = _tokenHandler.ValidateToken(token, validationParameters, out var validatedToken);
            
            if (validatedToken is not JwtSecurityToken jwtToken)
            {
                return new Models.TokenValidationResult
                {
                    IsValid = false,
                    ErrorMessage = "Invalid token format"
                };
            }
            
            var user = ExtractUserFromClaims(principal.Claims);
            
            return new Models.TokenValidationResult
            {
                IsValid = true,
                User = user,
                ExpiresAt = jwtToken.ValidTo
            };
        }
        catch (SecurityTokenExpiredException)
        {
            return new Models.TokenValidationResult
            {
                IsValid = false,
                ErrorMessage = "Token has expired"
            };
        }
        catch (Exception ex)
        {
            return new Models.TokenValidationResult
            {
                IsValid = false,
                ErrorMessage = $"Token validation failed: {ex.Message}"
            };
        }
    }
    
    private static KoreNetUser ExtractUserFromClaims(IEnumerable<Claim> claims)
    {
        var claimsList = claims.ToList();
        
        var user = new KoreNetUser
        {
            Id = claimsList.FirstOrDefault(c => c.Type == ClaimTypes.NameIdentifier)?.Value ?? string.Empty,
            Username = claimsList.FirstOrDefault(c => c.Type == ClaimTypes.Name)?.Value ?? string.Empty,
            Email = claimsList.FirstOrDefault(c => c.Type == ClaimTypes.Email)?.Value ?? string.Empty,
            Permissions = claimsList.Where(c => c.Type == "permission").Select(c => c.Value).ToList(),
            VaultAccess = claimsList.Where(c => c.Type == "vault_access").Select(c => c.Value).ToList()
        };
        
        var roleStr = claimsList.FirstOrDefault(c => c.Type == "korenet_role" || c.Type == ClaimTypes.Role)?.Value;
        if (Enum.TryParse<KoreNetRole>(roleStr, out var role))
        {
            user.Role = role;
        }
        
        var jurisdictionStr = claimsList.FirstOrDefault(c => c.Type == "jurisdiction")?.Value;
        if (Enum.TryParse<JurisdictionType>(jurisdictionStr, out var jurisdiction))
        {
            user.Jurisdiction = jurisdiction;
        }
        
        return user;
    }
}
