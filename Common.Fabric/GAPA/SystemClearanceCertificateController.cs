using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// System Clearance Certificate (SCC) and System Invalidation Record (SIR) API Controller
    /// Provides read-only endpoints for certificate retrieval, verification, and export.
    /// No update/delete endpoints are permitted - SCC and SIR are immutable.
    /// Version: 7.7.77.7.7
    /// </summary>
    [ApiController]
    [Authorize]
    [Produces("application/json")]
    public class SystemClearanceCertificateController : ControllerBase
    {
        private readonly ILogger<SystemClearanceCertificateController> _logger;
        private readonly ISystemClearanceCertificateService _sccService;
        private readonly ISystemInvalidationRecordService _sirService;

        public SystemClearanceCertificateController(
            ILogger<SystemClearanceCertificateController> logger,
            ISystemClearanceCertificateService sccService,
            ISystemInvalidationRecordService sirService)
        {
            _logger = logger;
            _sccService = sccService;
            _sirService = sirService;
        }

        #region SCC Endpoints

        /// <summary>
        /// Get System Clearance Certificate by certificate ID
        /// </summary>
        /// <param name="certificateId">The certificate identifier (SCC-GAPA-{base32hash})</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>System Clearance Certificate</returns>
        [HttpGet("api/certificates/system/{certificateId}")]
        [ProducesResponseType(typeof(SccResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetCertificate(
            [FromRoute] string certificateId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SCC-GET");
            _logger.LogInformation("GET /api/certificates/system/{CertificateId}, TraceId: {TraceId}",
                SanitizeForLog(certificateId), traceId);

            try
            {
                var certificate = await _sccService.GetCertificateAsync(certificateId, ct);

                if (certificate == null)
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = $"Certificate not found: {certificateId}",
                        TraceId = traceId
                    });
                }

                return Ok(MapToResponse(certificate, traceId));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting certificate {CertificateId}", SanitizeForLog(certificateId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Get System Clearance Certificate by global operation ID
        /// </summary>
        /// <param name="globalOperationId">The global operation identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>System Clearance Certificate</returns>
        [HttpGet("api/certificates/system/by-operation/{globalOperationId}")]
        [ProducesResponseType(typeof(SccResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetCertificateByOperation(
            [FromRoute] string globalOperationId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SCC-BYOP");
            _logger.LogInformation("GET /api/certificates/system/by-operation/{GlobalOperationId}, TraceId: {TraceId}",
                SanitizeForLog(globalOperationId), traceId);

            try
            {
                var certificate = await _sccService.GetCertificateByOperationAsync(globalOperationId, ct);

                if (certificate == null)
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = $"Certificate not found for operation: {globalOperationId}",
                        TraceId = traceId
                    });
                }

                return Ok(MapToResponse(certificate, traceId));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting certificate for operation {GlobalOperationId}", SanitizeForLog(globalOperationId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Verify System Clearance Certificate integrity and signatures
        /// </summary>
        /// <param name="certificateId">The certificate identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Verification result</returns>
        [HttpGet("api/certificates/system/{certificateId}/verify")]
        [ProducesResponseType(typeof(SccVerificationResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> VerifyCertificate(
            [FromRoute] string certificateId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SCC-VFY");
            _logger.LogInformation("GET /api/certificates/system/{CertificateId}/verify, TraceId: {TraceId}",
                SanitizeForLog(certificateId), traceId);

            try
            {
                var result = await _sccService.VerifyCertificateAsync(certificateId, ct);

                if (string.IsNullOrEmpty(result.CertificateId) && !string.IsNullOrEmpty(result.ErrorMessage))
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = result.ErrorMessage,
                        TraceId = traceId
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying certificate {CertificateId}", SanitizeForLog(certificateId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Export certificate as W3C Verifiable Credential (VC) JSON
        /// </summary>
        /// <param name="certificateId">The certificate identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>W3C VC JSON</returns>
        [HttpGet("api/certificates/system/{certificateId}.vc.json")]
        [Produces("application/vc+ld+json")]
        [ProducesResponseType(typeof(object), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> ExportAsW3cVc(
            [FromRoute] string certificateId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SCC-VC");
            _logger.LogInformation("GET /api/certificates/system/{CertificateId}.vc.json, TraceId: {TraceId}",
                SanitizeForLog(certificateId), traceId);

            try
            {
                var vcJson = await _sccService.ExportAsW3cVcAsync(certificateId, ct);
                return Content(vcJson, "application/vc+ld+json");
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new ErrorResponse
                {
                    Error = "NOT_FOUND",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error exporting certificate {CertificateId} as W3C VC", SanitizeForLog(certificateId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Export certificate as JWS (JSON Web Signature) detached format
        /// </summary>
        /// <param name="certificateId">The certificate identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>JWS detached signature</returns>
        [HttpGet("api/certificates/system/{certificateId}.jws")]
        [Produces("application/jose")]
        [ProducesResponseType(typeof(string), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> ExportAsJws(
            [FromRoute] string certificateId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SCC-JWS");
            _logger.LogInformation("GET /api/certificates/system/{CertificateId}.jws, TraceId: {TraceId}",
                SanitizeForLog(certificateId), traceId);

            try
            {
                var jws = await _sccService.ExportAsJwsAsync(certificateId, ct);
                return Content(jws, "application/jose");
            }
            catch (InvalidOperationException ex)
            {
                return NotFound(new ErrorResponse
                {
                    Error = "NOT_FOUND",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error exporting certificate {CertificateId} as JWS", SanitizeForLog(certificateId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Get chain anchor information for certificate
        /// </summary>
        /// <param name="certificateId">The certificate identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Chain anchor details</returns>
        [HttpGet("api/certificates/system/{certificateId}/anchor")]
        [ProducesResponseType(typeof(ChainAnchorResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetChainAnchor(
            [FromRoute] string certificateId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SCC-ANC");
            _logger.LogInformation("GET /api/certificates/system/{CertificateId}/anchor, TraceId: {TraceId}",
                SanitizeForLog(certificateId), traceId);

            try
            {
                var anchor = await _sccService.GetChainAnchorAsync(certificateId, ct);

                if (anchor == null)
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = $"Chain anchor not found for certificate: {certificateId}",
                        TraceId = traceId
                    });
                }

                return Ok(anchor);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting chain anchor for certificate {CertificateId}", SanitizeForLog(certificateId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        #endregion

        #region SIR Endpoints

        /// <summary>
        /// Get System Invalidation Records by certificate ID
        /// </summary>
        /// <param name="certificateId">The certificate identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>List of invalidation records</returns>
        [HttpGet("api/invalidations/by-certificate/{certificateId}")]
        [ProducesResponseType(typeof(SirListResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetInvalidationsByCertificate(
            [FromRoute] string certificateId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SIR-LIST");
            _logger.LogInformation("GET /api/invalidations/by-certificate/{CertificateId}, TraceId: {TraceId}",
                SanitizeForLog(certificateId), traceId);

            try
            {
                var invalidations = await _sirService.GetInvalidationsByCertificateAsync(certificateId, ct);

                var response = new SirListResponse
                {
                    CertificateId = certificateId,
                    Invalidations = new List<SirResponse>(),
                    Count = invalidations.Count,
                    TraceId = traceId
                };

                foreach (var inv in invalidations)
                {
                    response.Invalidations.Add(MapToSirResponse(inv));
                }

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting invalidations for certificate {CertificateId}", SanitizeForLog(certificateId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Get System Invalidation Record by invalidation ID
        /// </summary>
        /// <param name="invalidationId">The invalidation record identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Invalidation record</returns>
        [HttpGet("api/invalidations/{invalidationId}")]
        [ProducesResponseType(typeof(SirResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetInvalidation(
            [FromRoute] string invalidationId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SIR-GET");
            _logger.LogInformation("GET /api/invalidations/{InvalidationId}, TraceId: {TraceId}",
                SanitizeForLog(invalidationId), traceId);

            try
            {
                var invalidation = await _sirService.GetInvalidationAsync(invalidationId, ct);

                if (invalidation == null)
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = $"Invalidation record not found: {invalidationId}",
                        TraceId = traceId
                    });
                }

                return Ok(MapToSirResponse(invalidation));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting invalidation {InvalidationId}", SanitizeForLog(invalidationId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Verify System Invalidation Record integrity and signatures
        /// </summary>
        /// <param name="invalidationId">The invalidation record identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Verification result</returns>
        [HttpGet("api/invalidations/{invalidationId}/verify")]
        [ProducesResponseType(typeof(SirVerificationResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> VerifyInvalidation(
            [FromRoute] string invalidationId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SIR-VFY");
            _logger.LogInformation("GET /api/invalidations/{InvalidationId}/verify, TraceId: {TraceId}",
                SanitizeForLog(invalidationId), traceId);

            try
            {
                var result = await _sirService.VerifyInvalidationAsync(invalidationId, ct);

                if (string.IsNullOrEmpty(result.InvalidationId) && !string.IsNullOrEmpty(result.ErrorMessage))
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = result.ErrorMessage,
                        TraceId = traceId
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying invalidation {InvalidationId}", SanitizeForLog(invalidationId));
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        #endregion

        #region Helper Methods

        private SccResponse MapToResponse(SystemClearanceCertificateEntity cert, string traceId)
        {
            return new SccResponse
            {
                CertificateId = cert.CertificateId,
                GlobalOperationId = cert.GlobalOperationId,
                LedgerId = cert.LedgerId,
                AccountId = cert.AccountId,
                VaultId = cert.VaultId,
                KoreId = cert.KoreId,
                Uetr = cert.Uetr,
                Currency = cert.Currency,
                Region = cert.Region,
                Correspondent = cert.Correspondent,
                TerminalState = new TerminalStateResponse
                {
                    Governance = cert.GovernanceStatus,
                    Attribution = cert.AttributionStatus,
                    Posting = cert.PostingStatus,
                    Acknowledgement = cert.AcknowledgementStatus,
                    FundStateVisible = cert.FundStateVisible,
                    FundStateAvailable = cert.FundStateAvailable,
                    FundStateSpendable = cert.FundStateSpendable,
                    UtilisationCap = cert.UtilisationCap,
                    ComplianceHold = cert.ComplianceHold,
                    CreditAuthority = cert.CreditAuthority
                },
                EvidenceHashes = new EvidenceHashesResponse
                {
                    EvidencePackHash = cert.EvidencePackHash,
                    LedgerSnapshotHash = cert.LedgerSnapshotHash,
                    OpsAckHash = cert.OpsAckHash
                },
                FinalConfirmationHash = cert.FinalConfirmationHash,
                Signatures = new SignaturesResponse
                {
                    SystemSignature = cert.SystemSignature,
                    LickSignature = cert.LickSignature,
                    SentinelSignature = cert.SentinelSignature
                },
                Sealed = cert.Sealed,
                SealedAt = cert.SealedAt,
                SealMethod = cert.SealMethod,
                Anchor = cert.AnchorEnabled ? new AnchorResponse
                {
                    Enabled = true,
                    TxId = cert.AnchorTxId,
                    BlockRef = cert.AnchorBlockRef,
                    Network = cert.AnchorNetwork,
                    Timestamp = cert.AnchorTimestamp
                } : null,
                Invalidated = cert.Invalidated,
                InvalidationRecordId = cert.InvalidationRecordId,
                IssuedAt = cert.IssuedAt,
                TraceId = traceId
            };
        }

        private SirResponse MapToSirResponse(SystemInvalidationRecordEntity inv)
        {
            return new SirResponse
            {
                InvalidationId = inv.InvalidationId,
                CertificateId = inv.CertificateId,
                GlobalOperationId = inv.GlobalOperationId,
                OriginalConfirmationHash = inv.OriginalConfirmationHash,
                ReasonCode = inv.ReasonCode,
                ReasonDescription = inv.ReasonDescription,
                RegressionDetails = inv.RegressionDetails,
                AffectedField = inv.AffectedField,
                PreviousValue = inv.PreviousValue,
                CurrentValue = inv.CurrentValue,
                InvalidationHash = inv.InvalidationHash,
                Signatures = new SignaturesResponse
                {
                    SystemSignature = inv.SystemSignature,
                    LickSignature = inv.LickSignature,
                    SentinelSignature = inv.SentinelSignature
                },
                Severity = inv.Severity,
                RegressionFrozen = inv.RegressionFrozen,
                SentinelAlerted = inv.SentinelAlerted,
                RequiresHumanOverride = inv.RequiresHumanOverride,
                DetectedAt = inv.DetectedAt,
                CreatedAt = inv.CreatedAt
            };
        }

        private string GenerateTraceId(string prefix)
        {
            return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        }

        /// <summary>
        /// Sanitizes user input for safe logging by removing control characters and limiting length.
        /// Prevents log injection attacks by stripping CR/LF and other control characters.
        /// </summary>
        /// <param name="input">The user-provided input to sanitize</param>
        /// <param name="maxLength">Maximum allowed length (default 128)</param>
        /// <returns>Sanitized string safe for logging</returns>
        private static string SanitizeForLog(string? input, int maxLength = 128)
        {
            if (string.IsNullOrEmpty(input))
                return "[empty]";

            // Remove control characters (CR, LF, tab, etc.) that could be used for log injection
            var sanitized = new System.Text.StringBuilder(Math.Min(input.Length, maxLength));
            foreach (var c in input)
            {
                if (char.IsControl(c))
                    continue; // Skip control characters
                if (sanitized.Length >= maxLength)
                    break;
                sanitized.Append(c);
            }

            var result = sanitized.ToString();
            if (input.Length > maxLength)
                result += "...";

            return result;
        }

        #endregion
    }

    #region Response DTOs

    public class SccResponse
    {
        public string CertificateId { get; set; } = string.Empty;
        public string GlobalOperationId { get; set; } = string.Empty;
        public string LedgerId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Currency { get; set; }
        public string? Region { get; set; }
        public string? Correspondent { get; set; }
        public TerminalStateResponse TerminalState { get; set; } = new();
        public EvidenceHashesResponse EvidenceHashes { get; set; } = new();
        public string FinalConfirmationHash { get; set; } = string.Empty;
        public SignaturesResponse Signatures { get; set; } = new();
        public bool Sealed { get; set; }
        public DateTime SealedAt { get; set; }
        public string SealMethod { get; set; } = string.Empty;
        public AnchorResponse? Anchor { get; set; }
        public bool Invalidated { get; set; }
        public Guid? InvalidationRecordId { get; set; }
        public DateTime IssuedAt { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class TerminalStateResponse
    {
        public string Governance { get; set; } = string.Empty;
        public string Attribution { get; set; } = string.Empty;
        public string Posting { get; set; } = string.Empty;
        public string Acknowledgement { get; set; } = string.Empty;
        public bool FundStateVisible { get; set; }
        public bool FundStateAvailable { get; set; }
        public bool FundStateSpendable { get; set; }
        public string UtilisationCap { get; set; } = string.Empty;
        public string ComplianceHold { get; set; } = string.Empty;
        public string CreditAuthority { get; set; } = string.Empty;
    }

    public class EvidenceHashesResponse
    {
        public string EvidencePackHash { get; set; } = string.Empty;
        public string LedgerSnapshotHash { get; set; } = string.Empty;
        public string OpsAckHash { get; set; } = string.Empty;
    }

    public class SignaturesResponse
    {
        public string SystemSignature { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string SentinelSignature { get; set; } = string.Empty;
    }

    public class AnchorResponse
    {
        public bool Enabled { get; set; }
        public string? TxId { get; set; }
        public string? BlockRef { get; set; }
        public string? Network { get; set; }
        public DateTime? Timestamp { get; set; }
    }

    public class SirResponse
    {
        public string InvalidationId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public string GlobalOperationId { get; set; } = string.Empty;
        public string OriginalConfirmationHash { get; set; } = string.Empty;
        public string ReasonCode { get; set; } = string.Empty;
        public string ReasonDescription { get; set; } = string.Empty;
        public string? RegressionDetails { get; set; }
        public string? AffectedField { get; set; }
        public string? PreviousValue { get; set; }
        public string? CurrentValue { get; set; }
        public string InvalidationHash { get; set; } = string.Empty;
        public SignaturesResponse Signatures { get; set; } = new();
        public string Severity { get; set; } = string.Empty;
        public bool RegressionFrozen { get; set; }
        public bool SentinelAlerted { get; set; }
        public bool RequiresHumanOverride { get; set; }
        public DateTime DetectedAt { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class SirListResponse
    {
        public string CertificateId { get; set; } = string.Empty;
        public List<SirResponse> Invalidations { get; set; } = new();
        public int Count { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    #endregion
}
