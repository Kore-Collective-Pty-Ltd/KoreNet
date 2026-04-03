using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/kyc-reference")]
    [Authorize]
    public class KycReferenceController : ControllerBase
    {
        private readonly ILogger<KycReferenceController> _logger;
        private readonly IKycReferenceService _kycReferenceService;

        public KycReferenceController(
            ILogger<KycReferenceController> logger,
            IKycReferenceService kycReferenceService)
        {
            _logger = logger;
            _kycReferenceService = kycReferenceService;
        }

        /// <summary>
        /// Returns the list of institutions for which a KYC reference pack can be generated,
        /// together with their verified account reference identifiers.
        /// </summary>
        [HttpGet("institutions")]
        public async Task<IActionResult> GetInstitutions(CancellationToken ct)
        {
            try
            {
                var result = await _kycReferenceService.GetSupportedInstitutionsAsync(ct);
                return Ok(new
                {
                    success = true,
                    institutions = result,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve supported KYC reference institutions");
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        /// <summary>
        /// Generates a KYC bank account reference pack for the specified institution.
        /// The pack is authored by Kore Collective Pty Ltd and contains account reference
        /// identifiers for independent verification by the receiving institution.
        /// </summary>
        [HttpPost("generate")]
        public async Task<IActionResult> Generate(
            [FromBody] KycReferenceGenerateRequest request,
            CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request?.Institution))
                return BadRequest(new { success = false, error = "Institution is required." });

            try
            {
                var result = await _kycReferenceService.GeneratePackAsync(request.Institution, ct);
                return Ok(new
                {
                    success = true,
                    documentId = result.DocumentId,
                    institution = result.Institution,
                    status = result.Status,
                    generatedAt = result.GeneratedAt,
                    downloadRef = result.DownloadRef
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KYC reference pack generation failed for institution {Institution}",
                    request?.Institution);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        /// <summary>
        /// Returns the status of a previously generated KYC reference pack by document ID.
        /// </summary>
        [HttpGet("status/{documentId}")]
        public async Task<IActionResult> GetStatus(string documentId, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(documentId))
                return BadRequest(new { success = false, error = "documentId is required." });

            try
            {
                var result = await _kycReferenceService.GetPackStatusAsync(documentId, ct);
                if (result == null)
                    return NotFound(new { success = false, error = "Document not found." });

                return Ok(new
                {
                    success = true,
                    documentId = result.DocumentId,
                    institution = result.Institution,
                    status = result.Status,
                    generatedAt = result.GeneratedAt,
                    downloadRef = result.DownloadRef
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve KYC reference pack status for {DocumentId}",
                    documentId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class KycReferenceGenerateRequest
    {
        /// <summary>
        /// Institution key — e.g. "WellsFargo" or "FidelityInstitutional".
        /// </summary>
        public string Institution { get; set; }
    }

    public class KycReferencePackResult
    {
        public string DocumentId { get; set; }
        public string Institution { get; set; }
        public string Status { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string DownloadRef { get; set; }
    }

    public interface IKycReferenceService
    {
        Task<object> GetSupportedInstitutionsAsync(CancellationToken ct);
        Task<KycReferencePackResult> GeneratePackAsync(string institution, CancellationToken ct);
        Task<KycReferencePackResult> GetPackStatusAsync(string documentId, CancellationToken ct);
    }
}
