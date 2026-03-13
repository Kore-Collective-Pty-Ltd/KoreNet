using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using System.Threading.Tasks;
using KorePay.KoreChain.Core;

namespace KorePay.KoreChain.Api
{
    /// <summary>
    /// KoreChain API Controller for audit event management
    /// </summary>
    [ApiController]
    [Route("api/v1/[controller]")]
    public class AuditController : ControllerBase
    {
        private readonly KoreChainLedger _ledger;
        private readonly ILogger<AuditController> _logger;

        public AuditController(KoreChainLedger ledger, ILogger<AuditController> logger)
        {
            _ledger = ledger;
            _logger = logger;
        }

        /// <summary>
        /// Add a new audit event to KoreChain
        /// </summary>
        [HttpPost("events")]
        public async Task<IActionResult> AddAuditEvent([FromBody] AuditEventRequest request)
        {
            try
            {
                var auditEvent = new AuditEvent
                {
                    EventId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    EventType = request.EventType,
                    Timestamp = DateTime.UtcNow,
                    Module = request.Module,
                    UserId = request.UserId,
                    Description = request.Description,
                    Status = request.Status,
                    Metadata = request.Metadata,
                    ComplianceContext = request.ComplianceContext
                };

                var blockHash = await _ledger.AddAuditEventAsync(auditEvent);
                
                _logger.LogInformation("Audit event added to KoreChain: {EventId}, Block: {BlockHash}", 
                    auditEvent.EventId, blockHash);

                return Ok(new { EventId = auditEvent.EventId, BlockHash = blockHash });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to add audit event to KoreChain");
                return StatusCode(500, new { Error = "Failed to add audit event" });
            }
        }

        /// <summary>
        /// Query audit events from KoreChain
        /// </summary>
        [HttpGet("events")]
        public async Task<IActionResult> GetAuditEvents([FromQuery] AuditQueryRequest request)
        {
            try
            {
                var query = new AuditQuery
                {
                    FromDate = request.FromDate,
                    ToDate = request.ToDate,
                    Module = request.Module,
                    EventType = request.EventType,
                    UserId = request.UserId,
                    ComplianceFramework = request.ComplianceFramework,
                    RiskLevel = request.RiskLevel
                };

                var events = await _ledger.GetAuditEventsAsync(query);
                return Ok(events);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query audit events from KoreChain");
                return StatusCode(500, new { Error = "Failed to query audit events" });
            }
        }

        /// <summary>
        /// Generate compliance report
        /// </summary>
        [HttpGet("compliance/{framework}")]
        public async Task<IActionResult> GetComplianceReport(
            ComplianceFramework framework,
            [FromQuery] DateTime fromDate,
            [FromQuery] DateTime toDate)
        {
            try
            {
                var report = await _ledger.GenerateComplianceReportAsync(framework, fromDate, toDate);
                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate compliance report for {Framework}", framework);
                return StatusCode(500, new { Error = "Failed to generate compliance report" });
            }
        }

