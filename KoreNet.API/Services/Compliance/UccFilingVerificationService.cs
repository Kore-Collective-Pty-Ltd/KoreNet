using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Compliance
{
    public class UccFilingVerificationService : IUccFilingVerificationService
    {
        private readonly ILogger<UccFilingVerificationService> _logger;
        private readonly FabricDbContext _dbContext;
        private readonly ICISVerificationService _cisService;
        private readonly IAuditTrail _auditTrail;

        public UccFilingVerificationService(
            ILogger<UccFilingVerificationService> logger,
            FabricDbContext dbContext,
            ICISVerificationService cisService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _dbContext = dbContext;
            _cisService = cisService;
            _auditTrail = auditTrail;
        }

        public async Task<UccFilingDto> AttachUccFilingToVaultAsync(
            string vaultId,
            UccFilingMetadata filingMetadata,
            byte[] pdfContent,
            string createdBy)
        {
            try
            {
                var pdfHash = ComputeSha256Hash(pdfContent);
                var pdfPath = $"/ucc-filings/{vaultId}/{filingMetadata.FilingNumber}.pdf";

                var record = new UccFilingRecord
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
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
                    ExpiryDate = filingMetadata.ExpiryDate,
                    VerificationUrl = filingMetadata.VerificationUrl,
                    ContactName = filingMetadata.ContactName,
                    ContactEmail = filingMetadata.ContactEmail,
                    ContactPhone = filingMetadata.ContactPhone,
                    Purpose = filingMetadata.Purpose,
                    FilingType = filingMetadata.FilingType,
                    PdfDocumentHash = pdfHash,
                    PdfDocumentPath = pdfPath,
                    Status = "ACTIVE",
                    VerificationStatus = "SELF_DECLARED",
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow,
                    CreatedBy = createdBy
                };

                _dbContext.UccFilings.Add(record);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogComplianceEventAsync("UCC_FILING_ATTACHED", new
                {
                    filingId = record.Id,
                    vaultId,
                    filingNumber = filingMetadata.FilingNumber,
                    jurisdiction = filingMetadata.Jurisdiction,
                    collateralValue = filingMetadata.CollateralValue,
                    currency = filingMetadata.Currency,
                    createdBy
                });

                return MapToDto(record);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to attach UCC filing to vault {VaultId}", vaultId);
                throw;
            }
        }

        public async Task<List<UccFilingDto>> GetUccFilingsByVaultIdAsync(string vaultId)
        {
            try
            {
                var records = await _dbContext.UccFilings
                    .Where(f => f.VaultId == vaultId)
                    .OrderByDescending(f => f.CreatedAt)
                    .ToListAsync();

                return records.Select(MapToDto).ToList();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get UCC filings for vault {VaultId}", vaultId);
                throw;
            }
        }

        public async Task<UccFilingDto?> GetUccFilingByIdAsync(string filingId)
        {
            try
            {
                var filingGuid = Guid.TryParse(filingId, out var parsedGuid) ? parsedGuid : Guid.Empty;
                var record = await _dbContext.UccFilings
                    .FirstOrDefaultAsync(f => f.Id == filingGuid);

                return record != null ? MapToDto(record) : null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get UCC filing {FilingId}", filingId);
                throw;
            }
        }

        public async Task<UccFilingValidationResult> ValidateUccFilingAsync(string filingId)
        {
            try
            {
                var filingGuid = Guid.TryParse(filingId, out var parsedGuid) ? parsedGuid : Guid.Empty;
                var filing = await _dbContext.UccFilings.FirstOrDefaultAsync(f => f.Id == filingGuid);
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
                var isExpired = filing.ExpiryDate.HasValue && filing.ExpiryDate.Value < DateTime.UtcNow;
                var isActive = filing.Status == "ACTIVE" && !isExpired;

                if (isExpired) issues.Add("Filing has expired");
                if (filing.Status != "ACTIVE") issues.Add($"Filing status is {filing.Status}");
                if (string.IsNullOrEmpty(filing.CollateralDescription)) issues.Add("Missing collateral description");

                return new UccFilingValidationResult
                {
                    IsValid = isActive && issues.Count == 0,
                    ValidationStatus = isActive && issues.Count == 0 ? "VALID" : "INVALID",
                    ValidationIssues = issues,
                    IsActive = isActive,
                    IsExpired = isExpired,
                    RecommendedAction = isActive && issues.Count == 0 ? "APPROVE" : "REVIEW"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate UCC filing {FilingId}", filingId);
                throw;
            }
        }

        public async Task<CollateralRelevanceResult> VerifyCollateralRelevanceAsync(
            string filingId,
            decimal transactionAmount,
            string transactionCurrency)
        {
            try
            {
                var filingGuid = Guid.TryParse(filingId, out var parsedGuid) ? parsedGuid : Guid.Empty;
                var filing = await _dbContext.UccFilings.FirstOrDefaultAsync(f => f.Id == filingGuid);
                if (filing == null)
                {
                    return new CollateralRelevanceResult
                    {
                        IsRelevant = false,
                        RelevanceStatus = "FILING_NOT_FOUND",
                        CoverageAdequate = false,
                        CoverageRatio = 0,
                        RecommendedAction = "REJECT"
                    };
                }

                var coverageRatio = filing.CollateralValue > 0 ? transactionAmount / filing.CollateralValue : 0;
                var isAdequate = coverageRatio <= 1.0m;

                return new CollateralRelevanceResult
                {
                    IsRelevant = true,
                    RelevanceStatus = isAdequate ? "ADEQUATE" : "INSUFFICIENT",
                    CoverageAdequate = isAdequate,
                    CoverageRatio = coverageRatio,
                    RecommendedAction = isAdequate ? "APPROVE" : "REVIEW"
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
            try
            {
                var filingGuid = Guid.TryParse(filingId, out var parsedGuid) ? parsedGuid : Guid.Empty;
                var filing = await _dbContext.UccFilings.FirstOrDefaultAsync(f => f.Id == filingGuid);
                if (filing == null)
                {
                    return new FilingStatusResult
                    {
                        Status = "NOT_FOUND",
                        IsActive = false,
                        IsExpired = false,
                        DaysUntilExpiry = 0
                    };
                }

                var isExpired = filing.ExpiryDate.HasValue && filing.ExpiryDate.Value < DateTime.UtcNow;
                var daysUntilExpiry = filing.ExpiryDate.HasValue
                    ? (int)(filing.ExpiryDate.Value - DateTime.UtcNow).TotalDays
                    : int.MaxValue;

                return new FilingStatusResult
                {
                    Status = filing.Status,
                    IsActive = filing.Status == "ACTIVE" && !isExpired,
                    IsExpired = isExpired,
                    ExpiryDate = filing.ExpiryDate,
                    DaysUntilExpiry = daysUntilExpiry
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to check filing status for {FilingId}", filingId);
                throw;
            }
        }

        public async Task<NameMatchResult> PerformCisNameMatchingAsync(string filingId, string entityRegistrationNumber)
        {
            try
            {
                var filingGuid = Guid.TryParse(filingId, out var parsedGuid) ? parsedGuid : Guid.Empty;
                var filing = await _dbContext.UccFilings.FirstOrDefaultAsync(f => f.Id == filingGuid);
                if (filing == null)
                {
                    return new NameMatchResult
                    {
                        IsMatch = false,
                        MatchScore = 0,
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
                        MatchScore = 0,
                        MatchStatus = "CIS_NOT_FOUND",
                        UccName = filing.AssigneeName,
                        RecommendedAction = "MANUAL_REVIEW"
                    };
                }

                var matchScore = ComputeLevenshteinSimilarity(
                    NormalizeName(filing.AssigneeName),
                    NormalizeName(cisData.CorporationName));

                var isMatch = matchScore >= 0.8;

                return new NameMatchResult
                {
                    IsMatch = isMatch,
                    MatchScore = matchScore,
                    MatchStatus = isMatch ? "MATCHED" : "NO_MATCH",
                    UccName = filing.AssigneeName,
                    CisName = cisData.CorporationName,
                    RecommendedAction = isMatch ? "APPROVE" : "MANUAL_REVIEW"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to perform CIS name matching for filing {FilingId}", filingId);
                throw;
            }
        }

        public async Task<UccFilingDto> UpdateVerificationStatusAsync(
            string filingId,
            string verificationStatus,
            string notes)
        {
            try
            {
                var filingGuid = Guid.TryParse(filingId, out var parsedGuid) ? parsedGuid : Guid.Empty;
                var filing = await _dbContext.UccFilings.FirstOrDefaultAsync(f => f.Id == filingGuid);
                if (filing == null)
                {
                    throw new InvalidOperationException($"UCC filing {filingId} not found");
                }

                filing.VerificationStatus = verificationStatus;
                filing.ComplianceNotes = notes;
                filing.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogComplianceEventAsync("UCC_FILING_VERIFICATION_UPDATED", new
                {
                    filingId,
                    verificationStatus,
                    notes
                });

                return MapToDto(filing);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update verification status for filing {FilingId}", filingId);
                throw;
            }
        }

        private static UccFilingDto MapToDto(UccFilingRecord record)
        {
            return new UccFilingDto
            {
                Id = record.Id.ToString(),
                VaultId = record.VaultId,
                FilingNumber = record.FilingNumber,
                FilingDate = record.FilingDate,
                Jurisdiction = record.Jurisdiction,
                StateCode = record.StateCode,
                DebtorName = record.DebtorName,
                DebtorAddress = record.DebtorAddress,
                SecuredPartyName = record.SecuredPartyName,
                SecuredPartyAddress = record.SecuredPartyAddress,
                AssigneeName = record.AssigneeName,
                CollateralDescription = record.CollateralDescription,
                CollateralValue = record.CollateralValue,
                Currency = record.Currency,
                M1Value = record.M1Value,
                M0Value = record.M0Value,
                M00Value = record.M00Value,
                PdfDocumentHash = record.PdfDocumentHash,
                PdfDocumentPath = record.PdfDocumentPath,
                Status = record.Status,
                ExpiryDate = record.ExpiryDate,
                VerificationUrl = record.VerificationUrl,
                ContactName = record.ContactName,
                ContactEmail = record.ContactEmail,
                ContactPhone = record.ContactPhone,
                Purpose = record.Purpose,
                FilingType = record.FilingType,
                VerificationStatus = record.VerificationStatus,
                CisNameMatchScore = record.CisNameMatchScore ?? 0,
                ComplianceNotes = record.ComplianceNotes,
                CreatedAt = record.CreatedAt,
                UpdatedAt = record.UpdatedAt,
                CreatedBy = record.CreatedBy
            };
        }

        private static string ComputeSha256Hash(byte[] data)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(data);
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }

        private static string NormalizeName(string name)
        {
            return name.ToUpperInvariant()
                .Replace(".", "")
                .Replace(",", "")
                .Replace("PTY", "")
                .Replace("LTD", "")
                .Replace("LIMITED", "")
                .Replace("INC", "")
                .Replace("INCORPORATED", "")
                .Trim();
        }

        private static double ComputeLevenshteinSimilarity(string s1, string s2)
        {
            if (string.IsNullOrEmpty(s1) || string.IsNullOrEmpty(s2)) return 0;
            if (s1 == s2) return 1.0;

            var distance = ComputeLevenshteinDistance(s1, s2);
            var maxLength = Math.Max(s1.Length, s2.Length);
            return 1.0 - ((double)distance / maxLength);
        }

        private static int ComputeLevenshteinDistance(string s1, string s2)
        {
            var matrix = new int[s1.Length + 1, s2.Length + 1];

            for (int i = 0; i <= s1.Length; i++) matrix[i, 0] = i;
            for (int j = 0; j <= s2.Length; j++) matrix[0, j] = j;

            for (int i = 1; i <= s1.Length; i++)
            {
                for (int j = 1; j <= s2.Length; j++)
                {
                    var cost = s1[i - 1] == s2[j - 1] ? 0 : 1;
                    matrix[i, j] = Math.Min(
                        Math.Min(matrix[i - 1, j] + 1, matrix[i, j - 1] + 1),
                        matrix[i - 1, j - 1] + cost);
                }
            }

            return matrix[s1.Length, s2.Length];
        }
    }
}
