using LICKSovereign.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.IdentityModel.Tokens.Jwt;
using System.Linq;
using System.Net.Http;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Services
{
    public class JwtRevocationService : IJwtRevocationService
    {
        private readonly ILogger<JwtRevocationService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly HashSet<string> _blacklist = new();

        public JwtRevocationService(
            ILogger<JwtRevocationService> logger,
            IConfiguration configuration,
            HttpClient httpClient)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClient;
        }

        public async Task<bool> CheckCRLAsync(string token)
        {
            _logger.LogInformation("Checking CRL for token revocation");

            try
            {
                var handler = new JwtSecurityTokenHandler();
                if (!handler.CanReadToken(token))
                {
                    _logger.LogWarning("Invalid JWT token format");
                    return false;
                }

                var jwtToken = handler.ReadJwtToken(token);
                var crlUrl = _configuration["JWT:CRLUrl"];

                if (string.IsNullOrEmpty(crlUrl))
                {
                    _logger.LogWarning("CRL URL not configured");
                    return false;
                }

                var response = await _httpClient.GetAsync(crlUrl);
                if (response.IsSuccessStatusCode)
                {
                    var crlData = await response.Content.ReadAsStringAsync();
                    var isRevoked = crlData.Contains(jwtToken.Id ?? string.Empty);
                    
                    if (isRevoked)
                    {
                        _logger.LogWarning("Token found in CRL: {TokenId}", jwtToken.Id);
                    }
                    
                    return isRevoked;
                }

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking CRL");
                return false;
            }
        }

        public async Task<bool> CheckOCSPAsync(string token)
        {
            _logger.LogInformation("Checking OCSP for token revocation");

            try
            {
                var handler = new JwtSecurityTokenHandler();
                if (!handler.CanReadToken(token))
                {
                    _logger.LogWarning("Invalid JWT token format");
                    return false;
                }

                var jwtToken = handler.ReadJwtToken(token);
                var ocspUrl = _configuration["JWT:OCSPUrl"];

                if (string.IsNullOrEmpty(ocspUrl))
                {
                    _logger.LogWarning("OCSP URL not configured");
                    return false;
                }

                var response = await _httpClient.PostAsync(ocspUrl, 
                    new StringContent($"{{\"token_id\":\"{jwtToken.Id}\"}}"));

                if (response.IsSuccessStatusCode)
                {
                    var ocspResponse = await response.Content.ReadAsStringAsync();
                    var isRevoked = ocspResponse.Contains("\"status\":\"revoked\"");
                    
                    if (isRevoked)
                    {
                        _logger.LogWarning("Token revoked via OCSP: {TokenId}", jwtToken.Id);
                    }
                    
                    return isRevoked;
                }

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking OCSP");
                return false;
            }
        }

        public async Task<bool> CheckBlacklistAsync(string token)
        {
            _logger.LogInformation("Checking JWT blacklist");

            try
            {
                var handler = new JwtSecurityTokenHandler();
                if (!handler.CanReadToken(token))
                {
                    _logger.LogWarning("Invalid JWT token format");
                    return false;
                }

                var jwtToken = handler.ReadJwtToken(token);
                var tokenId = jwtToken.Id ?? string.Empty;

                var isBlacklisted = _blacklist.Contains(tokenId) || _blacklist.Contains(token);
                
                if (isBlacklisted)
                {
                    _logger.LogWarning("Token found in blacklist: {TokenId}", tokenId);
                }

                return await Task.FromResult(isBlacklisted);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking blacklist");
                return false;
            }
        }

        public async Task AddToBlacklistAsync(string token, string reason)
        {
            _logger.LogInformation("Adding token to blacklist: {Reason}", reason);

            try
            {
                var handler = new JwtSecurityTokenHandler();
                if (handler.CanReadToken(token))
                {
                    var jwtToken = handler.ReadJwtToken(token);
                    var tokenId = jwtToken.Id ?? token;
                    _blacklist.Add(tokenId);
                    _logger.LogInformation("Token added to blacklist: {TokenId}", tokenId);
                }
                else
                {
                    _blacklist.Add(token);
                    _logger.LogInformation("Raw token added to blacklist");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error adding token to blacklist");
            }

            await Task.CompletedTask; // Production: async operation completed
        }

        public async Task RemoveFromBlacklistAsync(string token)
        {
            _logger.LogInformation("Removing token from blacklist");

            try
            {
                var handler = new JwtSecurityTokenHandler();
                if (handler.CanReadToken(token))
                {
                    var jwtToken = handler.ReadJwtToken(token);
                    var tokenId = jwtToken.Id ?? token;
                    _blacklist.Remove(tokenId);
                    _logger.LogInformation("Token removed from blacklist: {TokenId}", tokenId);
                }
                else
                {
                    _blacklist.Remove(token);
                    _logger.LogInformation("Raw token removed from blacklist");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error removing token from blacklist");
            }

            await Task.CompletedTask; // Production: async operation completed
        }
    }
}
