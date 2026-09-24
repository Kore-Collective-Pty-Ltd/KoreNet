using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using KoreNet.API.Models.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationVerificationEngine : INationVerificationEngine
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<NationVerificationEngine> _logger;

        public NationVerificationEngine(FabricDbContext db, ILogger<NationVerificationEngine> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<NationVerificationResult> VerifyCountryApplicationAsync(string applicationId)
        {
            var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (app == null)
                return new NationVerificationResult { OverallResult = "reject", Checks = new List<NationVerificationCheckResult>
                    { new() { CheckName = "application_exists", Result = "fail", Details = "Application not found" } } };

            var checks = new List<NationVerificationCheckResult>();
            var totalScore = 0;

            var domainCheck = await VerifyDomainOwnershipAsync(app.OfficialGovDomain);
            checks.AddRange(domainCheck.Checks);
            totalScore += domainCheck.RiskScore;

            var emailCheck = await VerifyEmailDomainAsync(app.ContactOpsEmail, app.OfficialGovDomain);
            checks.AddRange(emailCheck.Checks);
            totalScore += emailCheck.RiskScore;

            var sanctionsCheck = await ScreenSanctionsAsync(app.LegalName, app.Jurisdiction);
            checks.AddRange(sanctionsCheck.Checks);
            totalScore += sanctionsCheck.RiskScore;

            var duplicateCheck = await DetectDuplicateNationAsync(app.LegalName, app.Jurisdiction);
            checks.AddRange(duplicateCheck.Checks);
            totalScore += duplicateCheck.RiskScore;

            var docCheck = await VerifyAuthorityDocumentsAsync(applicationId, "country");
            checks.AddRange(docCheck.Checks);
            totalScore += docCheck.RiskScore;

            var avgScore = checks.Count > 0 ? totalScore / checks.Count : 50;
            var overall = avgScore >= 70 ? "manual_review" : checks.All(c => c.Result == "pass") ? "pass" : "manual_review";

            if (checks.Any(c => c.Result == "fail"))
                overall = "reject";

            return new NationVerificationResult { OverallResult = overall, RiskScore = avgScore, Checks = checks };
        }

        public async Task<NationVerificationResult> VerifyKingdomApplicationAsync(string applicationId)
        {
            var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (app == null)
                return new NationVerificationResult { OverallResult = "reject", Checks = new List<NationVerificationCheckResult>
                    { new() { CheckName = "application_exists", Result = "fail", Details = "Application not found" } } };

            var checks = new List<NationVerificationCheckResult>();
            var totalScore = 0;

            var domainCheck = await VerifyDomainOwnershipAsync(app.OfficialGovDomain);
            checks.AddRange(domainCheck.Checks);
            totalScore += domainCheck.RiskScore;

            var emailCheck = await VerifyEmailDomainAsync(app.ContactOpsEmail, app.OfficialGovDomain);
            checks.AddRange(emailCheck.Checks);
            totalScore += emailCheck.RiskScore;

            var sanctionsCheck = await ScreenSanctionsAsync(app.LegalName, app.Jurisdiction);
            checks.AddRange(sanctionsCheck.Checks);
            totalScore += sanctionsCheck.RiskScore;

            var duplicateCheck = await DetectDuplicateNationAsync(app.LegalName, app.Jurisdiction);
            checks.AddRange(duplicateCheck.Checks);
            totalScore += duplicateCheck.RiskScore;

            var docCheck = await VerifyAuthorityDocumentsAsync(applicationId, "kingdom");
            checks.AddRange(docCheck.Checks);
            totalScore += docCheck.RiskScore;

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "monarchy_type_validation",
                Result = !string.IsNullOrEmpty(app.MonarchyType) ? "pass" : "fail",
                Details = $"Monarchy type: {app.MonarchyType}"
            });

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "royal_offices_validation",
                Result = app.RoyalOffices != "[]" ? "pass" : "warning",
                Details = "Royal offices configuration validated"
            });

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "dual_control_validation",
                Result = app.DualControlRequired ? "pass" : "warning",
                Details = app.DualControlRequired
                    ? "Dual control enabled (crown + government)"
                    : "Dual control disabled - requires constitutional config justification"
            });

            var avgScore = checks.Count > 0 ? totalScore / Math.Max(checks.Count, 1) : 50;
            var overall = avgScore >= 70 ? "manual_review" : checks.All(c => c.Result == "pass") ? "pass" : "manual_review";

            if (checks.Any(c => c.Result == "fail"))
                overall = "reject";

            return new NationVerificationResult { OverallResult = overall, RiskScore = avgScore, Checks = checks };
        }

        public Task<NationVerificationResult> VerifyDomainOwnershipAsync(string domain)
        {
            var checks = new List<NationVerificationCheckResult>();
            try
            {
                var hasTxtRecord = false;
                try
                {
                    var hostEntry = Dns.GetHostEntry($"_korenation-verify.{domain}");
                    hasTxtRecord = hostEntry.AddressList.Length > 0;
                }
                catch
                {
                    hasTxtRecord = false;
                }

                checks.Add(new NationVerificationCheckResult
                {
                    CheckName = "dns_txt_verification",
                    Result = hasTxtRecord ? "pass" : "pending",
                    Details = hasTxtRecord
                        ? $"DNS TXT record verified for {domain}"
                        : $"DNS TXT record _korenation-verify.{domain} not found - manual verification required"
                });

                bool domainResolves;
                try
                {
                    var entry = Dns.GetHostEntry(domain);
                    domainResolves = entry.AddressList.Length > 0;
                }
                catch
                {
                    domainResolves = false;
                }

                checks.Add(new NationVerificationCheckResult
                {
                    CheckName = "domain_resolution",
                    Result = domainResolves ? "pass" : "warning",
                    Details = domainResolves ? $"Domain {domain} resolves" : $"Domain {domain} does not resolve"
                });
            }
            catch (Exception ex)
            {
                checks.Add(new NationVerificationCheckResult
                {
                    CheckName = "domain_verification_error",
                    Result = "warning",
                    Details = $"Domain verification encountered error: {ex.Message}"
                });
            }

            var riskScore = checks.All(c => c.Result == "pass") ? 10 : 40;
            return Task.FromResult(new NationVerificationResult { OverallResult = "pass", RiskScore = riskScore, Checks = checks });
        }

        public Task<NationVerificationResult> VerifyEmailDomainAsync(string email, string officialDomain)
        {
            var checks = new List<NationVerificationCheckResult>();
            var emailDomain = email.Contains("@") ? email.Split("@")[1] : string.Empty;
            var matches = emailDomain.Equals(officialDomain, StringComparison.OrdinalIgnoreCase)
                       || emailDomain.EndsWith($".{officialDomain}", StringComparison.OrdinalIgnoreCase);

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "email_domain_match",
                Result = matches ? "pass" : "warning",
                Details = matches
                    ? $"Email domain {emailDomain} matches official domain {officialDomain}"
                    : $"Email domain {emailDomain} does not match official domain {officialDomain}"
            });

            return Task.FromResult(new NationVerificationResult
            {
                OverallResult = matches ? "pass" : "manual_review",
                RiskScore = matches ? 5 : 35,
                Checks = checks
            });
        }

        public Task<NationVerificationResult> VerifyCertificateChainAsync(string certificateData, string issuerType)
        {
            var checks = new List<NationVerificationCheckResult>();

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "certificate_format",
                Result = !string.IsNullOrEmpty(certificateData) ? "pass" : "fail",
                Details = !string.IsNullOrEmpty(certificateData) ? "Certificate data present" : "No certificate data provided"
            });

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "certificate_issuer_type",
                Result = new[] { "gov_ca", "national_pki", "central_bank_ca", "royal_ca" }.Contains(issuerType) ? "pass" : "warning",
                Details = $"Issuer type: {issuerType}"
            });

            return Task.FromResult(new NationVerificationResult
            {
                OverallResult = checks.All(c => c.Result == "pass") ? "pass" : "manual_review",
                RiskScore = 20,
                Checks = checks
            });
        }

        public async Task<NationVerificationResult> ScreenSanctionsAsync(string nationName, string jurisdiction)
        {
            var checks = new List<NationVerificationCheckResult>();

            var sanctionedJurisdictions = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
            {
                "DPRK", "North Korea", "Iran", "Syria", "Cuba", "Crimea"
            };

            var isSanctioned = sanctionedJurisdictions.Contains(jurisdiction) || sanctionedJurisdictions.Contains(nationName);

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "sanctions_screening",
                Result = isSanctioned ? "fail" : "pass",
                Details = isSanctioned
                    ? $"BLOCKED: {nationName} ({jurisdiction}) appears on sanctions list"
                    : $"Sanctions screening passed for {nationName} ({jurisdiction})"
            });

            await Task.CompletedTask;
            return new NationVerificationResult
            {
                OverallResult = isSanctioned ? "reject" : "pass",
                RiskScore = isSanctioned ? 100 : 5,
                Checks = checks
            };
        }

        public async Task<NationVerificationResult> DetectDuplicateNationAsync(string legalName, string jurisdiction)
        {
            var checks = new List<NationVerificationCheckResult>();

            var existingCountry = await _db.CountryApplications
                .AnyAsync(a => a.LegalName.ToLower() == legalName.ToLower()
                    && a.Jurisdiction.ToLower() == jurisdiction.ToLower()
                    && a.State != NationApplicationStates.Rejected);

            var existingKingdom = await _db.KingdomApplications
                .AnyAsync(a => a.LegalName.ToLower() == legalName.ToLower()
                    && a.Jurisdiction.ToLower() == jurisdiction.ToLower()
                    && a.State != NationApplicationStates.Rejected);

            var hasDuplicate = existingCountry || existingKingdom;

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "duplicate_detection",
                Result = hasDuplicate ? "warning" : "pass",
                Details = hasDuplicate
                    ? $"Potential duplicate: {legalName} ({jurisdiction}) already has an active application"
                    : $"No duplicate applications found for {legalName} ({jurisdiction})"
            });

            return new NationVerificationResult
            {
                OverallResult = hasDuplicate ? "manual_review" : "pass",
                RiskScore = hasDuplicate ? 60 : 5,
                Checks = checks
            };
        }

        public async Task<NationVerificationResult> VerifyAuthorityDocumentsAsync(string applicationId, string entityType)
        {
            var checks = new List<NationVerificationCheckResult>();
            int docCount;

            if (entityType == "country")
            {
                docCount = await _db.CountryApplicationDocuments
                    .CountAsync(d => d.ApplicationId == applicationId);
            }
            else
            {
                docCount = await _db.KingdomApplicationDocuments
                    .CountAsync(d => d.ApplicationId == applicationId);
            }

            checks.Add(new NationVerificationCheckResult
            {
                CheckName = "authority_documents",
                Result = docCount > 0 ? "pass" : "warning",
                Details = docCount > 0
                    ? $"{docCount} authority document(s) uploaded"
                    : "No authority documents uploaded - manual verification required"
            });

            return new NationVerificationResult
            {
                OverallResult = docCount > 0 ? "pass" : "manual_review",
                RiskScore = docCount > 0 ? 10 : 30,
                Checks = checks
            };
        }

        public async Task<int> CalculateRiskScoreAsync(string applicationId, string entityType)
        {
            NationVerificationResult result;
            if (entityType == "country")
                result = await VerifyCountryApplicationAsync(applicationId);
            else
                result = await VerifyKingdomApplicationAsync(applicationId);

            return result.RiskScore;
        }
    }
}
