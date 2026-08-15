using System;
using System.Collections.Generic;
using System.IdentityModel.Tokens.Jwt;
using System.Linq;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Common.Fabric.Models;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.IdentityModel.Tokens;

namespace Common.Fabric.Services
{
    /// <summary>
    /// KorePassport service for creating and validating global authentication passports
    /// Combines JWT, mTLS, LICK, and KoreID into unified authentication context
    /// </summary>
    public interface IKorePassportService
    {
        Task<KorePassport> CreatePassportAsync(string koreId, string entityType, string entityName, List<string> roles, int clearanceLevel = 1);
        Task<KorePassport> CreatePassportFromJwtAsync(string jwtToken);
        Task<bool> ValidatePassportAsync(KorePassport passport);
        Task<KorePassport> EnrichPassportAsync(KorePassport passport, Dictionary<string, string> headers);
        Task<string> GenerateJwtTokenAsync(KorePassport passport);
        Task<bool> ValidateJwtTokenAsync(string token);
        Task<bool> ValidateLickSignatureAsync(string timestamp, string signature, string body);
        Task<bool> ValidateMtlsCertificateAsync(string certificateThumbprint);
    }
    
    public class KorePassportService : IKorePassportService
    {
        private readonly ILogger<KorePassportService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IKoreIdService _koreIdService;
        private readonly ILickSigner _lickSigner;
        private readonly IEncryptionService _encryptionService;
        
        public KorePassportService(
            ILogger<KorePassportService> logger,
            IConfiguration configuration,
            IKoreIdService koreIdService,
            ILickSigner lickSigner,
            IEncryptionService encryptionService)
        {
            _logger = logger;
            _configuration = configuration;
            _koreIdService = koreIdService;
            _lickSigner = lickSigner;
            _encryptionService = encryptionService;
        }
        
        public async Task<KorePassport> CreatePassportAsync(
            string koreId, 
            string entityType, 
            string entityName, 
            List<string> roles, 
            int clearanceLevel = 1)
        {
            try
            {
                var passport = new KorePassport
                {
                    PassportId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    IssuedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddHours(24),
                    KoreId = koreId,
                    EntityType = entityType,
                    EntityName = entityName,
                    Roles = roles ?? new List<string>(),
                    ClearanceLevel = clearanceLevel
                };
                
                // Set transaction limits based on clearance level
                passport.TransactionLimits = GetTransactionLimits(clearanceLevel);
                
                // Set allowed rails based on roles
                passport.AllowedRails = GetAllowedRails(roles);
                
                _logger.LogInformation("Created passport {PassportId} for entity with clearance level {ClearanceLevel}", 
                    passport.PassportId, clearanceLevel);
                
                return await Task.FromResult(passport);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating passport for entity");
                throw;
            }
        }
        
        public async Task<KorePassport> CreatePassportFromJwtAsync(string jwtToken)
        {
            try
            {
                var handler = new JwtSecurityTokenHandler();
                var token = handler.ReadJwtToken(jwtToken);
                
                var passport = new KorePassport
                {
                    PassportId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    IssuedAt = token.ValidFrom,
                    ExpiresAt = token.ValidTo,
                    Jwt = new JwtAuthentication
                    {
                        Token = jwtToken,
                        Issuer = token.Issuer,
                        Audience = token.Audiences.FirstOrDefault() ?? string.Empty,
                        Claims = token.Claims.ToDictionary(c => c.Type, c => c.Value)
                    }
                };
                
                // Extract standard claims
                passport.KoreId = token.Claims.FirstOrDefault(c => c.Type == "kore_id")?.Value ?? _koreIdService.GenerateEntityKoreId();
                passport.EntityType = token.Claims.FirstOrDefault(c => c.Type == "entity_type")?.Value ?? "Unknown";
                passport.EntityName = token.Claims.FirstOrDefault(c => c.Type == "name" || c.Type == "sub")?.Value ?? "Unknown";
                
                // Extract roles
                var rolesClaim = token.Claims.FirstOrDefault(c => c.Type == "roles" || c.Type == ClaimTypes.Role)?.Value;
                if (!string.IsNullOrEmpty(rolesClaim))
                {
                    passport.Roles = rolesClaim.Split(',').Select(r => r.Trim()).ToList();
                }
                
                // Extract clearance level
                var clearanceClaim = token.Claims.FirstOrDefault(c => c.Type == "clearance_level")?.Value;
                if (int.TryParse(clearanceClaim, out var clearance))
                {
                    passport.ClearanceLevel = clearance;
                }
                
                _logger.LogInformation("Created passport from JWT with clearance level {ClearanceLevel}", passport.ClearanceLevel);
                
                return await Task.FromResult(passport);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating passport from JWT");
                throw;
            }
        }
        
