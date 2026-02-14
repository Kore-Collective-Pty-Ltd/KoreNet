using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/identity")]
    public class TenantIdentityController : ControllerBase
    {
        private readonly ITenantIdentityService _identityService;
        private readonly ILogger<TenantIdentityController> _logger;

        public TenantIdentityController(ITenantIdentityService identityService, ILogger<TenantIdentityController> logger)
        {
            _identityService = identityService;
            _logger = logger;
        }

        [HttpPost("credentials")]
        public async Task<IActionResult> IssueCredentials([FromBody] CredentialIssueRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var credential = await _identityService.IssueCredentialsAsync(
                request.TenantId,
                request.AdminEmail,
                request.AdminName,
                request.TokenDuration,
                request.EnableMfa,
                request.EnableDeviceTrust,
                request.IpAllowlist
            );

            return Ok(new CredentialIssueResponse
            {
                Success = true,
                CredentialId = credential.CredentialId,
                MfaEnabled = credential.MfaEnabled,
                DeviceTrustEnabled = credential.DeviceTrustEnabled,
                ExpiresAt = credential.ExpiresAt ?? DateTime.UtcNow.AddDays(7),
                Message = $"Credentials issued for {request.AdminEmail}"
            });
        }

        [HttpGet("credentials/{credentialId}")]
        public async Task<IActionResult> GetCredential(string credentialId)
        {
            var credential = await _identityService.GetCredentialAsync(credentialId);
            if (credential == null) return NotFound(new { message = $"Credential {credentialId} not found" });
            return Ok(credential);
        }

        [HttpGet("credentials/tenant/{tenantId}")]
        public async Task<IActionResult> ListCredentials(string tenantId)
        {
            var credentials = await _identityService.ListCredentialsAsync(tenantId);
            return Ok(new { credentials, totalCount = credentials.Length });
        }

        [HttpPost("credentials/{credentialId}/revoke")]
        public async Task<IActionResult> RevokeCredential(string credentialId)
        {
            await _identityService.RevokeCredentialAsync(credentialId, "admin");
            return Ok(new { success = true, message = "Credential revoked" });
        }

        [HttpGet("credentials/{credentialId}/validate")]
        public async Task<IActionResult> ValidateCredential(string credentialId)
        {
            var valid = await _identityService.ValidateCredentialAsync(credentialId);
            return Ok(new { valid, credentialId });
        }
    }
}
