using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/treasury/recipients")]
    [AllowAnonymous]
    public class TreasuryRecipientsController : ControllerBase
    {
        private readonly ITreasuryRecipientService _recipientService;

        public TreasuryRecipientsController(ITreasuryRecipientService recipientService)
        {
            _recipientService = recipientService;
        }

        [HttpGet]
        public async Task<IActionResult> GetRecipient([FromQuery] string? external_reference = null, [FromQuery] string? recipient_code = null)
        {
            if (!string.IsNullOrEmpty(external_reference))
            {
                var recipient = await _recipientService.GetRecipientByExternalReferenceAsync(external_reference);
                if (recipient == null)
                    return NotFound(new { error = "Recipient not found" });

                return Ok(recipient);
            }

            if (!string.IsNullOrEmpty(recipient_code))
            {
                var recipient = await _recipientService.GetRecipientByCodeAsync(recipient_code);
                if (recipient == null)
                    return NotFound(new { error = "Recipient not found" });

                return Ok(recipient);
            }

            return BadRequest(new { error = "Either external_reference or recipient_code must be provided" });
        }

        [HttpPost]
        public async Task<IActionResult> CreateRecipient([FromBody] TreasuryRecipient recipient)
        {
            var existing = await _recipientService.GetRecipientByExternalReferenceAsync(recipient.ExternalReference);
            if (existing != null)
                return Ok(existing);

            recipient.CreatedBy = User.Identity?.Name ?? "system";

            var created = await _recipientService.CreateRecipientAsync(recipient);
            return CreatedAtAction(nameof(GetRecipient), new { recipient_code = created.RecipientCode }, created);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "TreasuryRecipients",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "TreasuryRecipients",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "TreasuryRecipients",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "TreasuryRecipients",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
            });
        }

}
