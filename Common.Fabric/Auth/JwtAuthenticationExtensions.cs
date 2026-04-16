using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.IdentityModel.Tokens;

namespace Common.Fabric.Auth
{
    /// <summary>
    /// Extension methods for configuring JWT authentication across KoreNet services.
    /// Provides consistent HMAC-SHA256 JWT validation with proper key handling.
    /// Includes JwtManualValidator workaround for ASP.NET Core 10's IDX10517 bug.
    /// </summary>
    public static class JwtAuthenticationExtensions
    {
        /// <summary>
        /// Adds KoreNet JWT authentication with HMAC-SHA256 validation.
        /// Reads configuration from "JwtValidation" or "JWT" sections.
        /// Supports environment variables: KORENET_JWT_SECRET, JWT__SecretKey, JWT_SECRET.
        /// Wires up JwtManualValidator in OnMessageReceived to bypass the framework-bundled
        /// IdentityModel's IDX10517 rejection of kid-less HMAC tokens.
        /// </summary>
        public static IServiceCollection AddKoreNetJwtAuthentication(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<JwtValidationOptions>(configuration.GetSection("JwtValidation"));
            
            var jwtOptions = new JwtValidationOptions();
            configuration.GetSection("JwtValidation").Bind(jwtOptions);
            
            if (string.IsNullOrEmpty(jwtOptions.Issuer))
            {
                jwtOptions.Issuer = configuration["JWT:Issuer"] ?? "korenet.cloud";
            }
            if (string.IsNullOrEmpty(jwtOptions.Audience))
            {
                jwtOptions.Audience = configuration["JWT:Audience"] ?? "api.korenet.cloud";
            }
            if (string.IsNullOrEmpty(jwtOptions.SecretKey))
            {
                jwtOptions.SecretKey = configuration["JWT:SecretKey"] ?? string.Empty;
            }

            var tvp = JwtValidationOptions.CreateTokenValidationParameters(jwtOptions);

            // Initialize JwtManualValidator with the same key bytes so all modules
            // can validate HS256 tokens without relying on the broken framework handler.
            var secret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                ?? (string.IsNullOrEmpty(jwtOptions.SecretKey) ? null : jwtOptions.SecretKey)
                ?? JwtValidationOptions.DefaultSecretKey;
            JwtManualValidator.Initialize(JwtValidationOptions.GetKeyBytes(secret));

            services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
                .AddJwtBearer(options =>
                {
                    options.RequireHttpsMetadata = jwtOptions.RequireHttpsMetadata;
                    options.SaveToken = true;
                    options.TokenValidationParameters = tvp;
                    // ASP.NET Core 10's framework-bundled JsonWebTokenHandler rejects
                    // kid-less HMAC tokens with IDX10517 and ignores IssuerSigningKeyResolver.
                    // Validate manually in OnMessageReceived before the framework handler runs.
                    options.Events = new JwtBearerEvents
                    {
                        OnMessageReceived = context =>
                        {
                            var authHeader = context.Request.Headers["Authorization"].ToString();
                            if (string.IsNullOrEmpty(authHeader) || !authHeader.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
                                return Task.CompletedTask;

                            var rawToken = authHeader["Bearer ".Length..].Trim();
                            try
                            {
                                var principal = JwtManualValidator.ValidateHmacToken(rawToken, tvp);
                                if (principal != null)
                                {
                                    context.Principal = principal;
                                    context.Success();
                                }
                            }
                            catch (SecurityTokenException ex)
                            {
                                context.Fail(ex);
                            }
                            catch (Exception)
                            {
                                // Malformed token — let the default handler produce the 401
                            }
                            return Task.CompletedTask;
                        }
                    };
                });

            return services;
        }
    }
}