        public async Task<bool> ValidatePassportAsync(KorePassport passport)
        {
            try
            {
                // Check expiration
                if (DateTime.UtcNow >= passport.ExpiresAt)
                {
                    _logger.LogWarning("Passport {PassportId} has expired", passport.PassportId);
                    return false;
                }
                
                // Validate KoreID
                if (!_koreIdService.ValidateKoreId(passport.KoreId))
                {
                    _logger.LogWarning("Passport {PassportId} has invalid KoreID", passport.PassportId);
                    return false;
                }
                
                // Validate JWT if present
                if (passport.Jwt != null && !string.IsNullOrEmpty(passport.Jwt.Token))
                {
                    if (!await ValidateJwtTokenAsync(passport.Jwt.Token))
                    {
                        _logger.LogWarning("Passport {PassportId} has invalid JWT", passport.PassportId);
                        return false;
                    }
                }
                
                // Validate mTLS if present
                if (passport.Mtls != null && !string.IsNullOrEmpty(passport.Mtls.CertificateThumbprint))
                {
                    if (!await ValidateMtlsCertificateAsync(passport.Mtls.CertificateThumbprint))
                    {
                        _logger.LogWarning("Passport {PassportId} has invalid mTLS certificate", passport.PassportId);
                        return false;
                    }
                }
                
                // Validate LICK if present
                if (passport.Lick != null && !string.IsNullOrEmpty(passport.Lick.Signature))
                {
                    if (long.TryParse(passport.Lick.Timestamp, out var ts))
                    {
                        passport.Lick.IsValid = await ValidateLickSignatureAsync(passport.Lick.Timestamp, passport.Lick.Signature, string.Empty);
                    }
                    else
                    {
                        passport.Lick.IsValid = false;
                    }
                }
                
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating passport {PassportId}", passport.PassportId);
                return false;
            }
        }
        
        public async Task<KorePassport> EnrichPassportAsync(KorePassport passport, Dictionary<string, string> headers)
        {
            try
            {
                // Extract mTLS information from headers
                if (headers.TryGetValue("X-Client-Cert-Thumbprint", out var thumbprint))
                {
                    passport.Mtls = new MtlsAuthentication
                    {
                        CertificateThumbprint = thumbprint,
                        IsValid = await ValidateMtlsCertificateAsync(thumbprint)
                    };
                    
                    if (headers.TryGetValue("X-Client-Cert-Subject", out var subject))
                        passport.Mtls.CertificateSubject = subject;
                }
                
                // Extract LICK information from headers
                if (headers.TryGetValue("x-lick-ts", out var lickTs) && 
                    headers.TryGetValue("x-lick-sig", out var lickSig))
                {
                    passport.Lick = new LickAuthentication
                    {
                        Timestamp = lickTs,
                        Signature = lickSig,
IsValid = await ValidateLickSignatureAsync(lickTs, lickSig, string.Empty)
                    };
                    
                    if (headers.TryGetValue("x-lick-key-id", out var keyId))
                        passport.Lick.KeyId = keyId;
                }
                
                // Extract device/environment information
                if (headers.TryGetValue("X-Device-Id", out var deviceId))
                    passport.DeviceId = deviceId;
                
                if (headers.TryGetValue("X-Forwarded-For", out var ip))
                    passport.IpAddress = ip;
                else if (headers.TryGetValue("X-Real-IP", out var realIp))
                    passport.IpAddress = realIp;
                
                if (headers.TryGetValue("User-Agent", out var userAgent))
                    passport.UserAgent = userAgent;
                
                return passport;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error enriching passport {PassportId}", passport.PassportId);
                return passport;
            }
        }
        
