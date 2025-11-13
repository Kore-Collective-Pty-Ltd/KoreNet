using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public class UccFilingVerificationService : IUccFilingVerificationService
    {
        private readonly ILogger<UccFilingVerificationService> _logger;
        private readonly ICISVerificationService _cisService;
        private readonly IAuditTrail _auditTrail;
        private readonly List<UccFilingRecord> _filings; // In-memory store for now
        private readonly string _storageBasePath;
        
        public UccFilingVerificationService(
            ILogger<UccFilingVerificationService> logger,
            ICISVerificationService cisService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _cisService = cisService;
            _auditTrail = auditTrail;
            _filings = new List<UccFilingRecord>();
            _storageBasePath = Path.Combine(AppContext.BaseDirectory, "ucc_filings");
            Directory.CreateDirectory(_storageBasePath);
        }
        
        public async Task<UccFilingValidationResult> ValidateUccFilingAsync(string filingId)
        {
            try
            {
                _logger.LogInformation("Validating UCC filing {FilingId}", filingId);
                
                var filing = await GetUccFilingByIdAsync(filingId);
                if (filing == null)
                {
                    return new UccFilingValidationResult
                    {
                        IsValid = false,
                        ValidationStatus = "NOT_FOUND",
                        ValidationIssues = new List<string> { "UCC filing not found" },
                        RecommendedAction = "REJECT"
                    };
                }
                
                var issues = new List<string>();
                
                var statusResult = await CheckFilingStatusAsync(filingId);
                if (!statusResult.IsActive)
                {
                    issues.Add($"Filing is not active: {statusResult.Status}");
                }
                
                if (statusResult.IsExpired)
                {
                    issues.Add($"Filing has expired on {statusResult.ExpiryDate:yyyy-MM-dd}");
                }
                
                if (statusResult.DaysUntilExpiry > 0 && statusResult.DaysUntilExpiry < 90)
                {
                    issues.Add($"Filing will expire in {statusResult.DaysUntilExpiry} days");
                }
                
                if (string.IsNullOrEmpty(filing.FilingNumber))
                    issues.Add("Missing filing number");
                
                if (string.IsNullOrEmpty(filing.DebtorName))
                    issues.Add("Missing debtor name");
                
                if (string.IsNullOrEmpty(filing.SecuredPartyName))
                    issues.Add("Missing secured party name");
                
                if (string.IsNullOrEmpty(filing.CollateralDescription))
                    issues.Add("Missing collateral description");
                
                if (string.IsNullOrEmpty(filing.PdfDocumentHash))
                    issues.Add("Missing PDF document hash");
                
                if (filing.CollateralValue > 10_000_000_000_000m) // > 10 trillion
                {
                    issues.Add("Extremely high collateral value requires manual review");
                }
                
                bool cisNameMatched = filing.CisNameMatchScore.HasValue && filing.CisNameMatchScore.Value >= 0.8;
                if (filing.CisNameMatchScore.HasValue && filing.CisNameMatchScore.Value < 0.8)
                {
                    issues.Add($"Low CIS name match score: {filing.CisNameMatchScore.Value:P0}");
                }
                
                string validationStatus;
                string recommendedAction;
                
                if (issues.Count == 0)
                {
                    validationStatus = "VALID";
                    recommendedAction = "APPROVE";
                }
                else if (issues.Any(i => i.Contains("expired") || i.Contains("not active")))
                {
                    validationStatus = "INVALID";
                    recommendedAction = "REJECT";
                }
                else
                {
                    validationStatus = "REQUIRES_REVIEW";
                    recommendedAction = "MANUAL_REVIEW";
                }
                
                var result = new UccFilingValidationResult
                {
                    IsValid = validationStatus == "VALID",
                    ValidationStatus = validationStatus,
                    ValidationIssues = issues,
                    IsActive = statusResult.IsActive,
                    IsExpired = statusResult.IsExpired,
                    CisNameMatched = cisNameMatched,
                    CisNameMatchScore = filing.CisNameMatchScore,
                    RecommendedAction = recommendedAction,
                    ValidationTimestamp = DateTime.UtcNow
                };
                
                await _auditTrail.LogComplianceEventAsync("UCC_FILING_VALIDATION", new
                {
                    filingId,
                    filingNumber = filing.FilingNumber,
                    validationStatus,
                    isValid = result.IsValid,
                    issueCount = issues.Count,
                    recommendedAction,
                    timestamp = DateTime.UtcNow
                });
                
                _logger.LogInformation(
                    "UCC filing {FilingId} validation completed: {ValidationStatus} with {IssueCount} issues",
                    filingId, validationStatus, issues.Count);
                
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate UCC filing {FilingId}", filingId);
                throw;
            }
        }
        
        public async Task<UccFilingRecord> AttachUccFilingToVaultAsync(
            string vaultId, 
            UccFilingMetadata filingMetadata, 
            byte[] pdfContent, 
            string createdBy)
        {
            try
            {
                _logger.LogInformation("Attaching UCC filing to vault {VaultId}", vaultId);
                
                string pdfHash;
                using (var sha256 = SHA256.Create())
                {
                    var hashBytes = sha256.ComputeHash(pdfContent);
                    pdfHash = BitConverter.ToString(hashBytes).Replace("-", "").ToLowerInvariant();
                }
                
                var fileName = $"UCC_{filingMetadata.FilingNumber}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
                var filePath = Path.Combine(_storageBasePath, fileName);
                await File.WriteAllBytesAsync(filePath, pdfContent);
                
                var expiryDate = filingMetadata.ExpiryDate ?? filingMetadata.FilingDate.AddYears(5);
                
                var filing = new UccFilingRecord
                {
                    Id = Guid.NewGuid().ToString(),
                    VaultId = vaultId,
                    FilingNumber = filingMetadata.FilingNumber,
                    FilingDate = filingMetadata.FilingDate,
                    Jurisdiction = filingMetadata.Jurisdiction,
                    StateCode = filingMetadata.StateCode,
                    DebtorName = filingMetadata.DebtorName,
                    DebtorAddress = filingMetadata.DebtorAddress,
                    SecuredPartyName = filingMetadata.SecuredPartyName,
                    SecuredPartyAddress = filingMetadata.SecuredPartyAddress,
                    AssigneeName = filingMetadata.AssigneeName,
                    CollateralDescription = filingMetadata.CollateralDescription,
                    CollateralValue = filingMetadata.CollateralValue,
                    Currency = filingMetadata.Currency,
                    M1Value = filingMetadata.M1Value,
                    M0Value = filingMetadata.M0Value,
                    M00Value = filingMetadata.M00Value,
                    PdfDocumentHash = pdfHash,
                    PdfDocumentPath = filePath,
                    Status = "ACTIVE",
                    ExpiryDate = expiryDate,
                    VerificationUrl = filingMetadata.VerificationUrl,
                    ContactName = filingMetadata.ContactName,
                    ContactEmail = filingMetadata.ContactEmail,
                    ContactPhone = filingMetadata.ContactPhone,
                    Purpose = filingMetadata.Purpose,
                    FilingType = filingMetadata.FilingType,
                    VerificationStatus = "SELF_DECLARED",
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow,
                    CreatedBy = createdBy
                };
                
                _filings.Add(filing);
                
                await _auditTrail.LogComplianceEventAsync("UCC_FILING_ATTACHED", new
                {
                    filingId = filing.Id,
                    vaultId,
                    filingNumber = filing.FilingNumber,
                    jurisdiction = filing.Jurisdiction,
                    collateralValue = filing.CollateralValue,
                    currency = filing.Currency,
                    pdfHash,
                    createdBy,
                    timestamp = DateTime.UtcNow
                });
                
                _logger.LogInformation(
                    "Successfully attached UCC filing {FilingNumber} to vault {VaultId}",
                    filing.FilingNumber, vaultId);
                
                return filing;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to attach UCC filing to vault {VaultId}", vaultId);
                throw;
            }
        }
        
        public async Task<List<UccFilingRecord>> GetUccFilingsByVaultIdAsync(string vaultId)
        {
            return await Task.FromResult(_filings.Where(f => f.VaultId == vaultId).ToList());
        }
        
        public async Task<UccFilingRecord?> GetUccFilingByIdAsync(string filingId)
        {
            return await Task.FromResult(_filings.FirstOrDefault(f => f.Id == filingId));
        }
        
        public async Task<CollateralRelevanceResult> VerifyCollateralRelevanceAsync(
            string filingId, 
            decimal transactionAmount, 
            string transactionCurrency)
        {
            try
            {
                var filing = await GetUccFilingByIdAsync(filingId);
                if (filing == null)
                {
                    return new CollateralRelevanceResult
                    {
                        IsRelevant = false,
                        RelevanceStatus = "FILING_NOT_FOUND",
                        RecommendedAction = "REJECT"
                    };
                }
                
                var notes = new List<string>();
                
                if (filing.Currency != transactionCurrency)
                {
                    notes.Add($"Currency mismatch: Filing is {filing.Currency}, transaction is {transactionCurrency}");
                }
                
                decimal coverageRatio = 0;
                if (transactionAmount > 0)
                {
                    coverageRatio = filing.CollateralValue / transactionAmount;
                }
                
                bool coverageAdequate = coverageRatio >= 1.0m;
                if (!coverageAdequate)
                {
                    notes.Add($"Insufficient collateral coverage: {coverageRatio:P0}");
                }
                
                var description = filing.CollateralDescription.ToLowerInvariant();
                bool mentionsRelevantAssets = 
                    description.Contains("deposit account") ||
                    description.Contains("payment") ||
                    description.Contains("monetary") ||
                    description.Contains("currency") ||
                    description.Contains("wallet") ||
                    description.Contains("all assets") ||
                    description.Contains("all lawful purposes");
                
                if (!mentionsRelevantAssets)
                {
                    notes.Add("Collateral description may not cover payment/deposit accounts");
                }
                
                string relevanceStatus;
                string recommendedAction;
                bool isRelevant;
                
                if (coverageAdequate && mentionsRelevantAssets)
                {
                    relevanceStatus = "RELEVANT";
                    recommendedAction = "APPROVE";
                    isRelevant = true;
                }
                else if (!coverageAdequate)
                {
                    relevanceStatus = "INSUFFICIENT_COVERAGE";
                    recommendedAction = "MANUAL_REVIEW";
                    isRelevant = false;
                }
                else
                {
                    relevanceStatus = "REQUIRES_REVIEW";
                    recommendedAction = "MANUAL_REVIEW";
                    isRelevant = true;
                }
                
                return new CollateralRelevanceResult
                {
                    IsRelevant = isRelevant,
                    RelevanceStatus = relevanceStatus,
                    CoverageAdequate = coverageAdequate,
                    CoverageRatio = coverageRatio,
                    RelevanceNotes = notes,
                    RecommendedAction = recommendedAction
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify collateral relevance for filing {FilingId}", filingId);
                throw;
            }
        }
        
        public async Task<FilingStatusResult> CheckFilingStatusAsync(string filingId)
        {
            var filing = await GetUccFilingByIdAsync(filingId);
            if (filing == null)
            {
                return new FilingStatusResult
                {
                    Status = "NOT_FOUND",
                    IsActive = false,
                    IsExpired = false,
                    StatusNotes = new List<string> { "Filing not found" }
                };
            }
            
            var now = DateTime.UtcNow;
            bool isExpired = filing.ExpiryDate.HasValue && filing.ExpiryDate.Value < now;
            int daysUntilExpiry = filing.ExpiryDate.HasValue 
                ? (int)(filing.ExpiryDate.Value - now).TotalDays 
                : int.MaxValue;
            
            var notes = new List<string>();
            if (isExpired)
            {
                notes.Add($"Filing expired on {filing.ExpiryDate:yyyy-MM-dd}");
            }
            else if (daysUntilExpiry < 90)
            {
                notes.Add($"Filing will expire in {daysUntilExpiry} days");
            }
            
            if (filing.Status != "ACTIVE")
            {
                notes.Add($"Filing status is {filing.Status}");
            }
            
            return new FilingStatusResult
            {
                Status = filing.Status,
                IsActive = filing.Status == "ACTIVE" && !isExpired,
                IsExpired = isExpired,
                ExpiryDate = filing.ExpiryDate,
                DaysUntilExpiry = daysUntilExpiry,
                StatusNotes = notes
            };
        }
        
        public async Task<NameMatchResult> PerformCisNameMatchingAsync(
            string filingId, 
            string entityRegistrationNumber)
        {
            try
            {
                var filing = await GetUccFilingByIdAsync(filingId);
                if (filing == null)
                {
                    return new NameMatchResult
                    {
                        IsMatch = false,
                        MatchScore = 0.0,
                        MatchStatus = "FILING_NOT_FOUND",
                        RecommendedAction = "REJECT"
                    };
                }
                
                var cisData = await _cisService.GetCISDataAsync(entityRegistrationNumber);
                if (cisData == null)
                {
                    return new NameMatchResult
                    {
                        IsMatch = false,
                        MatchScore = 0.0,
                        MatchStatus = "CIS_NOT_FOUND",
                        UccName = filing.AssigneeName,
                        RecommendedAction = "MANUAL_REVIEW",
                        MatchNotes = new List<string> { "CIS data not found for entity" }
                    };
                }
                
                var uccName = NormalizeName(filing.AssigneeName);
                var cisName = NormalizeName(cisData.CorporationName);
                
                double matchScore = CalculateNameSimilarity(uccName, cisName);
                
                var notes = new List<string>();
                string matchStatus;
                string recommendedAction;
                bool isMatch;
                
                if (matchScore >= 0.9)
                {
                    matchStatus = "STRONG_MATCH";
                    recommendedAction = "APPROVE";
                    isMatch = true;
                }
                else if (matchScore >= 0.7)
                {
                    matchStatus = "PROBABLE_MATCH";
                    recommendedAction = "APPROVE";
                    isMatch = true;
                    notes.Add("Name similarity is good but not exact");
                }
                else if (matchScore >= 0.5)
                {
                    matchStatus = "WEAK_MATCH";
                    recommendedAction = "MANUAL_REVIEW";
                    isMatch = false;
                    notes.Add("Low name similarity - manual review required");
                }
                else
                {
                    matchStatus = "NO_MATCH";
                    recommendedAction = "MANUAL_REVIEW";
                    isMatch = false;
                    notes.Add("Names do not match - manual verification required");
                }
                
                filing.CisNameMatchScore = matchScore;
                filing.UpdatedAt = DateTime.UtcNow;
                
                await _auditTrail.LogComplianceEventAsync("UCC_CIS_NAME_MATCH", new
                {
                    filingId,
                    entityRegistrationNumber,
                    uccName = filing.AssigneeName,
                    cisName = cisData.CorporationName,
                    matchScore,
                    matchStatus,
                    timestamp = DateTime.UtcNow
                });
                
                return new NameMatchResult
                {
                    IsMatch = isMatch,
                    MatchScore = matchScore,
                    MatchStatus = matchStatus,
                    UccName = filing.AssigneeName,
                    CisName = cisData.CorporationName,
                    RecommendedAction = recommendedAction,
                    MatchNotes = notes
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to perform CIS name matching for filing {FilingId}", filingId);
                throw;
            }
        }
        
        public async Task<UccFilingRecord> UpdateVerificationStatusAsync(
            string filingId, 
            string verificationStatus, 
            string notes)
        {
            var filing = await GetUccFilingByIdAsync(filingId);
            if (filing == null)
            {
                throw new KeyNotFoundException($"UCC filing {filingId} not found");
            }
            
            filing.VerificationStatus = verificationStatus;
            filing.ComplianceNotes = notes;
            filing.UpdatedAt = DateTime.UtcNow;
            
            await _auditTrail.LogComplianceEventAsync("UCC_VERIFICATION_STATUS_UPDATED", new
            {
                filingId,
                verificationStatus,
                notes,
                timestamp = DateTime.UtcNow
            });
            
            return filing;
        }
        
        private string NormalizeName(string name)
        {
            if (string.IsNullOrEmpty(name))
                return string.Empty;
            
            var normalized = name.ToLowerInvariant()
                .Replace("pty ltd", "")
                .Replace("ltd", "")
                .Replace("inc", "")
                .Replace("llc", "")
                .Replace("l.p.b.c.", "")
                .Replace("lpbc", "")
                .Replace(".", "")
                .Replace(",", "")
                .Replace("-", " ")
                .Trim();
            
            while (normalized.Contains("  "))
                normalized = normalized.Replace("  ", " ");
            
            return normalized;
        }
        
        private double CalculateNameSimilarity(string name1, string name2)
        {
            if (string.IsNullOrEmpty(name1) || string.IsNullOrEmpty(name2))
                return 0.0;
            
            if (name1 == name2)
                return 1.0;
            
            if (name1.Contains(name2) || name2.Contains(name1))
                return 0.85;
            
            int distance = LevenshteinDistance(name1, name2);
            int maxLength = Math.Max(name1.Length, name2.Length);
            double similarity = 1.0 - ((double)distance / maxLength);
            
            return Math.Max(0.0, similarity);
        }
        
        private int LevenshteinDistance(string s1, string s2)
        {
            int[,] d = new int[s1.Length + 1, s2.Length + 1];
            
            for (int i = 0; i <= s1.Length; i++)
                d[i, 0] = i;
            
            for (int j = 0; j <= s2.Length; j++)
                d[0, j] = j;
            
            for (int j = 1; j <= s2.Length; j++)
            {
                for (int i = 1; i <= s1.Length; i++)
                {
                    int cost = (s1[i - 1] == s2[j - 1]) ? 0 : 1;
                    d[i, j] = Math.Min(
                        Math.Min(d[i - 1, j] + 1, d[i, j - 1] + 1),
                        d[i - 1, j - 1] + cost);
                }
            }
            
            return d[s1.Length, s2.Length];
        }
    }
}
