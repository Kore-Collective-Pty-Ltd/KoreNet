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
    }
}