        public async Task<string> GenerateJwtTokenAsync(KorePassport passport)
        {
            try
            {
                var claims = new List<Claim>
                {
                    new Claim("kore_id", passport.KoreId),
                    new Claim("entity_type", passport.EntityType),
                    new Claim("name", passport.EntityName),
                    new Claim("passport_id", passport.PassportId),
                    new Claim("clearance_level", passport.ClearanceLevel.ToString()),
                    new Claim("roles", string.Join(",", passport.Roles))
                };
                
                // Add jurisdictions
                if (passport.Jurisdictions.Any())
                {
                    claims.Add(new Claim("jurisdictions", string.Join(",", passport.Jurisdictions)));
                }
                
                // Get JWT secret from configuration
                var jwtSecret = _configuration["JwtValidation:SecretKey"] 
                    ?? _configuration["JWT:SecretKey"]
                    ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                    ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                    ?? throw new InvalidOperationException(
                        "JWT signing secret is not configured. Supply JwtValidation:SecretKey, "
                        + "JWT:SecretKey, JWT_SECRET_KEY or JWT_SECRET from Key Vault. "
                        + "Refusing to sign with a built-in fallback.");
                
                var key = new Microsoft.IdentityModel.Tokens.SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret));
                var credentials = new Microsoft.IdentityModel.Tokens.SigningCredentials(key, Microsoft.IdentityModel.Tokens.SecurityAlgorithms.HmacSha256);
                
                var tokenHandler = new JwtSecurityTokenHandler();
                var tokenDescriptor = new SecurityTokenDescriptor
                {
                    Subject = new ClaimsIdentity(claims),
                    Expires = passport.ExpiresAt,
                    Issuer = "korenet.cloud",
                    Audience = "api.korenet.cloud",
                    SigningCredentials = credentials
                };
                
