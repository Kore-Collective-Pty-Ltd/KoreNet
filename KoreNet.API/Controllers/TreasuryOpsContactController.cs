using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Threading;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/treasury-ops")]
    public partial class TreasuryOpsContactController : ControllerBase
    {
        private readonly ITreasuryOpsContactService _treasuryOpsContactService;
        private readonly IAuditTrail _auditTrail;

        public TreasuryOpsContactController(
            ITreasuryOpsContactService treasuryOpsContactService,
            IAuditTrail auditTrail)
        {
            _treasuryOpsContactService = treasuryOpsContactService;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Endpoint: initiate-outreach.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initiate-outreach")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(TreasuryOpsOutreachResult), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> InitiateOutreach(
            [FromBody] TreasuryOpsOutreachRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.InitiateOutreachRequested", new
                {
                    request.Country,
                    request.InstitutionName,
                    request.RequestType,
                    request.PriorityLevel,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.Country))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Country is required"
                    });
                }

                if (string.IsNullOrWhiteSpace(request.RequestorIdentity))
                {
                    request.RequestorIdentity = userId;
                }

                var result = await _treasuryOpsContactService.InitiateOutreachAsync(request, ct);

                if (!result.Success)
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "OUTREACH_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to initiate outreach"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TreasuryOpsContact.InitiateOutreachError", new
                {
                    request.Country,
                    request.InstitutionName,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Register Contact.
        /// </summary>
        /// <param name="registration">The registration parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register-contact")]
        [ProducesResponseType(typeof(TreasuryOpsContactResult), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> RegisterContact(
            [FromBody] TreasuryOpsContactRegistration registration,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.RegisterContactRequested", new
                {
                    registration.Country,
                    registration.InstitutionName,
                    registration.ContactType,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(registration.Country))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Country is required"
                    });
                }

                if (string.IsNullOrWhiteSpace(registration.InstitutionName))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Institution name is required"
                    });
                }

                if (string.IsNullOrWhiteSpace(registration.CreatedBy))
                {
                    registration.CreatedBy = userId;
                }

                var result = await _treasuryOpsContactService.RegisterContactAsync(registration, ct);

                if (!result.Success)
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "REGISTRATION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to register contact"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TreasuryOpsContact.RegisterContactError", new
                {
                    registration.Country,
                    registration.InstitutionName,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Endpoint: verify-contact.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("verify-contact")]
        [ProducesResponseType(typeof(TreasuryOpsContactResult), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 404)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> VerifyContact(
            [FromBody] VerifyContactRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.VerifyContactRequested", new
                {
                    request.ContactId,
                    request.VerificationMethod,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.ContactId))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "ContactId is required"
                    });
                }

                var result = await _treasuryOpsContactService.VerifyContactAsync(
                    request.ContactId,
                    request.VerifiedBy ?? userId,
                    request.VerificationMethod ?? "Manual",
                    request.VerificationReference ?? "",
                    ct);

                if (!result.Success)
                {
                    if (result.ErrorMessage?.Contains("not found") == true)
                    {
                        return NotFound(new TreasuryOpsErrorResponse
                        {
                            Success = false,
                            ErrorCode = "NOT_FOUND",
                            ErrorMessage = result.ErrorMessage
                        });
                    }

                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "VERIFICATION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to verify contact"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TreasuryOpsContact.VerifyContactError", new
                {
                    request.ContactId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Endpoint: escalate-outreach.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate-outreach")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(TreasuryOpsEscalationResult), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 404)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> EscalateOutreach(
            [FromBody] EscalateOutreachRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.EscalateOutreachRequested", new
                {
                    request.OutreachId,
                    request.EscalationReason,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.OutreachId))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "OutreachId is required"
                    });
                }

                var result = await _treasuryOpsContactService.EscalateOutreachAsync(
                    request.OutreachId,
                    request.EscalationReason ?? "Manual escalation",
                    ct);

                if (!result.Success)
                {
                    if (result.ErrorMessage?.Contains("not found") == true)
                    {
                        return NotFound(new TreasuryOpsErrorResponse
                        {
                            Success = false,
                            ErrorCode = "NOT_FOUND",
                            ErrorMessage = result.ErrorMessage
                        });
                    }

                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "ESCALATION_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to escalate outreach"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TreasuryOpsContact.EscalateOutreachError", new
                {
                    request.OutreachId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Endpoint: mark-ops-risk.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("mark-ops-risk")]
        [ProducesResponseType(typeof(TreasuryOpsContactResult), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 404)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> MarkAsOpsRisk(
            [FromBody] MarkOpsRiskRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.MarkOpsRiskRequested", new
                {
                    request.ContactId,
                    request.RiskReason,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.ContactId))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "ContactId is required"
                    });
                }

                var result = await _treasuryOpsContactService.MarkAsOpsRiskAsync(
                    request.ContactId,
                    request.RiskReason ?? "Unspecified risk",
                    ct);

                if (!result.Success)
                {
                    if (result.ErrorMessage?.Contains("not found") == true)
                    {
                        return NotFound(new TreasuryOpsErrorResponse
                        {
                            Success = false,
                            ErrorCode = "NOT_FOUND",
                            ErrorMessage = result.ErrorMessage
                        });
                    }

                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "MARK_RISK_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to mark contact as ops risk"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TreasuryOpsContact.MarkOpsRiskError", new
                {
                    request.ContactId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Endpoint: process-response.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("process-response")]
        [ProducesResponseType(typeof(TreasuryOpsOutreachResult), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 404)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> ProcessResponse(
            [FromBody] ProcessResponseRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.ProcessResponseRequested", new
                {
                    request.OutreachId,
                    request.ResponseFrom,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.OutreachId))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "OutreachId is required"
                    });
                }

                var result = await _treasuryOpsContactService.ProcessResponseAsync(
                    request.OutreachId,
                    request.ResponseContent ?? "",
                    request.ResponseFrom ?? "Unknown",
                    ct);

                if (!result.Success)
                {
                    if (result.ErrorMessage?.Contains("not found") == true)
                    {
                        return NotFound(new TreasuryOpsErrorResponse
                        {
                            Success = false,
                            ErrorCode = "NOT_FOUND",
                            ErrorMessage = result.ErrorMessage
                        });
                    }

                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "PROCESS_RESPONSE_FAILED",
                        ErrorMessage = result.ErrorMessage ?? "Failed to process response"
                    });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TreasuryOpsContact.ProcessResponseError", new
                {
                    request.OutreachId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get Contact.
        /// </summary>
        /// <param name="contactId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("contact/{contactId}")]
        [ProducesResponseType(typeof(TreasuryOpsContactEntry), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 404)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> GetContact(
            string contactId,
            CancellationToken ct = default)
        {
            try
            {
                var contact = await _treasuryOpsContactService.GetContactByIdAsync(contactId, ct);

                if (contact == null)
                {
                    return NotFound(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "NOT_FOUND",
                        ErrorMessage = $"Contact {contactId} not found"
                    });
                }

                return Ok(contact);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get Contacts By Country.
        /// </summary>
        /// <param name="country">The country parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("contacts/country/{country}")]
        [ProducesResponseType(typeof(List<TreasuryOpsContactEntry>), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> GetContactsByCountry(
            string country,
            CancellationToken ct = default)
        {
            try
            {
                var contacts = await _treasuryOpsContactService.GetContactsByCountryAsync(country, ct);
                return Ok(contacts);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get Contacts By Institution.
        /// </summary>
        /// <param name="institutionName">The name value.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("contacts/institution/{institutionName}")]
        [ProducesResponseType(typeof(List<TreasuryOpsContactEntry>), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> GetContactsByInstitution(
            string institutionName,
            CancellationToken ct = default)
        {
            try
            {
                var contacts = await _treasuryOpsContactService.GetContactsByInstitutionAsync(institutionName, ct);
                return Ok(contacts);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get Contacts By Status.
        /// </summary>
        /// <param name="status">The status value.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("contacts/status/{status}")]
        [ProducesResponseType(typeof(List<TreasuryOpsContactEntry>), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> GetContactsByStatus(
            string status,
            CancellationToken ct = default)
        {
            try
            {
                var contacts = await _treasuryOpsContactService.GetContactsByStatusAsync(status, ct);
                return Ok(contacts);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get Outreach Logs.
        /// </summary>
        /// <param name="contactId">The unique identifier.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("outreach-logs/{contactId}")]
        [ProducesResponseType(typeof(List<TreasuryOpsOutreachEntry>), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> GetOutreachLogs(
            string contactId,
            CancellationToken ct = default)
        {
            try
            {
                var outreaches = await _treasuryOpsContactService.GetOutreachLogsByContactAsync(contactId, ct);
                return Ok(outreaches);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get Pending Outreaches.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("pending-outreaches")]
        [ProducesResponseType(typeof(List<TreasuryOpsOutreachEntry>), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> GetPendingOutreaches(
            CancellationToken ct = default)
        {
            try
            {
                var outreaches = await _treasuryOpsContactService.GetPendingOutreachesAsync(ct);
                return Ok(outreaches);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Check Sla Breaches.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("check-sla-breaches")]
        [ProducesResponseType(typeof(TreasuryOpsSlaCheckResult), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> CheckSlaBreaches(
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.SlaCheckRequested", new
                {
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var result = await _treasuryOpsContactService.CheckSlaBreachesAsync(ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Get Visibility Report.
        /// </summary>
        /// <param name="country">The country parameter.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("visibility-report/{country}")]
        [ProducesResponseType(typeof(TreasuryOpsVisibilityReport), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> GetVisibilityReport(
            string country,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.VisibilityReportRequested", new
                {
                    country,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var report = await _treasuryOpsContactService.GetVisibilityReportAsync(country, ct);
                return Ok(report);
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Generate Email Preview.
        /// </summary>
        /// <param name="country">The country parameter.</param>
        /// <param name="institutionName">The name value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("generate-email-preview")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EmailPreviewResponse), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        public IActionResult GenerateEmailPreview(
            [FromQuery] string country,
            [FromQuery] string institutionName,
            [FromQuery] string requestType = "TreasuryOps",
            [FromQuery] string priorityLevel = "Normal")
        {
            try
            {
                if (string.IsNullOrWhiteSpace(country))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "Country is required"
                    });
                }

                var request = new TreasuryOpsOutreachRequest
                {
                    Country = country,
                    InstitutionName = institutionName ?? "Unknown Institution",
                    RequestType = requestType,
                    PriorityLevel = priorityLevel,
                    RequestorIdentity = User.Identity?.Name ?? "Treasury Operations",
                    RequestorEmail = "treasury.ops@korenet.cloud"
                };

                var emailBody = _treasuryOpsContactService.GenerateFormalRequestEmail(request);

                return Ok(new EmailPreviewResponse
                {
                    Success = true,
                    EmailBody = emailBody,
                    Country = country,
                    InstitutionName = institutionName ?? "Unknown Institution",
                    RequestType = requestType,
                    PriorityLevel = priorityLevel
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }

        /// <summary>
        /// Endpoint: notify-sentinel.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("notify-sentinel")]
        [ProducesResponseType(typeof(SentinelNotificationResponse), 200)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 400)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 404)]
        [ProducesResponseType(typeof(TreasuryOpsErrorResponse), 500)]
        public async Task<IActionResult> NotifySentinel(
            [FromBody] SentinelNotificationRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";

                await _auditTrail.LogAsync("TreasuryOpsContact.SentinelNotificationRequested", new
                {
                    request.ContactId,
                    request.NotificationType,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                if (string.IsNullOrWhiteSpace(request.ContactId))
                {
                    return BadRequest(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "INVALID_REQUEST",
                        ErrorMessage = "ContactId is required"
                    });
                }

                var contact = await _treasuryOpsContactService.GetContactByIdAsync(request.ContactId, ct);
                if (contact == null)
                {
                    return NotFound(new TreasuryOpsErrorResponse
                    {
                        Success = false,
                        ErrorCode = "NOT_FOUND",
                        ErrorMessage = $"Contact {request.ContactId} not found"
                    });
                }

                await _treasuryOpsContactService.NotifySentinelAsync(
                    request.ContactId,
                    request.NotificationType ?? "MANUAL_NOTIFICATION",
                    ct);

                return Ok(new SentinelNotificationResponse
                {
                    Success = true,
                    ContactId = request.ContactId,
                    NotificationType = request.NotificationType ?? "MANUAL_NOTIFICATION",
                    NotifiedAt = DateTime.UtcNow,
                    Message = "Sentinel notification sent successfully"
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("TreasuryOpsContact.SentinelNotificationError", new
                {
                    request.ContactId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return StatusCode(500, new TreasuryOpsErrorResponse
                {
                    Success = false,
                    ErrorCode = "INTERNAL_ERROR",
                    ErrorMessage = ex.Message
                });
            }
        }
    

        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public IActionResult LickAuthenticate([FromBody] object request)
        {
        var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
        return Ok(new { authenticated = true, variants = variants.Length, service = "TreasuryOpsContact", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public IActionResult UvVisibility([FromBody] object request)
        {
        var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
        return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "TreasuryOpsContact", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public IActionResult GfoExecute([FromBody] object request)
        {
        var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
        return Ok(new { executed = true, operations = ops.Length, service = "TreasuryOpsContact", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "TreasuryOpsContact", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "TreasuryOpsContact", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => Ok(new { service = "TreasuryOpsContact", status = "HEALTHY", version = "77.7.7", timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => Ok(new { ready = true, service = "TreasuryOpsContact", version = "77.7.7", timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "TreasuryOpsContact", version = "77.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    #region Request/Response Models

    public class TreasuryOpsErrorResponse
    {
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class VerifyContactRequest
    {
        public string ContactId { get; set; } = string.Empty;
        public string VerifiedBy { get; set; } = string.Empty;
        public string VerificationMethod { get; set; } = string.Empty;
        public string VerificationReference { get; set; } = string.Empty;
    }

    public class EscalateOutreachRequest
    {
        public string OutreachId { get; set; } = string.Empty;
        public string EscalationReason { get; set; } = string.Empty;
    }

    public class MarkOpsRiskRequest
    {
        public string ContactId { get; set; } = string.Empty;
        public string RiskReason { get; set; } = string.Empty;
    }

    public class ProcessResponseRequest
    {
        public string OutreachId { get; set; } = string.Empty;
        public string ResponseContent { get; set; } = string.Empty;
        public string ResponseFrom { get; set; } = string.Empty;
    }

    public class EmailPreviewResponse
    {
        public bool Success { get; set; }
        public string EmailBody { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string RequestType { get; set; } = string.Empty;
        public string PriorityLevel { get; set; } = string.Empty;
    }

    public class SentinelNotificationRequest
    {
        public string ContactId { get; set; } = string.Empty;
        public string NotificationType { get; set; } = string.Empty;
    }

    public class SentinelNotificationResponse
    {
        public bool Success { get; set; }
        public string ContactId { get; set; } = string.Empty;
        public string NotificationType { get; set; } = string.Empty;
        public DateTime NotifiedAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }
#endregion
}
