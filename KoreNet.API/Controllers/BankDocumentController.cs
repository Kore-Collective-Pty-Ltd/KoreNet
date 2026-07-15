using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/bank-documents")]
    [Authorize]
    public class BankDocumentController : ControllerBase
    {
        private readonly IBankDocumentManagementService _svc;
        private readonly ILogger<BankDocumentController> _logger;

        public BankDocumentController(
            IBankDocumentManagementService svc,
            ILogger<BankDocumentController> logger)
        {
            _svc    = svc;
            _logger = logger;
        }

        /// <summary>List all bank document sites in SharePoint.</summary>
        [HttpGet("banks")]
        public IActionResult ListBanks() =>
            Ok(new { success = true, banks = _svc.ListBanks() });

        /// <summary>Get the SharePoint URL for a specific bank.</summary>
        [HttpGet("banks/{bankKey}/url")]
        public IActionResult GetBankUrl(string bankKey)
        {
            var url = _svc.GetBankSpUrl(bankKey: bankKey);
            if (url == null)
                return NotFound(new { success = false, error = $"Bank '{bankKey}' not found in document manifest" });
            return Ok(new { success = true, bankKey, spUrl = url });
        }

        /// <summary>Upload a document to a bank's SharePoint folder.</summary>
        [HttpPost("banks/{bankKey}/upload")]
        [Consumes("application/octet-stream", "application/pdf")]
        public async Task<IActionResult> UploadForBank(
            string bankKey,
            [FromQuery] string docType,
            [FromQuery] string filename,
            [FromQuery] string? bankSwift = null,
            [FromQuery] string? correlationId = null,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(docType) || string.IsNullOrWhiteSpace(filename))
                return BadRequest(new { success = false, error = "docType and filename are required" });

            using var ms = new System.IO.MemoryStream();
            await Request.Body.CopyToAsync(ms, ct);
            var bytes = ms.ToArray();

            if (bytes.Length == 0)
                return BadRequest(new { success = false, error = "Empty body" });

            var result = await _svc.UploadForBankAsync(
                bytes, filename, docType,
                bankKey: bankKey, bankSwift: bankSwift,
                correlationId: correlationId, ct: ct);

            _logger.LogInformation(
                "{{\"event\":\"BankDocUpload\",\"bankKey\":\"{BankKey}\",\"docType\":\"{DocType}\"," +
                "\"file\":\"{File}\",\"spUrl\":\"{SpUrl}\",\"correlationId\":\"{Cid}\"}}",
                bankKey, docType, filename, result.SpUrl, result.CorrelationId);

            return Ok(new {
                success  = result.Success,
                spUrl    = result.SpUrl,
                spFolder = result.Folder,
                filename = result.Filename,
                bytes    = result.Bytes,
                correlationId = result.CorrelationId,
                uploadedAt    = result.UploadedAt,
            });
        }
    }
}
