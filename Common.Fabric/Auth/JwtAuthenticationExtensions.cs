using System;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric.Auth
{
    /// <summary>
    /// Extension methods for configuring JWT authentication across KoreNet services.
    /// Provides consistent HMAC-SHA256 JWT validation with proper key handling.
    /// </summary>
    public static class JwtAuthenticationExtensions
    {
        /// <summary>
        /// Adds KoreNet JWT authentication with HMAC-SHA256 validation.
        /// Reads configuration from "JwtValidation" or "JWT" sections.
        /// Supports environment variables: KORENET_JWT_SECRET, JWT__SecretKey, JWT_SECRET.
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

            services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
                .AddJwtBearer(options =>
                {
                    options.RequireHttpsMetadata = jwtOptions.RequireHttpsMetadata;
                    options.SaveToken = true;
                    options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOptions);
                });

            return services;
        }
    }
}