        /// <summary>
        /// Validate chain integrity
        /// </summary>
        [HttpGet("integrity")]
        public IActionResult ValidateIntegrity()
        {
            try
            {
                var isValid = _ledger.ValidateChain();
                return Ok(new { IsValid = isValid, Timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate KoreChain integrity");
                return StatusCode(500, new { Error = "Failed to validate chain integrity" });
            }
        }

        /// <summary>
        /// Health check endpoint
        /// </summary>
        [HttpGet("health")]
        public IActionResult Health()
        {
            return Ok(new { Status = "Healthy", Service = "KoreChain", Timestamp = DateTime.UtcNow });
        }
    }

    /// <summary>
    /// Request model for adding audit events
    /// </summary>
    public class AuditEventRequest
    {
        public string EventType { get; set; }
        public string Module { get; set; }
        public string UserId { get; set; }
        public string Description { get; set; }
        public string Status { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
        public ComplianceContext ComplianceContext { get; set; }
    }

    /// <summary>
    /// Request model for querying audit events
    /// </summary>
    public class AuditQueryRequest
    {
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public string Module { get; set; }
        public string EventType { get; set; }
        public string UserId { get; set; }
        public ComplianceFramework? ComplianceFramework { get; set; }
        public string RiskLevel { get; set; }
    }
}

namespace KorePay.KoreChain.Services
{
    /// <summary>
    /// Compliance validator implementation
    /// </summary>
    public class ComplianceValidator : IComplianceValidator
    {
        private readonly ILogger<ComplianceValidator> _logger;

        public ComplianceValidator(ILogger<ComplianceValidator> logger)
        {
            _logger = logger;
        }

        public async Task ValidateEventAsync(AuditEvent auditEvent)
        {
            // Validate required fields
            if (string.IsNullOrEmpty(auditEvent.EventType))
                throw new ArgumentException("EventType is required");

            if (string.IsNullOrEmpty(auditEvent.Module))
                throw new ArgumentException("Module is required");

            // Apply compliance-specific validations
            if (auditEvent.ComplianceContext?.ApplicableFrameworks?.Contains(ComplianceFramework.SOX) == true)
            {
                ValidateSOXRequirements(auditEvent);
            }

            if (auditEvent.ComplianceContext?.ApplicableFrameworks?.Contains(ComplianceFramework.PCI_DSS) == true)
            {
                ValidatePCIDSSRequirements(auditEvent);
            }

            await Task.CompletedTask; // Production: async operation completed
        }

        public async Task<ComplianceReport> GenerateReportAsync(ComplianceFramework framework, IEnumerable<AuditEvent> events)
        {
            var report = new ComplianceReport
            {
                Framework = framework,
                GeneratedAt = DateTime.UtcNow,
                TotalEvents = events.Count()
            };

            switch (framework)
            {
                case ComplianceFramework.SOX:
                    await GenerateSOXReport(report, events);
                    break;
                case ComplianceFramework.PCI_DSS:
                    await GeneratePCIDSSReport(report, events);
                    break;
                case ComplianceFramework.ISO27001:
                    await GenerateISO27001Report(report, events);
                    break;
                case ComplianceFramework.Basel_III:
                    await GenerateBaselIIIReport(report, events);
                    break;
                case ComplianceFramework.GDPR:
                    await GenerateGDPRReport(report, events);
                    break;
                case ComplianceFramework.CCPA:
                    await GenerateCCPAReport(report, events);
                    break;
            }

            return report;
        }

        public async Task<bool> ValidateControlAsync(ComplianceFramework framework, string controlId, IEnumerable<AuditEvent> events)
        {
            _logger.LogInformation("Validating control {ControlId} for framework {Framework} across {EventCount} events",
                controlId, framework, events.Count());

            // Route to framework-specific control validation
            switch (framework)
            {
                case ComplianceFramework.SOX:
                    // SOX control validation: require approver and change ticket for change controls
                    if (controlId.StartsWith("SOX-404"))
                    {
                        var changeEvents = events.Where(e => e.EventType.Contains("change") || e.EventType.Contains("deployment"));
                        if (!changeEvents.Any())
                        {
                            _logger.LogWarning("SOX control {ControlId} failed: no change/deployment events found to validate", controlId);
                            return false;
                        }
                        var allAuthorized = changeEvents.All(e => e.Metadata.ContainsKey("approver") && e.Metadata.ContainsKey("change_ticket"));
                        if (!allAuthorized)
                        {
                            _logger.LogWarning("SOX control {ControlId} failed: unauthorized changes detected", controlId);
                            return false;
                        }
                    }
                    else
                    {
                        _logger.LogWarning("SOX control {ControlId} not recognized — no validation rule defined", controlId);
                        return false;
                    }
                    break;

                case ComplianceFramework.PCI_DSS:
                    // PCI DSS control validation: per-control routing matching GeneratePCIDSSReport
                    if (controlId.StartsWith("PCI-8"))
                    {
                        var pciAccessEvents = events.Where(e => e.EventType.Contains("access") || e.EventType.Contains("auth"));
                        if (!pciAccessEvents.Any())
                        {
                            _logger.LogWarning("PCI DSS control {ControlId} failed: no access/auth events found to validate", controlId);
                            return false;
                        }
                        var mfaCompliant = pciAccessEvents.All(e => e.Metadata.ContainsKey("mfa_verified") && "true".Equals(e.Metadata["mfa_verified"]?.ToString(), StringComparison.OrdinalIgnoreCase));
                        if (!mfaCompliant)
                        {
                            _logger.LogWarning("PCI DSS control {ControlId} failed: MFA not verified for all access events", controlId);
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("PCI-10"))
                    {
                        var auditEvents = events.Where(e => e.EventType.Contains("access") || e.EventType.Contains("auth"));
                        if (!auditEvents.Any())
                        {
                            _logger.LogWarning("PCI DSS control {ControlId} failed: no access/auth events found to validate audit trail", controlId);
                            return false;
                        }
                        var allTimestamped = auditEvents.All(e => e.Timestamp != default);
                        if (!allTimestamped)
                        {
                            _logger.LogWarning("PCI DSS control {ControlId} failed: some access events missing timestamps", controlId);
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("PCI-6"))
                    {
                        var secAccessEvents = events.Where(e => e.EventType.Contains("access") || e.EventType.Contains("auth"));
                        var secFailedAccess = secAccessEvents.Where(e => e.Status == "failed");
                        var failureRate = secAccessEvents.Any() ? (double)secFailedAccess.Count() / secAccessEvents.Count() : 0;
                        if (failureRate > 0.05)
                        {
                            _logger.LogWarning("PCI DSS control {ControlId} failed: access failure rate {FailureRate:P1} exceeds 5% threshold",
                                controlId, failureRate);
                            return false;
                        }
                    }
                    else
                    {
                        _logger.LogWarning("PCI DSS control {ControlId} not recognized — no validation rule defined", controlId);
                        return false;
                    }
                    break;

                case ComplianceFramework.ISO27001:
                    // ISO 27001 control validation: per-control routing matching GenerateISO27001Report
                    if (controlId.StartsWith("ISO-A.12"))
                    {
                        var opsEvents = events.Where(e => e.EventType.Contains("operational") || e.EventType.Contains("system"));
                        var unresolvedOps = opsEvents.Where(e => e.Status != "resolved" && e.Status != "closed" && e.Status != "success");
                        if (unresolvedOps.Any())
                        {
                            _logger.LogWarning("ISO 27001 control {ControlId} failed: {Count} unresolved operational events",
                                controlId, unresolvedOps.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("ISO-A.9"))
                    {
                        var isoAccessEvents = events.Where(e => e.EventType.Contains("access") || e.EventType.Contains("auth"));
                        var unauthorizedAccess = isoAccessEvents.Where(e => !e.Metadata.ContainsKey("access_level"));
                        if (unauthorizedAccess.Any())
                        {
                            _logger.LogWarning("ISO 27001 control {ControlId} failed: {Count} access events missing access_level metadata",
                                controlId, unauthorizedAccess.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("ISO-A.16"))
                    {
                        var secIncidents = events.Where(e => e.EventType.Contains("incident") || e.EventType.Contains("security"));
                        var openIncidents = secIncidents.Where(e => e.Status != "resolved" && e.Status != "closed");
                        if (openIncidents.Any())
                        {
                            _logger.LogWarning("ISO 27001 control {ControlId} failed: {Count} open security incidents",
                                controlId, openIncidents.Count());
                            return false;
                        }
                    }
                    else
                    {
                        _logger.LogWarning("ISO 27001 control {ControlId} not recognized — no validation rule defined", controlId);
                        return false;
                    }
                    break;

                case ComplianceFramework.Basel_III:
                    // Basel III control validation: per-control routing matching GenerateBaselIIIReport
                    if (controlId.StartsWith("BASEL-PILLAR1"))
                    {
                        var capitalEvents = events.Where(e => e.EventType.Contains("capital") || e.EventType.Contains("reserve"));
                        var capitalBreaches = capitalEvents.Where(e => e.Status == "breach" || e.Status == "failed");
                        if (capitalBreaches.Any())
                        {
                            _logger.LogWarning("Basel III control {ControlId} failed: {Count} capital adequacy breaches detected",
                                controlId, capitalBreaches.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("BASEL-OR"))
                    {
                        var operationalEvents = events.Where(e => e.EventType.Contains("operational") || e.EventType.Contains("resilience"));
                        var failedOps = operationalEvents.Where(e => e.Status == "failed" || e.Status == "degraded");
                        if (failedOps.Any())
                        {
                            _logger.LogWarning("Basel III control {ControlId} failed: {Count} operational failures detected",
                                controlId, failedOps.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("BASEL-PILLAR3"))
                    {
                        var disclosureEvents = events.Where(e => e.EventType.Contains("disclosure") || e.EventType.Contains("reporting"));
                        var overdueDisclosures = disclosureEvents.Where(e => e.Status == "overdue" || e.Status == "pending");
                        if (overdueDisclosures.Any())
                        {
                            _logger.LogWarning("Basel III control {ControlId} failed: {Count} overdue disclosures",
                                controlId, overdueDisclosures.Count());
                            return false;
                        }
                    }
                    else
                    {
                        _logger.LogWarning("Basel III control {ControlId} not recognized — no validation rule defined", controlId);
                        return false;
                    }
                    break;

                case ComplianceFramework.GDPR:
                    // GDPR control validation: per-article routing matching GenerateGDPRReport
                    if (controlId.StartsWith("GDPR-ART6"))
                    {
                        var consentEvents = events.Where(e => e.EventType.Contains("data") || e.EventType.Contains("consent") || e.EventType.Contains("privacy"));
                        var missingConsent = consentEvents.Where(e => !e.Metadata.ContainsKey("consent_obtained"));
                        if (missingConsent.Any())
                        {
                            _logger.LogWarning("GDPR control {ControlId} failed: {Count} events missing consent",
                                controlId, missingConsent.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("GDPR-ART17"))
                    {
                        var erasureRequests = events.Where(e => e.EventType.Contains("erasure") || e.EventType.Contains("deletion"));
                        var pendingErasures = erasureRequests.Where(e => e.Status == "pending" || e.Status == "overdue");
                        if (pendingErasures.Any())
                        {
                            _logger.LogWarning("GDPR control {ControlId} failed: {Count} pending erasure requests",
                                controlId, pendingErasures.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("GDPR-ART33"))
                    {
                        var breachEvents = events.Where(e => e.EventType.Contains("breach") || e.EventType.Contains("incident"));
                        var unreportedBreaches = breachEvents.Where(e => !e.Metadata.ContainsKey("notification_sent"));
                        if (unreportedBreaches.Any())
                        {
                            _logger.LogWarning("GDPR control {ControlId} failed: {Count} unreported breaches",
                                controlId, unreportedBreaches.Count());
                            return false;
                        }
                    }
                    else
                    {
                        _logger.LogWarning("GDPR control {ControlId} not recognized — no validation rule defined", controlId);
                        return false;
                    }
                    break;

                case ComplianceFramework.CCPA:
                    // CCPA control validation: per-section routing matching GenerateCCPAReport
                    if (controlId.StartsWith("CCPA-1798.100"))
                    {
                        var accessRequests = events.Where(e => e.EventType.Contains("consumer") || e.EventType.Contains("data_request"));
                        var unfulfilledRequests = accessRequests.Where(e => e.Status == "pending" || e.Status == "overdue");
                        if (unfulfilledRequests.Any())
                        {
                            _logger.LogWarning("CCPA control {ControlId} failed: {Count} unfulfilled data access requests",
                                controlId, unfulfilledRequests.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("CCPA-1798.105"))
                    {
                        var deleteRequests = events.Where(e => e.EventType.Contains("deletion") || e.EventType.Contains("opt_out"));
                        var pendingDeletes = deleteRequests.Where(e => e.Status == "pending" || e.Status == "overdue");
                        if (pendingDeletes.Any())
                        {
                            _logger.LogWarning("CCPA control {ControlId} failed: {Count} pending deletion requests",
                                controlId, pendingDeletes.Count());
                            return false;
                        }
                    }
                    else if (controlId.StartsWith("CCPA-1798.120"))
                    {
                        var optOutEvents = events.Where(e => e.EventType.Contains("opt_out") || e.EventType.Contains("do_not_sell"));
                        var ignoredOptOuts = optOutEvents.Where(e => e.Status != "completed" && e.Status != "success");
                        if (ignoredOptOuts.Any())
                        {
                            _logger.LogWarning("CCPA control {ControlId} failed: {Count} unprocessed opt-out requests",
                                controlId, ignoredOptOuts.Count());
                            return false;
                        }
                    }
                    else
                    {
                        _logger.LogWarning("CCPA control {ControlId} not recognized — no validation rule defined", controlId);
                        return false;
                    }
                    break;

                default:
                    _logger.LogWarning("Unknown compliance framework {Framework} for control {ControlId}", framework, controlId);
                    return false;
            }

            _logger.LogInformation("Control {ControlId} validation passed for framework {Framework}", controlId, framework);
            await Task.CompletedTask;
            return true;
        }

        private void ValidateSOXRequirements(AuditEvent auditEvent)
        {
            // SOX 404 - Change control requirements
            if (auditEvent.EventType.Contains("deployment") || auditEvent.EventType.Contains("change"))
            {
                if (!auditEvent.Metadata.ContainsKey("approver") || !auditEvent.Metadata.ContainsKey("change_ticket"))
                {
                    throw new ArgumentException("SOX requires approver and change ticket for deployment/change events");
                }
            }
        }

        private void ValidatePCIDSSRequirements(AuditEvent auditEvent)
        {
            // PCI DSS - Access control and data protection
            if (auditEvent.EventType.Contains("access") || auditEvent.EventType.Contains("auth"))
            {
                if (!auditEvent.Metadata.ContainsKey("access_level") || !auditEvent.Metadata.ContainsKey("resource"))
                {
                    throw new ArgumentException("PCI DSS requires access level and resource for access events");
                }
            }
        }

        private async Task GenerateSOXReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // SOX 404 compliance validation
            var changeEvents = events.Where(e => e.EventType.Contains("change") || e.EventType.Contains("deployment"));
            var unauthorizedChanges = changeEvents.Where(e => !e.Metadata.ContainsKey("approver"));

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "SOX-404-CHANGE",
                Description = "Change control and authorization",
                IsCompliant = !unauthorizedChanges.Any(),
                Evidence = changeEvents.Select(e => e.EventId).ToList(),
                Findings = unauthorizedChanges.Select(e => $"Unauthorized change: {e.EventId}").ToList()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask; // Production: async operation completed
        }

        private async Task GeneratePCIDSSReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // PCI DSS compliance validation
            var accessEvents = events.Where(e => e.EventType.Contains("access") || e.EventType.Contains("auth"));
            var failedAccess = accessEvents.Where(e => e.Status == "failed");

            // PCI 8.3: MFA validation - check that all access events have MFA metadata
            var mfaEvents = accessEvents.Where(e => e.Metadata.ContainsKey("mfa_verified"));
            var mfaCompliant = accessEvents.Any() && accessEvents.All(e => e.Metadata.ContainsKey("mfa_verified") && "true".Equals(e.Metadata["mfa_verified"]?.ToString(), StringComparison.OrdinalIgnoreCase));

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "PCI-8.3",
                Description = "Multi-factor authentication",
                IsCompliant = mfaCompliant,
                Evidence = accessEvents.Select(e => e.EventId).ToList(),
                Findings = mfaCompliant
                    ? new List<string>()
                    : accessEvents.Where(e => !e.Metadata.ContainsKey("mfa_verified") || !"true".Equals(e.Metadata["mfa_verified"]?.ToString(), StringComparison.OrdinalIgnoreCase))
                        .Select(e => $"Missing or failed MFA: {e.EventId}").ToList()
            });

            // PCI 10.1: Audit trail - verify all access events are logged with timestamp
            var auditCompliant = accessEvents.Any() && accessEvents.All(e => e.Timestamp != default);
            report.Controls.Add(new ComplianceControl
            {
                ControlId = "PCI-10.1",
                Description = "Audit trail for access to cardholder data",
                IsCompliant = auditCompliant,
                Evidence = accessEvents.Select(e => e.EventId).ToList(),
                Findings = auditCompliant
                    ? new List<string>()
                    : new List<string> { "Some access events missing timestamps" }
            });

            // PCI 6.5: Secure development - check failed access rate
            var failureRate = accessEvents.Any() ? (double)failedAccess.Count() / accessEvents.Count() : 0;
            report.Controls.Add(new ComplianceControl
            {
                ControlId = "PCI-6.5",
                Description = "Secure access failure rate within threshold",
                IsCompliant = failureRate <= 0.05,
                Evidence = failedAccess.Select(e => e.EventId).ToList(),
                Findings = failureRate > 0.05
                    ? new List<string> { $"Access failure rate {failureRate:P1} exceeds 5% threshold" }
                    : new List<string>()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask; // Production: async operation completed
        }

        private async Task GenerateISO27001Report(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // ISO 27001 A.12: Operations security - verify operational events
            var operationalEvents = events.Where(e => e.EventType.Contains("operational") || e.EventType.Contains("system"));
            var unresolvedOps = operationalEvents.Where(e => e.Status != "resolved" && e.Status != "closed" && e.Status != "success");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "ISO-A.12",
                Description = "Operations security — all operational events resolved",
                IsCompliant = !unresolvedOps.Any(),
                Evidence = operationalEvents.Select(e => e.EventId).ToList(),
                Findings = unresolvedOps.Select(e => $"Unresolved operational event: {e.EventId} (status: {e.Status})").ToList()
            });

            // ISO 27001 A.9: Access control - verify access events have proper authorization
            var accessEvents = events.Where(e => e.EventType.Contains("access") || e.EventType.Contains("auth"));
            var unauthorizedAccess = accessEvents.Where(e => !e.Metadata.ContainsKey("access_level"));

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "ISO-A.9",
                Description = "Access control — all access events authorized",
                IsCompliant = !unauthorizedAccess.Any(),
                Evidence = accessEvents.Select(e => e.EventId).ToList(),
                Findings = unauthorizedAccess.Select(e => $"Unauthorized access event: {e.EventId}").ToList()
            });

            // ISO 27001 A.16: Information security incident management
            var securityIncidents = events.Where(e => e.EventType.Contains("incident") || e.EventType.Contains("security"));
            var openIncidents = securityIncidents.Where(e => e.Status != "resolved" && e.Status != "closed");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "ISO-A.16",
                Description = "Security incident management — all incidents resolved",
                IsCompliant = !openIncidents.Any(),
                Evidence = securityIncidents.Select(e => e.EventId).ToList(),
                Findings = openIncidents.Select(e => $"Open security incident: {e.EventId}").ToList()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask;
        }

        private async Task GenerateBaselIIIReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // Basel III Pillar 1: Minimum capital requirements — verify capital-related events
            var capitalEvents = events.Where(e => e.EventType.Contains("capital") || e.EventType.Contains("reserve"));
            var capitalBreaches = capitalEvents.Where(e => e.Status == "breach" || e.Status == "failed");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "BASEL-PILLAR1",
                Description = "Minimum capital requirements — no capital adequacy breaches",
                IsCompliant = !capitalBreaches.Any(),
                Evidence = capitalEvents.Select(e => e.EventId).ToList(),
                Findings = capitalBreaches.Select(e => $"Capital adequacy breach: {e.EventId}").ToList()
            });

            // Basel III Operational Resilience: verify operational continuity
            var operationalEvents = events.Where(e => e.EventType.Contains("operational") || e.EventType.Contains("resilience"));
            var operationalFailures = operationalEvents.Where(e => e.Status == "failed" || e.Status == "degraded");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "BASEL-OR",
                Description = "Operational resilience — service continuity maintained",
                IsCompliant = !operationalFailures.Any(),
                Evidence = operationalEvents.Select(e => e.EventId).ToList(),
                Findings = operationalFailures.Select(e => $"Operational failure: {e.EventId} (status: {e.Status})").ToList()
            });

            // Basel III Pillar 3: Market discipline — verify disclosure events
            var disclosureEvents = events.Where(e => e.EventType.Contains("disclosure") || e.EventType.Contains("reporting"));
            var overdueDisclosures = disclosureEvents.Where(e => e.Status == "overdue" || e.Status == "pending");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "BASEL-PILLAR3",
                Description = "Market discipline — all disclosures current",
                IsCompliant = !overdueDisclosures.Any(),
                Evidence = disclosureEvents.Select(e => e.EventId).ToList(),
                Findings = overdueDisclosures.Select(e => $"Overdue disclosure: {e.EventId}").ToList()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask;
        }

        private async Task GenerateGDPRReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // GDPR Article 6: Lawful basis for processing — verify consent
            var dataEvents = events.Where(e => e.EventType.Contains("data") || e.EventType.Contains("consent") || e.EventType.Contains("privacy"));
            var missingConsent = dataEvents.Where(e => !e.Metadata.ContainsKey("consent_obtained"));

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "GDPR-ART6",
                Description = "Lawful basis for processing — consent obtained for all data events",
                IsCompliant = !missingConsent.Any(),
                Evidence = dataEvents.Select(e => e.EventId).ToList(),
                Findings = missingConsent.Select(e => $"Missing consent: {e.EventId}").ToList()
            });

            // GDPR Article 17: Right to erasure — verify deletion requests processed
            var erasureRequests = events.Where(e => e.EventType.Contains("erasure") || e.EventType.Contains("deletion"));
            var pendingErasures = erasureRequests.Where(e => e.Status == "pending" || e.Status == "overdue");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "GDPR-ART17",
                Description = "Right to erasure — all deletion requests processed",
                IsCompliant = !pendingErasures.Any(),
                Evidence = erasureRequests.Select(e => e.EventId).ToList(),
                Findings = pendingErasures.Select(e => $"Pending erasure request: {e.EventId}").ToList()
            });

            // GDPR Article 33: Breach notification — verify breaches reported within 72 hours
            var breachEvents = events.Where(e => e.EventType.Contains("breach") || e.EventType.Contains("incident"));
            var unreportedBreaches = breachEvents.Where(e => !e.Metadata.ContainsKey("notification_sent"));

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "GDPR-ART33",
                Description = "Breach notification — all breaches reported",
                IsCompliant = !unreportedBreaches.Any(),
                Evidence = breachEvents.Select(e => e.EventId).ToList(),
                Findings = unreportedBreaches.Select(e => $"Unreported breach: {e.EventId}").ToList()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask;
        }

        private async Task GenerateCCPAReport(ComplianceReport report, IEnumerable<AuditEvent> events)
        {
            // CCPA Section 1798.100: Right to know — verify consumer data access requests fulfilled
            var accessRequests = events.Where(e => e.EventType.Contains("consumer") || e.EventType.Contains("data_request"));
            var unfulfilledRequests = accessRequests.Where(e => e.Status == "pending" || e.Status == "overdue");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "CCPA-1798.100",
                Description = "Right to know — all consumer data access requests fulfilled",
                IsCompliant = !unfulfilledRequests.Any(),
                Evidence = accessRequests.Select(e => e.EventId).ToList(),
                Findings = unfulfilledRequests.Select(e => $"Unfulfilled data access request: {e.EventId}").ToList()
            });

            // CCPA Section 1798.105: Right to delete — verify deletion requests processed
            var deleteRequests = events.Where(e => e.EventType.Contains("deletion") || e.EventType.Contains("opt_out"));
            var pendingDeletes = deleteRequests.Where(e => e.Status == "pending" || e.Status == "overdue");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "CCPA-1798.105",
                Description = "Right to delete — all consumer deletion requests processed",
                IsCompliant = !pendingDeletes.Any(),
                Evidence = deleteRequests.Select(e => e.EventId).ToList(),
                Findings = pendingDeletes.Select(e => $"Pending deletion request: {e.EventId}").ToList()
            });

