using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Implements the JSON login contract the KoreNet VIP / universal portal SPA
    /// (frontend/src/components/VIPLogin.tsx) has always called at
    /// <c>POST /api/onboarding/login</c> — an endpoint that, on inspection, was never
    /// actually implemented anywhere (services/onboarding-portal implements a
    /// different, session-cookie/server-rendered auth flow at /auth/login*, not this
    /// JSON contract). This mirrors AuthController's existing email/password
    /// validation and session-JWT minting so the VIP SPA's password login starts
    /// working, and pairs with the M365 endpoints in AuthController.M365.cs.
    /// </summary>
    public partial class AuthController
    {
        /// <summary>Absolute route (bypasses the api/[controller] prefix) to match the
        /// exact path the VIP SPA has always called.</summary>
        [HttpPost("/api/onboarding/login")]
        [AllowAnonymous]
        public async Task<IActionResult> OnboardingLogin([FromBody] LoginRequest request)
        {
            try
            {
                if (string.IsNullOrEmpty(request?.Email) || string.IsNullOrEmpty(request?.Password))
                    return BadRequest(new { error = "Email and password are required" });

                var isValid = await ValidateCredentialsAsync(request.Email, request.Password);
                if (!isValid)
                {
                    _logger.LogWarning("VIP onboarding login failed for {Email}", request.Email);
                    await SafeAuditAsync("LOGIN_ONBOARDING_FAILED", new { email = request.Email });
                    return Unauthorized(new { error = "Invalid email or password" });
                }

                var userId = $"VIP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var token = GenerateSessionToken(userId, request.Email);
                var username = request.Email.Contains('@') ? request.Email[..request.Email.IndexOf('@')] : request.Email;

                await SafeAuditAsync("LOGIN_ONBOARDING_SUCCESS", new { email = request.Email, userId });
                _logger.LogInformation("VIP onboarding login succeeded for {Email}", request.Email);

                return Ok(new
                {
                    success = true,
                    email = request.Email,
                    username,
                    token,
                    permissions = Array.Empty<string>()
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during VIP onboarding login for {Email}", request?.Email);
                throw;
            }
        }
    }
}
