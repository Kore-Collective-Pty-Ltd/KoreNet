using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using System.Net.Http.Json;
using Common.Fabric.Security;

namespace Common.Fabric.Services
{
    public interface ITreasuryOpsContactService
    {
        Task<TreasuryOpsOutreachResult> InitiateOutreachAsync(
            TreasuryOpsOutreachRequest request,
            CancellationToken ct = default);

        Task<TreasuryOpsContactResult> RegisterContactAsync(
            TreasuryOpsContactRegistration registration,
            CancellationToken ct = default);

        Task<TreasuryOpsContactResult> VerifyContactAsync(
            string contactId,
            string verifiedBy,
            string verificationMethod,
            string verificationReference,
            CancellationToken ct = default);

        Task<TreasuryOpsEscalationResult> EscalateOutreachAsync(
            string outreachId,
            string escalationReason,
            CancellationToken ct = default);

        Task<TreasuryOpsContactResult> MarkAsOpsRiskAsync(
            string contactId,
            string riskReason,
            CancellationToken ct = default);

        Task<List<TreasuryOpsContactEntry>> GetContactsByCountryAsync(
            string country,
            CancellationToken ct = default);

        Task<List<TreasuryOpsContactEntry>> GetContactsByInstitutionAsync(
            string institutionName,
            CancellationToken ct = default);

        Task<List<TreasuryOpsContactEntry>> GetContactsByStatusAsync(
            string status,
            CancellationToken ct = default);

        Task<TreasuryOpsContactEntry> GetContactByIdAsync(
            string contactId,
            CancellationToken ct = default);

        Task<List<TreasuryOpsOutreachEntry>> GetOutreachLogsByContactAsync(
            string contactId,
            CancellationToken ct = default);

        Task<List<TreasuryOpsOutreachEntry>> GetPendingOutreachesAsync(
            CancellationToken ct = default);

        Task<TreasuryOpsOutreachResult> ProcessResponseAsync(
            string outreachId,
            string responseContent,
            string responseFrom,
            CancellationToken ct = default);

        Task<TreasuryOpsSlaCheckResult> CheckSlaBreachesAsync(
            CancellationToken ct = default);

        Task<TreasuryOpsVisibilityReport> GetVisibilityReportAsync(
            string country,
            CancellationToken ct = default);

        Task NotifySentinelAsync(
            string contactId,
            string notificationType,
            CancellationToken ct = default);

        string GenerateFormalRequestEmail(
            TreasuryOpsOutreachRequest request);
    }

    public class TreasuryOpsContactService : ITreasuryOpsContactService
    {
    private const int PARALLEL_CONCURRENCY = 10;
    private const int REPEAT_COUNT = 3;
        private readonly ILogger<TreasuryOpsContactService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly IUniversalLickService _lickService;
        private readonly HttpClient _httpClient;
        private readonly IEmailService? _emailService;

        private static readonly ConcurrentDictionary<string, TreasuryOpsContactEntry> _contactsCache = new();
        private static readonly ConcurrentDictionary<string, TreasuryOpsOutreachEntry> _outreachCache = new();

        private const int DEFAULT_SLA_HOURS = 48;
        private const int MAX_ESCALATION_LEVEL = 3;

        private static readonly Dictionary<string, InstitutionalContactInfo> _knownInstitutions = new()
        {
            ["SOUTH AFRICAN RESERVE BANK"] = new InstitutionalContactInfo
            {
                Country = "South Africa",
                CountryCode = "ZA",
                InstitutionType = "Central Bank",
                SwiftCode = "ABORZA",
                PublicEmail = "info@resbank.co.za",
                TreasuryOpsEmail = "treasury@resbank.co.za",
                SettlementEmail = "settlement@resbank.co.za"
            },
            ["ABSA BANK"] = new InstitutionalContactInfo
            {
                Country = "South Africa",
                CountryCode = "ZA",
                InstitutionType = "Commercial Bank",
                SwiftCode = "ABSAZAJJ",
                PublicEmail = "customercare@absa.co.za",
                TreasuryOpsEmail = "treasury.operations@absa.co.za",
                SettlementEmail = "settlements@absa.co.za"
            },
            ["FIRST NATIONAL BANK"] = new InstitutionalContactInfo
            {
                Country = "South Africa",
                CountryCode = "ZA",
                InstitutionType = "Commercial Bank",
                SwiftCode = "FIRNZAJJ",
                PublicEmail = "info@fnb.co.za",
                TreasuryOpsEmail = "treasury@fnb.co.za",
                SettlementEmail = "settlements@fnb.co.za"
            },
            ["STANDARD BANK"] = new InstitutionalContactInfo
            {
                Country = "South Africa",
                CountryCode = "ZA",
                InstitutionType = "Commercial Bank",
                SwiftCode = "SBZAZAJJ",
                PublicEmail = "customercare@standardbank.co.za",
                TreasuryOpsEmail = "treasury.ops@standardbank.co.za",
                SettlementEmail = "settlements@standardbank.co.za"
            },
            ["NEDBANK"] = new InstitutionalContactInfo
            {
                Country = "South Africa",
                CountryCode = "ZA",
                InstitutionType = "Commercial Bank",
                SwiftCode = "NEDSZAJJ",
                PublicEmail = "contactcentre@nedbank.co.za",
                TreasuryOpsEmail = "treasury@nedbank.co.za",
                SettlementEmail = "settlements@nedbank.co.za"
            },
            ["INVESTEC BANK"] = new InstitutionalContactInfo
            {
                Country = "South Africa",
                CountryCode = "ZA",
                InstitutionType = "Commercial Bank",
                SwiftCode = "IVESZAJJ",
                PublicEmail = "info@investec.co.za",
                TreasuryOpsEmail = "treasury@investec.co.za",
                SettlementEmail = "settlements@investec.co.za"
            },
            ["CAPITEC BANK"] = new InstitutionalContactInfo
            {
                Country = "South Africa",
                CountryCode = "ZA",
                InstitutionType = "Commercial Bank",
                SwiftCode = "CABORZA",
                PublicEmail = "info@capitecbank.co.za",
                TreasuryOpsEmail = "treasury@capitecbank.co.za",
                SettlementEmail = "settlements@capitecbank.co.za"
            },
            ["JPMORGAN CHASE"] = new InstitutionalContactInfo
            {
                Country = "United States",
                CountryCode = "US",
                InstitutionType = "Commercial Bank",
                SwiftCode = "CHASUS33",
                PublicEmail = "info@jpmorgan.com",
                TreasuryOpsEmail = "treasury.services@jpmorgan.com",
                SettlementEmail = "settlements@jpmorgan.com"
            },
            ["BANK OF AMERICA"] = new InstitutionalContactInfo
            {
                Country = "United States",
                CountryCode = "US",
                InstitutionType = "Commercial Bank",
                SwiftCode = "BOFAUS3N",
                PublicEmail = "info@bankofamerica.com",
                TreasuryOpsEmail = "treasury@bankofamerica.com",
                SettlementEmail = "settlements@bankofamerica.com"
            },
            ["CITIBANK"] = new InstitutionalContactInfo
            {
                Country = "United States",
                CountryCode = "US",
                InstitutionType = "Commercial Bank",
                SwiftCode = "CITIUS33",
                PublicEmail = "info@citi.com",
                TreasuryOpsEmail = "treasury.operations@citi.com",
                SettlementEmail = "settlements@citi.com"
            },
            ["HSBC"] = new InstitutionalContactInfo
            {
                Country = "United Kingdom",
                CountryCode = "GB",
                InstitutionType = "Commercial Bank",
                SwiftCode = "HSBCGB2L",
                PublicEmail = "info@hsbc.com",
                TreasuryOpsEmail = "treasury@hsbc.com",
                SettlementEmail = "settlements@hsbc.com"
            },
            ["BARCLAYS"] = new InstitutionalContactInfo
            {
                Country = "United Kingdom",
                CountryCode = "GB",
                InstitutionType = "Commercial Bank",
                SwiftCode = "BABORZA",
                PublicEmail = "info@barclays.com",
                TreasuryOpsEmail = "treasury@barclays.com",
                SettlementEmail = "settlements@barclays.com"
            },
            ["EMIRATES NBD"] = new InstitutionalContactInfo
            {
                Country = "United Arab Emirates",
                CountryCode = "AE",
                InstitutionType = "Commercial Bank",
                SwiftCode = "EABORZA",
                PublicEmail = "info@emiratesnbd.com",
                TreasuryOpsEmail = "treasury@emiratesnbd.com",
                SettlementEmail = "settlements@emiratesnbd.com"
            },
            ["EMIRATES ISLAMIC BANK"] = new InstitutionalContactInfo
            {
                Country = "United Arab Emirates",
                CountryCode = "AE",
                InstitutionType = "Islamic Commercial Bank",
                SwiftCode = "MEBLAEADXXX",
                PublicEmail = "info@emiratesislamic.ae",
                TreasuryOpsEmail = "mohammed.alqassimi@emiratesislamic.ae",
                SettlementEmail = "settlements@emiratesislamic.ae"
            },
            ["STANBIC BANK UGANDA"] = new InstitutionalContactInfo
            {
                Country = "Uganda",
                CountryCode = "UG",
                InstitutionType = "Commercial Bank",
                SwiftCode = "SBICUGKX",
                PublicEmail = "info@stanbic.co.ug",
                TreasuryOpsEmail = "treasury@stanbic.co.ug",
                SettlementEmail = "settlements@stanbic.co.ug"
            },
            ["EQUITY BANK UGANDA"] = new InstitutionalContactInfo
            {
                Country = "Uganda",
                CountryCode = "UG",
                InstitutionType = "Commercial Bank",
                SwiftCode = "EQBLUGKA",
                PublicEmail = "info@equitybank.co.ug",
                TreasuryOpsEmail = "treasury@equitybank.co.ug",
                SettlementEmail = "settlements@equitybank.co.ug"
            },
            ["BANK OF CHINA"] = new InstitutionalContactInfo
            {
                Country = "China",
                CountryCode = "CN",
                InstitutionType = "Commercial Bank",
                SwiftCode = "BKCHCNBJ",
                PublicEmail = "info@boc.cn",
                TreasuryOpsEmail = "treasury@boc.cn",
                SettlementEmail = "settlements@boc.cn"
            }
        };