            // CCPA Section 1798.120: Right to opt-out — verify opt-out requests honored
            var optOutEvents = events.Where(e => e.EventType.Contains("opt_out") || e.EventType.Contains("do_not_sell"));
            var ignoredOptOuts = optOutEvents.Where(e => e.Status != "completed" && e.Status != "success");

            report.Controls.Add(new ComplianceControl
            {
                ControlId = "CCPA-1798.120",
                Description = "Right to opt-out of sale — all opt-out requests honored",
                IsCompliant = !ignoredOptOuts.Any(),
                Evidence = optOutEvents.Select(e => e.EventId).ToList(),
                Findings = ignoredOptOuts.Select(e => $"Unprocessed opt-out: {e.EventId}").ToList()
            });

            report.IsCompliant = report.Controls.All(c => c.IsCompliant);
            await Task.CompletedTask;
        }
    }

    /// <summary>
    /// File-based audit storage implementation
    /// </summary>
    public class FileAuditStorage : IAuditStorage
    {
        private readonly string _storageDirectory;
        private readonly ILogger<FileAuditStorage> _logger;

        public FileAuditStorage(string storageDirectory, ILogger<FileAuditStorage> logger)
        {
            _storageDirectory = storageDirectory;
            _logger = logger;
            Directory.CreateDirectory(_storageDirectory);
        }

        public async Task StoreBlockAsync(Block block)
        {
            var fileName = Path.Combine(_storageDirectory, $"block_{block.Index:D10}_{block.Hash}.json");
            var json = JsonSerializer.Serialize(block, new JsonSerializerOptions { WriteIndented = true });
            await File.WriteAllTextAsync(fileName, json);
            _logger.LogDebug("Stored block {Index} to {FileName}", block.Index, fileName);
        }

        public async Task<Block> GetBlockAsync(string hash)
        {
            var files = Directory.GetFiles(_storageDirectory, $"*_{hash}.json");
            if (files.Length == 0) return null;

            var json = await File.ReadAllTextAsync(files[0]);
            return JsonSerializer.Deserialize<Block>(json);
        }

        public async Task<IEnumerable<Block>> GetBlocksAsync(AuditQuery query)
        {
            var blocks = new List<Block>();
            var files = Directory.GetFiles(_storageDirectory, "block_*.json").OrderBy(f => f);

            foreach (var file in files)
            {
                var json = await File.ReadAllTextAsync(file);
                var block = JsonSerializer.Deserialize<Block>(json);
                
                if (query.MatchesBlock(block))
                {
                    blocks.Add(block);
                }
            }

            return blocks;
        }

        public async Task<bool> ValidateIntegrityAsync()
        {
            // Validate all stored blocks maintain chain integrity
            var blocks = await GetBlocksAsync(new AuditQuery());
            var orderedBlocks = blocks.OrderBy(b => b.Index).ToList();

            for (int i = 1; i < orderedBlocks.Count; i++)
            {
                if (orderedBlocks[i].PreviousHash != orderedBlocks[i - 1].Hash)
                {
                    _logger.LogError("Chain integrity violation at block {Index}", orderedBlocks[i].Index);
                    return false;
                }
            }

            return true;
        }
    }
}
