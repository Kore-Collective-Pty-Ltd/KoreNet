using System;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Protocols;
using Microsoft.IdentityModel.Protocols.OpenIdConnect;
using Microsoft.IdentityModel.Tokens;

namespace KoreNet.Common.Security.Jwt
{
    public sealed class JwksValidationOptions
    {
        public string Authority { get; set; } = string.Empty;
        public string Audience { get; set; } = "KoreNet";
        public string? MetadataAddress { get; set; }
        public int ClockSkewSeconds { get; set; } = 60;
    }

    public interface ITokenValidator
    {
        Task<(bool IsValid, ClaimsPrincipal? Principal, string? Error)> ValidateAsync(string bearerToken, CancellationToken ct = default);
    }

    public sealed class JwksTokenValidator : ITokenValidator, IDisposable
    {
        private readonly ILogger<JwksTokenValidator> _logger;
        private readonly JwksValidationOptions _opts;
        private readonly JwtSecurityTokenHandler _handler = new();
        private readonly IConfigurationManager<OpenIdConnectConfiguration> _configManager;

        public JwksTokenValidator(IOptions<JwksValidationOptions> options, ILogger<JwksTokenValidator> logger)
        {
            _logger = logger;
            _opts = options.Value;

            string metadataAddress = !string.IsNullOrWhiteSpace(_opts.MetadataAddress)
                ? _opts.MetadataAddress!
                : $"{_opts.Authority.TrimEnd('/')}/.well-known/openid-configuration";

            var retriever = new HttpDocumentRetriever { RequireHttps = _opts.Authority.StartsWith("https", StringComparison.OrdinalIgnoreCase) };
            _configManager = new ConfigurationManager<OpenIdConnectConfiguration>(metadataAddress, new OpenIdConnectConfigurationRetriever(), retriever);
        }

        public async Task<(bool IsValid, ClaimsPrincipal? Principal, string? Error)> ValidateAsync(string bearerToken, CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(bearerToken)) return (false, null, "empty token");
                var config = await _configManager.GetConfigurationAsync(ct);

                var parameters = new TokenValidationParameters
                {
                    ValidateAudience = true,
                    ValidAudience = _opts.Audience,
                    ValidateIssuer = true,
                    ValidIssuer = _opts.Authority,
                    ValidateIssuerSigningKey = true,
                    IssuerSigningKeys = config.SigningKeys,
                    ValidateLifetime = true,
                    ClockSkew = TimeSpan.FromSeconds(_opts.ClockSkewSeconds)
                };

                var principal = _handler.ValidateToken(bearerToken, parameters, out _);
                return (true, principal, null);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "JWT validation failed");
                return (false, null, ex.Message);
            }
        }

        public void Dispose() { }
    }
}