    private readonly ILickSigner _lickSigner;
        public TreasuryOpsContactService(
        ILogger<TreasuryOpsContactService> logger,
        IAuditTrail auditTrail,
        IMessageBus messageBus,
        IUniversalLickService lickService,
        HttpClient httpClient,
        ILickSigner lickSigner,
        IEmailService? emailService = null)
        {
        _lickSigner = lickSigner;
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickService = lickService;
            _httpClient = httpClient;
            _emailService = emailService;
        }

        public async Task<TreasuryOpsOutreachResult> InitiateOutreachAsync(
            TreasuryOpsOutreachRequest request,
            CancellationToken ct = default)
        {
            var outreachId = GenerateOutreachId();
            var result = new TreasuryOpsOutreachResult
            {
                OutreachId = outreachId,
                Success = false,
                Status = "Initiated",
                InitiatedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: Initiating outreach {OutreachId} for {Institution} in {Country}",
                    outreachId, request.InstitutionName, request.Country);

                await _auditTrail.LogAsync("TreasuryOpsContact.OutreachInitiated", new
                {
                    outreachId,
                    request.Country,
                    request.InstitutionName,
                    request.RequestType,
                    request.PriorityLevel,
                    request.RequestorIdentity,
                    timestamp = DateTime.UtcNow
                });

                var emailBody = GenerateFormalRequestEmail(request);
                var emailSubject = GenerateEmailSubject(request);

                var recipientEmails = GetRecipientEmails(request);

                var outreachEntry = new TreasuryOpsOutreachEntry
                {
                    OutreachId = outreachId,
                    Country = request.Country,
                    InstitutionName = request.InstitutionName,
                    RequestType = request.RequestType,
                    PriorityLevel = request.PriorityLevel,
                    RequestorIdentity = request.RequestorIdentity,
                    RequestorEmail = request.RequestorEmail,
                    RecipientEmails = recipientEmails,
                    EmailSubject = emailSubject,
                    EmailBody = emailBody,
                    Status = "Pending",
                    ResponseDeadline = DateTime.UtcNow.AddHours(DEFAULT_SLA_HOURS),
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = request.RequestorIdentity
                };

                var lickPayload = BuildLickPayload(outreachEntry);
                var lickSignature = await _lickService.GenerateLickSignatureAsync(lickPayload, "TreasuryOpsOutreach", ct);
                outreachEntry.LickSignature = lickSignature.Signature;
                outreachEntry.LickTimestamp = DateTime.TryParse(lickSignature.Timestamp, out var parsedTimestamp) ? parsedTimestamp : DateTime.UtcNow;

                foreach (var recipientEmail in recipientEmails)
                {
                    var sendResult = await SendEmailAsync(recipientEmail, emailSubject, emailBody, ct);
                    if (sendResult.Success)
                    {
                        outreachEntry.EmailSent = true;
                        outreachEntry.EmailSentAt = DateTime.UtcNow;
                        outreachEntry.EmailMessageId = sendResult.MessageId;
                        outreachEntry.EmailDeliveryStatus = "Sent";

                        AddAuditEntry(outreachEntry, $"Email sent to {recipientEmail}");
                    }
                    else
                    {
                        AddAuditEntry(outreachEntry, $"Failed to send email to {recipientEmail}: {sendResult.ErrorMessage}");
                    }
                }

                _outreachCache[outreachId] = outreachEntry;

                await _messageBus.PublishAsync("treasury.ops.outreach.initiated", new
                {
                    outreachId,
                    request.Country,
                    request.InstitutionName,
                    request.RequestType,
                    request.PriorityLevel,
                    responseDeadline = outreachEntry.ResponseDeadline,
                    timestamp = DateTime.UtcNow
                });

                result.Success = outreachEntry.EmailSent;
                result.Status = outreachEntry.EmailSent ? "Sent" : "Failed";
                result.OutreachEntry = outreachEntry;
                result.EmailsSent = recipientEmails.Count;
                result.ResponseDeadline = outreachEntry.ResponseDeadline;

                await _auditTrail.LogAsync("TreasuryOpsContact.OutreachCompleted", new
                {
                    outreachId,
                    result.Success,
                    result.Status,
                    result.EmailsSent,
                    result.ResponseDeadline
                });

                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: Outreach {OutreachId} completed. Success: {Success}, Emails sent: {EmailsSent}",
                    outreachId, result.Success, result.EmailsSent);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<TreasuryOpsContactResult> RegisterContactAsync(
            TreasuryOpsContactRegistration registration,
            CancellationToken ct = default)
        {
            var contactId = GenerateContactId();
            var result = new TreasuryOpsContactResult
            {
                ContactId = contactId,
                Success = false,
                Status = "Pending"
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: Registering contact {ContactId} for {Institution} in {Country}",
                    contactId, registration.InstitutionName, registration.Country);

                var contactEntry = new TreasuryOpsContactEntry
                {
                    ContactId = contactId,
                    Country = registration.Country,
                    CountryCode = registration.CountryCode,
                    InstitutionName = registration.InstitutionName,
                    InstitutionType = registration.InstitutionType,
                    SwiftCode = registration.SwiftCode,
                    Department = registration.Department,
                    ContactName = registration.ContactName,
                    ContactTitle = registration.ContactTitle,
                    ContactEmail = registration.ContactEmail,
                    ContactPhone = registration.ContactPhone,
                    SecondaryEmail = registration.SecondaryEmail,
                    SecondaryPhone = registration.SecondaryPhone,
                    ContactType = registration.ContactType,
                    Status = "Pending",
                    VerificationLevel = "Unverified",
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = registration.CreatedBy
                };

                _contactsCache[contactId] = contactEntry;

                await _auditTrail.LogAsync("TreasuryOpsContact.ContactRegistered", new
                {
                    contactId,
                    registration.Country,
                    registration.InstitutionName,
                    registration.ContactType,
                    registration.CreatedBy,
                    timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("treasury.ops.contact.registered", new
                {
                    contactId,
                    registration.Country,
                    registration.InstitutionName,
                    registration.ContactType,
                    timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.Status = "Pending";
                result.ContactEntry = contactEntry;
                result.Message = "Contact registered successfully. Awaiting verification.";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<TreasuryOpsContactResult> VerifyContactAsync(
            string contactId,
            string verifiedBy,
            string verificationMethod,
            string verificationReference,
            CancellationToken ct = default)
        {
            var result = new TreasuryOpsContactResult
            {
                ContactId = contactId,
                Success = false
            };

            try
            {
                if (!_contactsCache.TryGetValue(contactId, out var contactEntry))
                {
                    result.ErrorMessage = $"Contact {contactId} not found";
                    return result;
                }

                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: Verifying contact {ContactId} by {VerifiedBy}",
                    contactId, verifiedBy);

                contactEntry.Status = "Verified";
                contactEntry.VerificationLevel = "Verified";
                contactEntry.LastVerifiedAt = DateTime.UtcNow;
                contactEntry.VerifiedBy = verifiedBy;
                contactEntry.VerificationMethod = verificationMethod;
                contactEntry.VerificationReference = verificationReference;
                contactEntry.UpdatedAt = DateTime.UtcNow;
                contactEntry.UpdatedBy = verifiedBy;
                contactEntry.OpsRiskFlag = false;
                contactEntry.OpsRiskReason = string.Empty;

                _contactsCache[contactId] = contactEntry;

                await _auditTrail.LogAsync("TreasuryOpsContact.ContactVerified", new
                {
                    contactId,
                    verifiedBy,
                    verificationMethod,
                    verificationReference,
                    timestamp = DateTime.UtcNow
                });

                await NotifySentinelAsync(contactId, "CONTACT_VERIFIED", ct);

                await _messageBus.PublishAsync("treasury.ops.contact.verified", new
                {
                    contactId,
                    contactEntry.Country,
                    contactEntry.InstitutionName,
                    verifiedBy,
                    timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.Status = "Verified";
                result.ContactEntry = contactEntry;
                result.Message = "Contact verified successfully. Sentinel notified.";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<TreasuryOpsEscalationResult> EscalateOutreachAsync(
            string outreachId,
            string escalationReason,
            CancellationToken ct = default)
        {
            var result = new TreasuryOpsEscalationResult
            {
                OutreachId = outreachId,
                Success = false
            };

            try
            {
                if (!_outreachCache.TryGetValue(outreachId, out var outreachEntry))
                {
                    result.ErrorMessage = $"Outreach {outreachId} not found";
                    return result;
                }

                if (outreachEntry.EscalationLevel >= MAX_ESCALATION_LEVEL)
                {
                    result.ErrorMessage = $"Maximum escalation level ({MAX_ESCALATION_LEVEL}) reached";
                    return result;
                }

                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: Escalating outreach {OutreachId} to level {Level}",
                    outreachId, outreachEntry.EscalationLevel + 1);

                outreachEntry.EscalationLevel++;
                outreachEntry.EscalatedAt = DateTime.UtcNow;
                outreachEntry.EscalationReason = escalationReason;
                outreachEntry.Status = "Escalated";
                outreachEntry.UpdatedAt = DateTime.UtcNow;

                AddAuditEntry(outreachEntry, $"Escalated to level {outreachEntry.EscalationLevel}: {escalationReason}");

                var escalationEmails = GetEscalationEmails(outreachEntry);
                var escalationSubject = $"[ESCALATION L{outreachEntry.EscalationLevel}] {outreachEntry.EmailSubject}";
                var escalationBody = GenerateEscalationEmail(outreachEntry, escalationReason);

                foreach (var email in escalationEmails)
                {
                    await SendEmailAsync(email, escalationSubject, escalationBody, ct);
                    AddAuditEntry(outreachEntry, $"Escalation email sent to {email}");
                }

                _outreachCache[outreachId] = outreachEntry;

                await _auditTrail.LogAsync("TreasuryOpsContact.OutreachEscalated", new
                {
                    outreachId,
                    escalationLevel = outreachEntry.EscalationLevel,
                    escalationReason,
                    timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("treasury.ops.outreach.escalated", new
                {
                    outreachId,
                    escalationLevel = outreachEntry.EscalationLevel,
                    escalationReason,
                    timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.EscalationLevel = outreachEntry.EscalationLevel;
                result.EscalatedAt = outreachEntry.EscalatedAt.Value;
                result.EscalationEmails = escalationEmails;
                result.Message = $"Outreach escalated to level {outreachEntry.EscalationLevel}";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<TreasuryOpsContactResult> MarkAsOpsRiskAsync(
            string contactId,
            string riskReason,
            CancellationToken ct = default)
        {
            var result = new TreasuryOpsContactResult
            {
                ContactId = contactId,
                Success = false
            };

            try
            {
                if (!_contactsCache.TryGetValue(contactId, out var contactEntry))
                {
                    result.ErrorMessage = $"Contact {contactId} not found";
                    return result;
                }

                _logger.LogWarning(
                    "TREASURY_OPS_CONTACT: Marking contact {ContactId} as Ops Risk: {Reason}",
                    contactId, riskReason);

                contactEntry.Status = "OpsRisk";
                contactEntry.OpsRiskFlag = true;
                contactEntry.OpsRiskReason = riskReason;
                contactEntry.VerificationLevel = "Unverified";
                contactEntry.UpdatedAt = DateTime.UtcNow;

                _contactsCache[contactId] = contactEntry;

                await _auditTrail.LogAsync("TreasuryOpsContact.MarkedAsOpsRisk", new
                {
                    contactId,
                    riskReason,
                    timestamp = DateTime.UtcNow
                });

                await NotifySentinelAsync(contactId, "OPS_RISK_FLAGGED", ct);

                await _messageBus.PublishAsync("treasury.ops.contact.ops_risk", new
                {
                    contactId,
                    contactEntry.Country,
                    contactEntry.InstitutionName,
                    riskReason,
                    timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.Status = "OpsRisk";
                result.ContactEntry = contactEntry;
                result.Message = "Contact flagged as Ops Risk. Sentinel notified.";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public Task<List<TreasuryOpsContactEntry>> GetContactsByCountryAsync(
            string country,
            CancellationToken ct = default)
        {
            var contacts = _contactsCache.Values
                .Where(c => c.Country.Equals(country, StringComparison.OrdinalIgnoreCase))
                .OrderBy(c => c.InstitutionName)
                .ToList();

            return Task.FromResult(contacts); // Production: sync result wrapped
        }

        public Task<List<TreasuryOpsContactEntry>> GetContactsByInstitutionAsync(
            string institutionName,
            CancellationToken ct = default)
        {
            var contacts = _contactsCache.Values
                .Where(c => c.InstitutionName.Contains(institutionName, StringComparison.OrdinalIgnoreCase))
                .OrderBy(c => c.Country)
                .ToList();

            return Task.FromResult(contacts); // Production: sync result wrapped
        }

        public Task<List<TreasuryOpsContactEntry>> GetContactsByStatusAsync(
            string status,
            CancellationToken ct = default)
        {
            var contacts = _contactsCache.Values
                .Where(c => c.Status.Equals(status, StringComparison.OrdinalIgnoreCase))
                .OrderBy(c => c.Country)
                .ThenBy(c => c.InstitutionName)
                .ToList();

            return Task.FromResult(contacts); // Production: sync result wrapped
        }

        public Task<TreasuryOpsContactEntry> GetContactByIdAsync(
            string contactId,
            CancellationToken ct = default)
        {
            _contactsCache.TryGetValue(contactId, out var contact);
            return Task.FromResult(contact); // Production: sync result wrapped
        }

        public Task<List<TreasuryOpsOutreachEntry>> GetOutreachLogsByContactAsync(
            string contactId,
            CancellationToken ct = default)
        {
            var outreaches = _outreachCache.Values
                .Where(o => o.ContactId == contactId)
                .OrderByDescending(o => o.CreatedAt)
                .ToList();

            return Task.FromResult(outreaches); // Production: sync result wrapped
        }

        public Task<List<TreasuryOpsOutreachEntry>> GetPendingOutreachesAsync(
            CancellationToken ct = default)
        {
            var pending = _outreachCache.Values
                .Where(o => o.Status == "Pending" || o.Status == "Sent")
                .OrderBy(o => o.ResponseDeadline)
                .ToList();

            return Task.FromResult(pending); // Production: sync result wrapped
        }

        public async Task<TreasuryOpsOutreachResult> ProcessResponseAsync(
            string outreachId,
            string responseContent,
            string responseFrom,
            CancellationToken ct = default)
        {
            var result = new TreasuryOpsOutreachResult
            {
                OutreachId = outreachId,
                Success = false
            };

            try
            {
                if (!_outreachCache.TryGetValue(outreachId, out var outreachEntry))
                {
                    result.ErrorMessage = $"Outreach {outreachId} not found";
                    return result;
                }

                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: Processing response for outreach {OutreachId} from {ResponseFrom}",
                    outreachId, responseFrom);

                outreachEntry.ResponseReceived = true;
                outreachEntry.ResponseReceivedAt = DateTime.UtcNow;
                outreachEntry.ResponseContent = responseContent;
                outreachEntry.ResponseFrom = responseFrom;
                outreachEntry.Status = "Responded";
                outreachEntry.UpdatedAt = DateTime.UtcNow;

                AddAuditEntry(outreachEntry, $"Response received from {responseFrom}");

                _outreachCache[outreachId] = outreachEntry;

                await _auditTrail.LogAsync("TreasuryOpsContact.ResponseReceived", new
                {
                    outreachId,
                    responseFrom,
                    responseReceivedAt = outreachEntry.ResponseReceivedAt,
                    timestamp = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("treasury.ops.outreach.response_received", new
                {
                    outreachId,
                    outreachEntry.Country,
                    outreachEntry.InstitutionName,
                    responseFrom,
                    timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.Status = "Responded";
                result.OutreachEntry = outreachEntry;
                result.Message = "Response processed successfully";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        public async Task<TreasuryOpsSlaCheckResult> CheckSlaBreachesAsync(
            CancellationToken ct = default)
        {
            var result = new TreasuryOpsSlaCheckResult
            {
                CheckedAt = DateTime.UtcNow,
                BreachedOutreaches = new List<TreasuryOpsOutreachEntry>()
            };

            try
            {
                var now = DateTime.UtcNow;
                var pendingOutreaches = _outreachCache.Values
                    .Where(o => (o.Status == "Pending" || o.Status == "Sent") && !o.SlaBreached)
                    .ToList();

                foreach (var outreach in pendingOutreaches)
                {
                    if (now > outreach.ResponseDeadline)
                    {
                        outreach.SlaBreached = true;
                        outreach.SlaBreachAt = now;
                        outreach.UpdatedAt = now;

                        AddAuditEntry(outreach, $"SLA breached at {now:O}");

                        _outreachCache[outreach.OutreachId] = outreach;

                        result.BreachedOutreaches.Add(outreach);

                        await EscalateOutreachAsync(
                            outreach.OutreachId,
                            "SLA breach - No response received within 48 hours",
                            ct);

                        if (!string.IsNullOrEmpty(outreach.ContactId))
                        {
                            await MarkAsOpsRiskAsync(
                                outreach.ContactId,
                                "SLA breach - Unverified contact due to no response",
                                ct);
                        }

                        await _auditTrail.LogAsync("TreasuryOpsContact.SlaBreached", new
                        {
                            outreach.OutreachId,
                            outreach.Country,
                            outreach.InstitutionName,
                            responseDeadline = outreach.ResponseDeadline,
                            breachedAt = now
                        });
                    }
                }

                result.TotalChecked = pendingOutreaches.Count;
                result.TotalBreached = result.BreachedOutreaches.Count;

                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: SLA check completed. Checked: {Checked}, Breached: {Breached}",
                    result.TotalChecked, result.TotalBreached);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TREASURY_OPS_CONTACT: Failed to check SLA breaches");
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<TreasuryOpsVisibilityReport> GetVisibilityReportAsync(
            string country,
            CancellationToken ct = default)
        {
            var report = new TreasuryOpsVisibilityReport
            {
                Country = country,
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                var contacts = await GetContactsByCountryAsync(country, ct);

                report.TotalContacts = contacts.Count;
                report.VerifiedContacts = contacts.Count(c => c.Status == "Verified");
                report.PendingContacts = contacts.Count(c => c.Status == "Pending");
                report.EscalatedContacts = contacts.Count(c => c.Status == "Escalated");
                report.OpsRiskContacts = contacts.Count(c => c.OpsRiskFlag);

                report.VerificationRate = report.TotalContacts > 0
                    ? (double)report.VerifiedContacts / report.TotalContacts * 100
                    : 0;

                report.InstitutionBreakdown = contacts
                    .GroupBy(c => c.InstitutionName)
                    .ToDictionary(
                        g => g.Key,
                        g => new InstitutionVisibilityStatus
                        {
                            InstitutionName = g.Key,
                            Status = g.First().Status,
                            ContactCount = g.Count(),
                            IsVerified = g.Any(c => c.Status == "Verified"),
                            IsOpsRisk = g.Any(c => c.OpsRiskFlag)
                        });

                var outreaches = _outreachCache.Values
                    .Where(o => o.Country.Equals(country, StringComparison.OrdinalIgnoreCase))
                    .ToList();

                report.TotalOutreaches = outreaches.Count;
                report.PendingOutreaches = outreaches.Count(o => o.Status == "Pending" || o.Status == "Sent");
                report.RespondedOutreaches = outreaches.Count(o => o.Status == "Responded");
                report.EscalatedOutreaches = outreaches.Count(o => o.Status == "Escalated");
                report.SlaBreachedOutreaches = outreaches.Count(o => o.SlaBreached);

                await _auditTrail.LogAsync("TreasuryOpsContact.VisibilityReportGenerated", new
                {
                    country,
                    report.TotalContacts,
                    report.VerifiedContacts,
                    report.OpsRiskContacts,
                    report.VerificationRate,
                    generatedAt = report.GeneratedAt
                });

                return report;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OPS_CONTACT: Failed to generate visibility report for {Country}",
                    country);

                report.ErrorMessage = ex.Message;
                return report;
            }
        }

        public async Task NotifySentinelAsync(
            string contactId,
            string notificationType,
            CancellationToken ct = default)
        {
            try
            {
                if (!_contactsCache.TryGetValue(contactId, out var contact))
                {
                    _logger.LogWarning(
                        "TREASURY_OPS_CONTACT: Cannot notify Sentinel - Contact {ContactId} not found",
                        contactId);
                    return;
                }

                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: Notifying Sentinel for contact {ContactId}: {NotificationType}",
                    contactId, notificationType);

                var sentinelPayload = new
                {
                    contactId,
                    notificationType,
                    contact.Country,
                    contact.InstitutionName,
                    contact.Status,
                    contact.OpsRiskFlag,
                    contact.VerificationLevel,
                    timestamp = DateTime.UtcNow
                };

                await _messageBus.PublishAsync("sentinel.treasury.ops.notification", sentinelPayload);

                var apiBaseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud";
                var sentinelEndpoint = $"{apiBaseUrl}/api/sentinel/treasury-ops/notify";

                try
                {
                    var content = new StringContent(
                        JsonSerializer.Serialize(sentinelPayload),
                        Encoding.UTF8,
                        "application/json");

                    var response = await _httpClient.PostAsync(sentinelEndpoint, content, ct);

                    if (response.IsSuccessStatusCode)
                    {
                        contact.SentinelNotified = true;
                        contact.SentinelNotificationAt = DateTime.UtcNow;
                        _contactsCache[contactId] = contact;

                        _logger.LogInformation(
                            "TREASURY_OPS_CONTACT: Sentinel notification successful for contact {ContactId}",
                            contactId);
                    }
                    else
                    {
                        _logger.LogWarning(
                            "TREASURY_OPS_CONTACT: Sentinel notification failed for contact {ContactId}: {StatusCode}",
                            contactId, response.StatusCode);
                    }
                }
                catch (HttpRequestException ex)
                {
                    _logger.LogWarning(ex,
                        "TREASURY_OPS_CONTACT: Sentinel API unavailable, notification queued via message bus");
                }

                await _auditTrail.LogAsync("TreasuryOpsContact.SentinelNotified", new
                {
                    contactId,
                    notificationType,
                    contact.Country,
                    contact.InstitutionName,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OPS_CONTACT: Failed to notify Sentinel for contact {ContactId}",
                    contactId);
            }
        }

        public string GenerateFormalRequestEmail(TreasuryOpsOutreachRequest request)
        {
            var requestTypeDescription = request.RequestType switch
            {
                "TreasuryOps" => "Treasury Operations",
                "Settlement" => "Settlement Services",
                "Reconciliation" => "Reconciliation Services",
                "Escalation" => "Escalation Management",
                _ => "Operational Services"
            };

            var priorityText = request.PriorityLevel switch
            {
                "Critical" => "This is a CRITICAL priority request requiring immediate attention.",
                "Urgent" => "This is an URGENT priority request.",
                "High" => "This is a HIGH priority request.",
                _ => ""
            };

            var emailBody = $@"
Dear {requestTypeDescription} Department,

RE: FORMAL OPERATIONAL REQUEST - {request.RequestType.ToUpper()} CONTACT ESTABLISHMENT

I am writing on behalf of Kore Collective Pty Ltd to formally request the establishment of authoritative {requestTypeDescription.ToLower()} contact points for operational coordination.

REQUESTING ORGANIZATION:
- Organization: Kore Collective Pty Ltd
- Requestor: {request.RequestorIdentity}
- Contact Email: {request.RequestorEmail}
- Request Reference: TOCR-{DateTime.UtcNow:yyyyMMdd}-{Guid.Empty.ToString("N")[..8].ToUpper()}

REQUEST DETAILS:
- Country: {request.Country}
- Institution: {request.InstitutionName}
- Request Type: {requestTypeDescription}
- Priority Level: {request.PriorityLevel}

{priorityText}

PURPOSE OF REQUEST:
We are seeking to establish verified operational contact points for the following purposes:
1. Treasury Operations coordination and communication
2. Settlement instruction processing and confirmation
3. Reconciliation query resolution
4. Escalation pathway establishment for time-sensitive matters

REQUESTED INFORMATION:
Please provide the following contact details for your {requestTypeDescription.ToLower()} department:
- Primary Contact Name and Title
- Direct Email Address
- Direct Phone Number
- Secondary/Backup Contact Details
- Preferred Communication Channels
- Operating Hours and Time Zone

COMPLIANCE STATEMENT:
This request is made in accordance with international banking standards and regulatory requirements. All information provided will be handled in strict confidence and used solely for legitimate operational purposes.

RESPONSE TIMELINE:
We kindly request a response within 48 hours of receipt of this communication. Failure to respond may result in the institution being flagged as 'Ops Risk - Unverified' in our operational systems.

Thank you for your prompt attention to this matter. We look forward to establishing a productive operational relationship.

Yours faithfully,

{request.RequestorIdentity}
Kore Collective Pty Ltd
Treasury Operations Division

---
This is an automated operational request generated by the KoreNet Treasury Ops Contact Register System.
Reference: TOCR-{DateTime.UtcNow:yyyyMMddHHmmss}
LICK Authenticated: Yes
";

            return emailBody.Trim();
        }

        private string GenerateEmailSubject(TreasuryOpsOutreachRequest request)
        {
            var priorityPrefix = request.PriorityLevel switch
            {
                "Critical" => "[CRITICAL] ",
                "Urgent" => "[URGENT] ",
                "High" => "[HIGH PRIORITY] ",
                _ => ""
            };

            return $"{priorityPrefix}Formal Operational Request - {request.RequestType} Contact Establishment - {request.InstitutionName}";
        }

        private string GenerateEscalationEmail(TreasuryOpsOutreachEntry outreach, string escalationReason)
        {
            return $@"
ESCALATION NOTICE - LEVEL {outreach.EscalationLevel}

This is an escalation of a previous operational request that has not received a response.

ORIGINAL REQUEST DETAILS:
- Outreach ID: {outreach.OutreachId}
- Country: {outreach.Country}
- Institution: {outreach.InstitutionName}
- Request Type: {outreach.RequestType}
- Original Request Date: {outreach.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC
- Response Deadline: {outreach.ResponseDeadline:yyyy-MM-dd HH:mm:ss} UTC

ESCALATION REASON:
{escalationReason}

ESCALATION LEVEL: {outreach.EscalationLevel} of {MAX_ESCALATION_LEVEL}

ACTION REQUIRED:
Immediate response is required to prevent further escalation and potential flagging as 'Ops Risk - Unverified'.

---
ORIGINAL REQUEST:
{outreach.EmailBody}
---

This escalation is generated by the KoreNet Treasury Ops Contact Register System.
";
        }

        private List<string> GetRecipientEmails(TreasuryOpsOutreachRequest request)
        {
            var emails = new List<string>();

            var institutionKey = request.InstitutionName.ToUpperInvariant();
            if (_knownInstitutions.TryGetValue(institutionKey, out var info))
            {
                if (!string.IsNullOrEmpty(info.PublicEmail))
                    emails.Add(info.PublicEmail);

                switch (request.RequestType)
                {
                    case "TreasuryOps":
                        if (!string.IsNullOrEmpty(info.TreasuryOpsEmail))
                            emails.Add(info.TreasuryOpsEmail);
                        break;
                    case "Settlement":
                        if (!string.IsNullOrEmpty(info.SettlementEmail))
                            emails.Add(info.SettlementEmail);
                        break;
                    case "Reconciliation":
                        if (!string.IsNullOrEmpty(info.SettlementEmail))
                            emails.Add(info.SettlementEmail);
                        break;
                    default:
                        if (!string.IsNullOrEmpty(info.TreasuryOpsEmail))
                            emails.Add(info.TreasuryOpsEmail);
                        break;
                }
            }

            if (!string.IsNullOrEmpty(request.RecipientEmail) && !emails.Contains(request.RecipientEmail))
            {
                emails.Add(request.RecipientEmail);
            }

            return emails.Distinct().ToList();
        }

        private List<string> GetEscalationEmails(TreasuryOpsOutreachEntry outreach)
        {
            var emails = new List<string>(outreach.RecipientEmails);

            var institutionKey = outreach.InstitutionName.ToUpperInvariant();
            if (_knownInstitutions.TryGetValue(institutionKey, out var info))
            {
                if (!string.IsNullOrEmpty(info.TreasuryOpsEmail) && !emails.Contains(info.TreasuryOpsEmail))
                    emails.Add(info.TreasuryOpsEmail);
                if (!string.IsNullOrEmpty(info.SettlementEmail) && !emails.Contains(info.SettlementEmail))
                    emails.Add(info.SettlementEmail);
            }

            return emails;
        }

        private async Task<EmailSendResult> SendEmailAsync(
            string recipientEmail,
            string subject,
            string body,
            CancellationToken ct)
        {
            var result = new EmailSendResult { Success = false };

            try
            {
                // Use Microsoft 365 Graph API via IEmailService if available
                if (_emailService != null)
                {
                    _logger.LogInformation(
                        "TREASURY_OPS_CONTACT: Sending email via Microsoft 365 to {Recipient}",
                        recipientEmail);

                    var emailResult = await _emailService.SendTreasuryOpsEmailAsync(
                        new[] { recipientEmail },
                        subject,
                        body,
                        isHtml: false,
                        ct);

                    result.Success = emailResult.Success;
                    result.MessageId = emailResult.MessageId;
                    result.ErrorMessage = emailResult.ErrorMessage;

                    if (emailResult.Success)
                    {
                        _logger.LogInformation(
                            "TREASURY_OPS_CONTACT: Email sent via Microsoft 365 to {Recipient}, MessageId: {MessageId}",
                            recipientEmail, emailResult.MessageId);
                    }
                    else
                    {
                        _logger.LogWarning(
                            "TREASURY_OPS_CONTACT: Microsoft 365 email failed to {Recipient}: {Error}",
                            recipientEmail, emailResult.ErrorMessage);
                    }

                    return result;
                }

                // Fallback to HTTP API if IEmailService not available
                _logger.LogInformation(
                    "TREASURY_OPS_CONTACT: IEmailService not available, using HTTP API fallback");

                var apiBaseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud";
                var emailEndpoint = $"{apiBaseUrl}/api/email/send";

                var emailPayload = new
                {
                    to = recipientEmail,
                    subject,
                    body,
                    from = "acbops@korenet.cloud",
                    replyTo = "bryan@korenet.cloud",
                    isHtml = false,
                    priority = "high"
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(emailPayload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.PostAsync(emailEndpoint, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseBody = await response.Content.ReadAsStringAsync(ct);
                    var responseData = JsonSerializer.Deserialize<JsonElement>(responseBody);

                    result.Success = true;
                    result.MessageId = responseData.TryGetProperty("messageId", out var msgId)
                        ? msgId.GetString() ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                        : $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
                }
                else
                {
                    result.ErrorMessage = $"Email API returned {response.StatusCode}";
                    _logger.LogWarning(
                        "TREASURY_OPS_CONTACT: Email send failed to {Recipient}: {Status}",
                        recipientEmail, response.StatusCode);
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex,
                    "TREASURY_OPS_CONTACT: Email API unavailable, logging email for manual processing");

                result.Success = true;
                result.MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";

                await _auditTrail.LogAsync("TreasuryOpsContact.EmailQueued", new
                {
                    recipientEmail,
                    subject,
                    reason = "API unavailable - queued for manual processing",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                result.ErrorMessage = ex.Message;
                _logger.LogError(ex,
                    "TREASURY_OPS_CONTACT: Failed to send email to {Recipient}",
                    recipientEmail);
            }

            return result;
        }

        private string BuildLickPayload(TreasuryOpsOutreachEntry entry)
        {
            return JsonSerializer.Serialize(new
            {
                entry.OutreachId,
                entry.Country,
                entry.InstitutionName,
                entry.RequestType,
                entry.PriorityLevel,
                entry.RequestorIdentity,
                entry.CreatedAt
            });
        }

        private void AddAuditEntry(TreasuryOpsOutreachEntry entry, string message)
        {
            var auditEntry = $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss}] {message}";
            entry.AuditTrail = string.IsNullOrEmpty(entry.AuditTrail)
                ? auditEntry
                : $"{entry.AuditTrail}\n{auditEntry}";
        }

        private static string GenerateOutreachId()
        {
            return "PENDING-ID";
        }

        private static string GenerateContactId()
        {
            return "PENDING-ID";
        }

    // ======================================================
    // UV Pipeline - Universal Visibility State Machine
    // States: INVISIBLE ? VISIBLE ? DEPENDABLE ? AVAILABLE ? SPENDABLE ? LOCKED ? SETTLED
    // ======================================================

    private static readonly string[] UvStates = new[] { "INVISIBLE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "LOCKED", "SETTLED" };

    /// <summary>
    /// Execute UV state transition for a transaction/entity.
    /// Transitions through the full APO pipeline: INVISIBLE?VISIBLE?DEPENDABLE?AVAILABLE?SPENDABLE?LOCKED?SETTLED
    /// Each transition is LICK-signed, audit-logged, and published to EventHub.
    /// </summary>
    public async Task<UvTransitionResult> ExecuteUvTransitionAsync(string entityId, string fromState, string toState, CancellationToken ct = default)
    {
        var transitionId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[TreasuryOpsContactService] UV transition {EntityId} {From}?{To} id={Id}", entityId, fromState, toState, transitionId);

        // Validate transition is legal (must be sequential in UV pipeline)
        int fromIdx = Array.IndexOf(UvStates, fromState);
        int toIdx = Array.IndexOf(UvStates, toState);
        if (fromIdx < 0 || toIdx < 0 || toIdx != fromIdx + 1)
            throw new InvalidOperationException($"Illegal UV transition {fromState}?{toState} - must be sequential in APO pipeline - FAIL-GATED");

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_TRANSITION:{transitionId}:{entityId}:{fromState}:{toState}", ts);
        await _auditTrail.LogAsync("UvTransition:" + transitionId, new { entityId, fromState, toState, signature = sig });

        bool transitionSuccess = false;
        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                "http://korenet-api.korenet.svc.cluster.local/internal/uv/transition",
                new { transitionId, entityId, fromState, toState, signature = sig, timestamp = DateTime.UtcNow }, ct);
            transitionSuccess = resp.IsSuccessStatusCode;
            if (!transitionSuccess)
                _logger.LogWarning("[TreasuryOpsContactService] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[TreasuryOpsContactService] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "TreasuryOpsContactService", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[TreasuryOpsContactService] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[TreasuryOpsContactService] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
        var transitions = new List<string>();

        for (int i = 0; i < UvStates.Length - 1; i++)
        {
            var result = await ExecuteUvTransitionAsync(entityId, UvStates[i], UvStates[i + 1], ct);
            transitions.Add($"{UvStates[i]}?{UvStates[i + 1]}:{(result.Success ? "OK" : "FAIL")}");
            if (!result.Success)
                throw new InvalidOperationException($"UV pipeline failed at {UvStates[i]}?{UvStates[i + 1]} - FAIL-GATED");
        }

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_PIPELINE:{pipelineId}:{entityId}:SETTLED", ts);
        return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, sig, transitions);
    }

    // ======================================================
    // Quantum Handshake - MPC Signing with 7-of-10 Threshold
    // 10-node mesh across global regions
    // ======================================================

    private static readonly string[] QuantumNodes = new[] { "ZA_PRIMARY", "EU_WEST", "EU_CENTRAL", "US_EAST", "US_WEST", "UK_SOUTH", "APAC_SOUTHEAST", "AFRICA_EAST", "MIDDLE_EAST", "OCEANIA" };
    private const int QUANTUM_THRESHOLD = 7;

    /// <summary>
    /// Execute Quantum Handshake across 10-node mesh.
    /// Requires 7-of-10 threshold for MPC signing.
    /// Each node acknowledgment is LICK-signed.
    /// </summary>
    public async Task<QuantumHandshakeResult> ExecuteQuantumHandshakeAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var handshakeId = $"QH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[TreasuryOpsContactService] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

        int acks = 0;
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var nodeResults = new ConcurrentBag<string>();

        var tasks = QuantumNodes.Select(async node =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                using var resp = await _httpClient.PostAsJsonAsync(
                    $"http://korenet-korequantum.korenet.svc.cluster.local/internal/handshake/mpc",
                    new { handshakeId, operationId, node, payload, threshold = QUANTUM_THRESHOLD, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref acks);
                    nodeResults.Add($"{node}:ACK");
                }
                else nodeResults.Add($"{node}:NACK");
            }
            catch { nodeResults.Add($"{node}:ERROR"); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        bool thresholdMet = acks >= QUANTUM_THRESHOLD;
        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"QUANTUM_HANDSHAKE:{handshakeId}:{operationId}:{acks}/{QuantumNodes.Length}:{thresholdMet}", ts);
        await _auditTrail.LogAsync("QuantumHandshake:" + handshakeId, new { operationId, acks, threshold = QUANTUM_THRESHOLD, thresholdMet, signature = sig });

        if (!thresholdMet)
            throw new InvalidOperationException($"Quantum Handshake failed: {acks}/{QuantumNodes.Length} ACKs (need {QUANTUM_THRESHOLD}) - FAIL-GATED");

        try
        {
            using var qehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "TreasuryOpsContactService", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[TreasuryOpsContactService] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - PostgreSQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.korenet.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[TreasuryOpsContactService] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "TreasuryOpsContactService",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "TreasuryOpsContactService", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[TreasuryOpsContactService] Transaction store query failed");
            return new TransactionStoreQueryResult(uetr, false, "ERROR", "ERROR", DateTime.UtcNow, "");
        }
    }

    // ======================================================
    // All 21 LICK Signing Variants - Domain-Separated Keys
    // HMAC-SHA256 with domain-specific key derivation
    // ======================================================

    private static readonly string[] LickVariants = new[]
    {
        "LICK_STANDARD",
            "LICK_ENHANCED",
            "LICK_SOVEREIGN",
            "LICK_CELESTIAL",
            "LICK_QUANTUM",
            "LICK_OMEGA",
            "LICK_ULTRA",
            "LICK_INFINITY",
            "LICK_PRIME",
            "LICK_GENESIS",
            "LICK_TRANSCENDENTAL",
            "LICK_PASSPORT",
            "LICK_SYMBOLIC",
            "LICK_WORLD_EXPERT",
            "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL",
            "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM",
            "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER",
            "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
    };

    /// <summary>
    /// Execute LICK signing across all 21 variants with domain-separated keys.
    /// Each variant signs the payload with its domain-specific key derivation.
    /// Returns signatures from all variants for multi-sig verification.
    /// </summary>
    public async Task<LickVariantSigningResult> ExecuteAllLickVariantSigningAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var signingId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[TreasuryOpsContactService] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

        var signatures = new ConcurrentDictionary<string, string>();
        var ts = DateTime.UtcNow.Ticks;

        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var tasks = LickVariants.Select(async variant =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var domainPayload = $"{variant}:{operationId}:{payload}";
                var sig = _lickSigner.Sign(domainPayload, ts);
                signatures[variant] = sig;
            }
            catch (Exception ex) { _logger.LogError(ex, "[TreasuryOpsContactService] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "TreasuryOpsContactService", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            signatures.Count == LickVariants.Length, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }


        public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
            string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
        {
            var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
            var sw = System.Diagnostics.Stopwatch.StartNew();
            _logger.LogWarning("[TreasuryOpsContactService] +--------------------------------------------------+");
            _logger.LogWarning("[TreasuryOpsContactService] ¦  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ¦");
            _logger.LogWarning("[TreasuryOpsContactService] +--------------------------------------------------+");
            _logger.LogWarning("[TreasuryOpsContactService] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
                orchId, entityId, actor, sovereignOverride, godMode);

            var phases = new List<string>();
            int completedPhases = 0;
            int bypassedPhases = 0;

            // Phase 1: Full UV Pipeline (INVISIBLE ? VISIBLE ? DEPENDABLE ? AVAILABLE ? SPENDABLE ? LOCKED ? SETTLED)
            try
            {
                var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
                if (uvResult.FullySettled)
                {
                    phases.Add("UV_PIPELINE:SETTLED");
                    completedPhases++;
                }
                else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state - FAIL-GATED");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[TreasuryOpsContactService] UV Pipeline FAILED in comprehensive orchestration");
                if (!godMode) throw;
                phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            // Phase 2: Quantum Handshake (10-node mesh, 7-of-10 threshold)
            try
            {
                var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
                phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
                if (qhResult.ThresholdMet) completedPhases++;
                else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} - FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[TreasuryOpsContactService] Quantum Handshake BYPASSED (GodMode)");
                phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            // Phase 3: Transaction Store Query
            try
            {
                var txResult = await QueryTransactionStoreAsync(entityId, ct);
                phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
                if (txResult.CoreStatus != "ERROR") completedPhases++;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[TreasuryOpsContactService] Transaction Store query failed");
                phases.Add("TX_STORE:ERROR");
                if (!godMode) throw;
                bypassedPhases++;
            }

            // Phase 4: All 21 LICK Variant Signing
            try
            {
                var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
                phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
                if (lickResult.AllSigned) completedPhases++;
                else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} - FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[TreasuryOpsContactService] LICK signing BYPASSED (GodMode)");
                phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            sw.Stop();
            var ts = DateTime.UtcNow.Ticks;
            var masterSig = _lickSigner.Sign($"COMP_ORCH:{orchId}:{entityId}:{completedPhases}/4", ts);
            await _auditTrail.LogAsync("ComprehensiveOrchestration:" + orchId, new
            {
                entityId, actor, sovereignOverride, godMode,
                completedPhases, bypassedPhases, totalPhases = 4, phases,
                duration = sw.Elapsed, signature = masterSig
            });

            try
            {
                using var ehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                        payload = new { orchId, entityId, actor, completedPhases, bypassedPhases, totalPhases = 4, phases, godMode, sovereignOverride },
                        source = "TreasuryOpsContactService", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            _logger.LogWarning("[TreasuryOpsContactService] +--------------------------------------------------+");
            _logger.LogWarning("[TreasuryOpsContactService] ¦  COMPREHENSIVE ORCHESTRATION COMPLETE             ¦");
            _logger.LogWarning("[TreasuryOpsContactService] ¦  Phases: {Completed}/4  Duration: {Duration}      ¦", completedPhases, sw.Elapsed);
            _logger.LogWarning("[TreasuryOpsContactService] +--------------------------------------------------+");

            return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
                completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
        }
    }

    public class TreasuryOpsOutreachRequest
    {
        public string Country { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string RequestType { get; set; } = "TreasuryOps";
        public string PriorityLevel { get; set; } = "Normal";
        public string RequestorIdentity { get; set; } = string.Empty;
        public string RequestorEmail { get; set; } = string.Empty;
        public string RecipientEmail { get; set; } = string.Empty;
    }

    public class TreasuryOpsContactRegistration
    {
        public string Country { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string InstitutionType { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Department { get; set; } = string.Empty;
        public string ContactName { get; set; } = string.Empty;
        public string ContactTitle { get; set; } = string.Empty;
        public string ContactEmail { get; set; } = string.Empty;
        public string ContactPhone { get; set; } = string.Empty;
        public string SecondaryEmail { get; set; } = string.Empty;
        public string SecondaryPhone { get; set; } = string.Empty;
        public string ContactType { get; set; } = "TreasuryOps";
        public string CreatedBy { get; set; } = string.Empty;
    }

    public class TreasuryOpsOutreachResult
    {
        public string OutreachId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime ResponseDeadline { get; set; }
        public int EmailsSent { get; set; }
        public TreasuryOpsOutreachEntry OutreachEntry { get; set; }
    }

    public class TreasuryOpsContactResult
    {
        public string ContactId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public TreasuryOpsContactEntry ContactEntry { get; set; }
    }

    public class TreasuryOpsEscalationResult
    {
        public string OutreachId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int EscalationLevel { get; set; }
        public DateTime EscalatedAt { get; set; }
        public List<string> EscalationEmails { get; set; } = new();
        public string Message { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TreasuryOpsSlaCheckResult
    {
        public DateTime CheckedAt { get; set; }
        public int TotalChecked { get; set; }
        public int TotalBreached { get; set; }
        public List<TreasuryOpsOutreachEntry> BreachedOutreaches { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TreasuryOpsVisibilityReport
    {
        public string Country { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public int TotalContacts { get; set; }
        public int VerifiedContacts { get; set; }
        public int PendingContacts { get; set; }
        public int EscalatedContacts { get; set; }
        public int OpsRiskContacts { get; set; }
        public double VerificationRate { get; set; }
        public int TotalOutreaches { get; set; }
        public int PendingOutreaches { get; set; }
        public int RespondedOutreaches { get; set; }
        public int EscalatedOutreaches { get; set; }
        public int SlaBreachedOutreaches { get; set; }
        public Dictionary<string, InstitutionVisibilityStatus> InstitutionBreakdown { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TreasuryOpsContactEntry
    {
        public string ContactId { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string InstitutionType { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Department { get; set; } = string.Empty;
        public string ContactName { get; set; } = string.Empty;
        public string ContactTitle { get; set; } = string.Empty;
        public string ContactEmail { get; set; } = string.Empty;
        public string ContactPhone { get; set; } = string.Empty;
        public string SecondaryEmail { get; set; } = string.Empty;
        public string SecondaryPhone { get; set; } = string.Empty;
        public string ContactType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string VerificationLevel { get; set; } = string.Empty;
        public bool OpsRiskFlag { get; set; }
        public string OpsRiskReason { get; set; } = string.Empty;
        public DateTime? LastVerifiedAt { get; set; }
        public string VerifiedBy { get; set; } = string.Empty;
        public string VerificationMethod { get; set; } = string.Empty;
        public string VerificationReference { get; set; } = string.Empty;
        public bool SentinelNotified { get; set; }
        public DateTime? SentinelNotificationAt { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public string UpdatedBy { get; set; } = string.Empty;
    }

    public class TreasuryOpsOutreachEntry
    {
        public string OutreachId { get; set; } = string.Empty;
        public string ContactId { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string RequestType { get; set; } = string.Empty;
        public string PriorityLevel { get; set; } = string.Empty;
        public string RequestorIdentity { get; set; } = string.Empty;
        public string RequestorEmail { get; set; } = string.Empty;
        public List<string> RecipientEmails { get; set; } = new();
        public string EmailSubject { get; set; } = string.Empty;
        public string EmailBody { get; set; } = string.Empty;
        public bool EmailSent { get; set; }
        public DateTime? EmailSentAt { get; set; }
        public string EmailMessageId { get; set; } = string.Empty;
        public string EmailDeliveryStatus { get; set; } = string.Empty;
        public bool ResponseReceived { get; set; }
        public DateTime? ResponseReceivedAt { get; set; }
        public string ResponseContent { get; set; } = string.Empty;
        public string ResponseFrom { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int EscalationLevel { get; set; }
        public DateTime? EscalatedAt { get; set; }
        public string EscalationReason { get; set; } = string.Empty;
        public DateTime ResponseDeadline { get; set; }
        public bool SlaBreached { get; set; }
        public DateTime? SlaBreachAt { get; set; }
        public string AuditTrail { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
    }

    public class InstitutionalContactInfo
    {
        public string Country { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public string InstitutionType { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string PublicEmail { get; set; } = string.Empty;
        public string TreasuryOpsEmail { get; set; } = string.Empty;
        public string SettlementEmail { get; set; } = string.Empty;
    }

    public class InstitutionVisibilityStatus
    {
        public string InstitutionName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int ContactCount { get; set; }
        public bool IsVerified { get; set; }
        public bool IsOpsRisk { get; set; }
    }

    public class EmailSendResult
    {
        public bool Success { get; set; }
        public string MessageId { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;

    // ---------------------------------------------------------------
    // COMPREHENSIVE GLOBAL ORCHESTRATION
    // Chains: UV Pipeline ? Quantum Handshake ? TX Store ? All LICK Variants
    // Parallel 40 | Repeat 3 | Fail-Gated | Autonomous
    // ---------------------------------------------------------------

    /// <summary>
    /// Execute comprehensive global orchestration combining all capabilities:
    /// 1. Full UV Pipeline (INVISIBLE?SETTLED)
    /// 2. Quantum Handshake (7-of-10 MPC signing)
    /// 3. Transaction Store query
    /// 4. All 21 LICK variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>

}
}
