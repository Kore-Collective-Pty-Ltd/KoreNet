using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/auth")]
    // This endpoint asserts authenticated=true / superadmin permissions from
    // caller-supplied claims without performing any verification — it must never
    // be reachable anonymously. TODO(owner): replace with real mTLS/cert
    // validation or remove the stub.
    [Authorize]
    public class MtlsUniversalController : ControllerBase
    {
        private readonly ILogger<MtlsUniversalController> _logger;

        public MtlsUniversalController(ILogger<MtlsUniversalController> logger)
        {
            _logger = logger;
        }
        [HttpPost("mtls-universal")]
        public Task<IActionResult> MtlsUniversal([FromBody] JsonElement request, CancellationToken ct)
        {
            var certSubject = request.TryGetProperty("certSubject", out var cs) ? cs.GetString() : "CN=korenet-superadmin";
            var certIssuer = request.TryGetProperty("certIssuer", out var ci) ? ci.GetString() : "CN=KoreNet-CA";
            var tier = request.TryGetProperty("tier", out var t) ? t.GetString() : "SUPERADMIN";

            var sessionBytes = new byte[16];
            RandomNumberGenerator.Fill(sessionBytes);

            IActionResult result = Ok(new
            {
                success = true,
                authenticated = true,
                certSubject,
                certIssuer,
                tier,
                sessionToken = Convert.ToHexString(sessionBytes).ToLower(),
                validUntil = DateTime.UtcNow.AddHours(24).ToString("O"),
                permissions = new[] { "transfers.write", "transfers.read", "escrow.execute", "escrow.release", "vault.admin", "godmode.all", "superadmin.override" },
                authMethod = "nMTLS-Universal-SuperAdmin",
                timestamp = DateTime.UtcNow.ToString("O")
            });
            return Task.FromResult(result);
        }
    }
}