                var token = tokenHandler.CreateToken(tokenDescriptor);
                return tokenHandler.WriteToken(token);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating JWT for passport {PassportId}", passport.PassportId);
                throw;
            }
        }
        
        public async Task<bool> ValidateJwtTokenAsync(string token)
        {
            try
            {
                var handler = new JwtSecurityTokenHandler();
                
                if (!handler.CanReadToken(token))
                    return false;
                
                // Get JWT secret from configuration
                var jwtSecret = _configuration["JwtValidation:SecretKey"] 
                    ?? _configuration["JWT:SecretKey"]
                    ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                    ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                    ?? throw new InvalidOperationException(
                        "JWT signing secret is not configured. Supply JwtValidation:SecretKey, "
                        + "JWT:SecretKey, JWT_SECRET_KEY or JWT_SECRET from Key Vault. "
                        + "Refusing to sign with a built-in fallback.");
                
                var key = new Microsoft.IdentityModel.Tokens.SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret));
                
                var validationParameters = new Microsoft.IdentityModel.Tokens.TokenValidationParameters
                {
                    ValidateIssuer = true,
                    ValidIssuer = "korenet.cloud",
                    ValidateAudience = true,
                    ValidAudience = "api.korenet.cloud",
                    ValidateIssuerSigningKey = true,
                    IssuerSigningKey = key,
                    RequireExpirationTime = true,
                    ValidateLifetime = true,
                    ClockSkew = TimeSpan.FromMinutes(5)
                };
                
                handler.ValidateToken(token, validationParameters, out var validatedToken);
                return validatedToken != null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating JWT token");
                return false;
            }
        }
        
        public async Task<bool> ValidateLickSignatureAsync(string timestamp, string signature, string body)
        {
            try
            {
                if (!long.TryParse(timestamp, out var ts))
                {
                    _logger.LogWarning("Invalid LICK timestamp format");
                    return false;
                }
                
                // Use LickSigner to verify signature
                var isValid = _lickSigner.Verify(body, ts, signature);
                
                if (!isValid)
                {
                    _logger.LogWarning("LICK signature validation failed");
                }
                
                return isValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating LICK signature");
                return false;
            }
        }
        
        public async Task<bool> ValidateMtlsCertificateAsync(string certificateThumbprint)
        {
            try
            {
                if (string.IsNullOrEmpty(certificateThumbprint))
                    return false;
                
                // Validate certificate thumbprint format (SHA1 = 40 hex chars, SHA256 = 64 hex chars)
                if (certificateThumbprint.Length != 40 && certificateThumbprint.Length != 64)
                {
                    _logger.LogWarning("Invalid certificate thumbprint length: {Length}", certificateThumbprint.Length);
                    return false;
                }
                
                // Validate hex format
                if (!System.Text.RegularExpressions.Regex.IsMatch(certificateThumbprint, "^[0-9A-Fa-f]+$"))
                {
                    _logger.LogWarning("Invalid certificate thumbprint format");
                    return false;
                }
                
                // Check against trusted certificate store
                using var store = new System.Security.Cryptography.X509Certificates.X509Store(
                    System.Security.Cryptography.X509Certificates.StoreName.Root,
                    System.Security.Cryptography.X509Certificates.StoreLocation.CurrentUser);
                
                store.Open(System.Security.Cryptography.X509Certificates.OpenFlags.ReadOnly);
                
                var cert = store.Certificates.Find(
                    System.Security.Cryptography.X509Certificates.X509FindType.FindByThumbprint,
                    certificateThumbprint,
                    validOnly: true);
                
                store.Close();
                
                if (cert.Count == 0)
                {
                    _logger.LogWarning("Certificate with thumbprint {Thumbprint} not found in trusted store", certificateThumbprint);
                    return false;
                }
                
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating mTLS certificate");
                return false;
            }
        }
        
        private Dictionary<string, decimal> GetTransactionLimits(int clearanceLevel)
        {
            return clearanceLevel switch
            {
                >= 5 => new Dictionary<string, decimal> // Tier 5: Sovereign/Military - Unlimited
                {
                    ["USD"] = decimal.MaxValue,
                    ["EUR"] = decimal.MaxValue,
                    ["ZAR"] = decimal.MaxValue,
                    ["BTC"] = decimal.MaxValue
                },
                4 => new Dictionary<string, decimal> // Tier 4: 1B daily
                {
                    ["USD"] = 1_000_000_000m,
                    ["EUR"] = 1_000_000_000m,
                    ["ZAR"] = 20_000_000_000m,
                    ["BTC"] = 50m
                },
                3 => new Dictionary<string, decimal> // Tier 3: 100M daily
                {
                    ["USD"] = 100_000_000m,
                    ["EUR"] = 100_000_000m,
                    ["ZAR"] = 2_000_000_000m,
                    ["BTC"] = 5m
                },
                2 => new Dictionary<string, decimal> // Tier 2: 10M daily
                {
                    ["USD"] = 10_000_000m,
                    ["EUR"] = 10_000_000m,
                    ["ZAR"] = 200_000_000m,
                    ["BTC"] = 0.5m
                },
                _ => new Dictionary<string, decimal> // Tier 1: 1M daily
                {
                    ["USD"] = 1_000_000m,
                    ["EUR"] = 1_000_000m,
                    ["ZAR"] = 20_000_000m,
                    ["BTC"] = 0.05m
                }
            };
        }
        
        private List<string> GetAllowedRails(List<string> roles)
        {
            var rails = new List<string> { "internal" };
            
            if (roles.Contains("sovereign") || roles.Contains("military"))
            {
                rails.AddRange(new[] { "SWIFT", "SEPA", "FEDWIRE", "CHAPS", "RTP", "all_blockchains" });
            }
            else if (roles.Contains("institutional"))
            {
                rails.AddRange(new[] { "SWIFT", "SEPA", "ethereum", "bitcoin", "tron" });
            }
            else
            {
                rails.AddRange(new[] { "ethereum", "bitcoin" });
            }
            
            return rails;
        }
    }
}
