using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Compliance Service - Version 7.7.7
    /// Handles compliance checks and legal hold management.
    /// Part of the Omega Prompt Foundational Invariants Layer.
    /// </summary>
    public class ComplianceService : IComplianceService
    {
        private readonly ILogger<ComplianceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, LegalHoldResult> _legalHolds;
        private readonly Dictionary<string, ComplianceCheckResult> _complianceChecks;

        public ComplianceService(
            ILogger<ComplianceService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _legalHolds = new Dictionary<string, LegalHoldResult>();
            _complianceChecks = new Dictionary<string, ComplianceCheckResult>();
        }

        public async Task<ComplianceCheckResult> PerformComplianceCheckAsync(
            ComplianceCheckRequest request,
            CancellationToken ct = default)
        {
            var result = new ComplianceCheckResult
            {
                CheckId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                KoreId = request.KoreId,
                CheckType = request.CheckType,
                CheckedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("COMPLIANCE: Performing {CheckType} check for {KoreId}",
                    request.CheckType, request.KoreId);

                // Perform compliance checks
                result.Findings = new List<string>();
                result.RequiredActions = new List<string>();

                // AML Check
                var amlPassed = await PerformAMLCheckAsync(request, ct);
                if (!amlPassed)
                {
                    result.Findings.Add("AML screening flagged for review");
                    result.RequiredActions.Add("Manual AML review required");
                }

                // KYC Check
                var kycPassed = await PerformKYCCheckAsync(request, ct);
                if (!kycPassed)
                {
                    result.Findings.Add("KYC verification incomplete");
                    result.RequiredActions.Add("Complete KYC verification");
                }

                // Sanctions Check
                var sanctionsPassed = await PerformSanctionsCheckAsync(request, ct);
                if (!sanctionsPassed)
                {
                    result.Findings.Add("Sanctions screening flagged");
                    result.RequiredActions.Add("Sanctions review required");
                }

                // High-value transaction check
                if (request.Amount >= 150_000_000)
                {
                    result.Findings.Add("High-value transaction requires multi-signature approval");
                    result.RequiredActions.Add("Obtain multi-signature approval (General Benjii, BW Maiden Governor)");
                }

                result.IsCompliant = result.RequiredActions.Count == 0;
                result.Status = result.IsCompliant ? "COMPLIANT" : "REQUIRES_ACTION";
                result.Success = true;

                // Store check result
                _complianceChecks[result.CheckId] = result;

                await _auditTrail.LogAsync("ComplianceCheckPerformed", new
                {
                    result.CheckId,
                    result.KoreId,
                    result.CheckType,
                    result.IsCompliant,
                    result.Status,
                    FindingsCount = result.Findings.Count,
                    RequiredActionsCount = result.RequiredActions.Count
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMPLIANCE: Failed to perform check for {KoreId}", request.KoreId);
                result.Success = false;
                result.IsCompliant = false;
                result.Status = "ERROR";
                return result;
            }
        }

        public async Task<LegalHoldResult> PlaceLegalHoldAsync(
            LegalHoldRequest request,
            CancellationToken ct = default)
        {
            var result = new LegalHoldResult
            {
                HoldId = $"HOLD-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                KoreId = request.KoreId,
                VaultId = request.VaultId,
                HoldType = request.HoldType,
                Reason = request.Reason,
                PlacedBy = request.PlacedBy,
                PlacedAt = DateTime.UtcNow,
                ExpiresAt = request.ExpiresAt,
                IsActive = true,
                Status = "ACTIVE",
                Success = true
            };

            try
            {
                _logger.LogWarning("COMPLIANCE: Placing legal hold on {KoreId}. Type: {HoldType}, Reason: {Reason}",
                    request.KoreId, request.HoldType, request.Reason);

                // Store legal hold
                _legalHolds[result.HoldId] = result;

                await _auditTrail.LogAsync("LegalHoldPlaced", new
                {
                    result.HoldId,
                    result.KoreId,
                    result.VaultId,
                    result.HoldType,
                    result.Reason,
                    result.PlacedBy,
                    result.PlacedAt,
                    result.ExpiresAt
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMPLIANCE: Failed to place legal hold on {KoreId}", request.KoreId);
                result.Success = false;
                result.IsActive = false;
                result.Status = "ERROR";
                return result;
            }
        }

        public async Task<LegalHoldResult> RemoveLegalHoldAsync(
            string holdId,
            string removedBy,
            string reason,
            CancellationToken ct = default)
        {
            if (!_legalHolds.TryGetValue(holdId, out var hold))
            {
                return new LegalHoldResult
                {
                    HoldId = holdId,
                    Status = "NOT_FOUND",
                    Success = false
                };
            }

            hold.RemovedAt = DateTime.UtcNow;
            hold.RemovedBy = removedBy;
            hold.RemovalReason = reason;
            hold.IsActive = false;
            hold.Status = "REMOVED";

            _logger.LogWarning("COMPLIANCE: Removing legal hold {HoldId}. Removed by: {RemovedBy}, Reason: {Reason}",
                holdId, removedBy, reason);

            await _auditTrail.LogAsync("LegalHoldRemoved", new
            {
                hold.HoldId,
                hold.KoreId,
                hold.RemovedAt,
                hold.RemovedBy,
                hold.RemovalReason
            });

            return hold;
        }

        public async Task<LegalHoldResult> GetLegalHoldStatusAsync(
            Guid koreId,
            CancellationToken ct = default)
        {
            var activeHold = _legalHolds.Values
                .Where(h => h.KoreId == koreId && h.IsActive)
                .OrderByDescending(h => h.PlacedAt)
                .FirstOrDefault();

            if (activeHold != null)
            {
                return await Task.FromResult(activeHold);
            }

            return new LegalHoldResult
            {
                KoreId = koreId,
                IsActive = false,
                Status = "NO_ACTIVE_HOLD",
                Success = true
            };
        }

        public async Task<List<LegalHoldResult>> GetActiveLegalHoldsAsync(CancellationToken ct = default)
        {
            var activeHolds = _legalHolds.Values
                .Where(h => h.IsActive)
                .OrderByDescending(h => h.PlacedAt)
                .ToList();

            return await Task.FromResult(activeHolds);
        }

        public async Task<ComplianceReportResult> GenerateComplianceReportAsync(
            ComplianceServiceReportRequest request,
            CancellationToken ct = default)
        {
            var result = new ComplianceReportResult
            {
                ReportId = $"REPORT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                ReportType = request.ReportType,
                StartDate = request.StartDate,
                EndDate = request.EndDate,
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("COMPLIANCE: Generating {ReportType} report for {StartDate} to {EndDate}",
                    request.ReportType, request.StartDate, request.EndDate);

                // Count transactions in period
                var checksInPeriod = _complianceChecks.Values
                    .Where(c => c.CheckedAt >= request.StartDate && c.CheckedAt <= request.EndDate)
                    .ToList();

                result.TotalTransactions = checksInPeriod.Count;
                result.CompliantTransactions = checksInPeriod.Count(c => c.IsCompliant);
                result.NonCompliantTransactions = checksInPeriod.Count(c => !c.IsCompliant);

                // Count active legal holds
                result.ActiveLegalHolds = _legalHolds.Values.Count(h => h.IsActive);

                // Generate report hash
                var reportData = $"{result.ReportId}:{result.TotalTransactions}:{result.CompliantTransactions}:{result.GeneratedAt:O}";
                using var sha256 = SHA256.Create();
                var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(reportData));
                result.ReportHash = Convert.ToHexString(hashBytes);

                result.Success = true;

                await _auditTrail.LogAsync("ComplianceReportGenerated", new
                {
                    result.ReportId,
                    result.ReportType,
                    result.TotalTransactions,
                    result.CompliantTransactions,
                    result.NonCompliantTransactions,
                    result.ActiveLegalHolds,
                    result.ReportHash
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMPLIANCE: Failed to generate report");
                result.Success = false;
                return result;
            }
        }

        #region Private Helper Methods

        private async Task<bool> PerformAMLCheckAsync(ComplianceCheckRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("COMPLIANCE: Performing AML check for {KoreId}", request.KoreId);
                
                var amlEndpoint = Environment.GetEnvironmentVariable("AML_SCREENING_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/compliance/aml";
                
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var amlRequest = new
                {
                    koreId = request.KoreId.ToString(),
                    checkType = request.CheckType,
                    amount = request.Amount,
                    currency = request.Currency,
                    counterpartyName = request.CounterpartyName,
                    counterpartyCountry = request.CounterpartyCountry,
                    timestamp = DateTime.UtcNow
                };
                
                var response = await httpClient.PostAsJsonAsync(amlEndpoint, amlRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<AmlCheckResponse>(cancellationToken: ct);
                    _logger.LogInformation("COMPLIANCE: AML check completed for {KoreId}: {Status}", request.KoreId, result?.Status);
                    return result?.Passed ?? false;
                }
                
                _logger.LogWarning("COMPLIANCE: AML service returned {StatusCode} for {KoreId}", response.StatusCode, request.KoreId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMPLIANCE: AML check failed for {KoreId}", request.KoreId);
                throw;
            }
        }

        private async Task<bool> PerformKYCCheckAsync(ComplianceCheckRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("COMPLIANCE: Performing KYC check for {KoreId}", request.KoreId);
                
                var kycEndpoint = Environment.GetEnvironmentVariable("KYC_VERIFICATION_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/compliance/kyc";
                
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var kycRequest = new
                {
                    koreId = request.KoreId.ToString(),
                    checkType = request.CheckType,
                    counterpartyName = request.CounterpartyName,
                    counterpartyCountry = request.CounterpartyCountry,
                    timestamp = DateTime.UtcNow
                };
                
                var response = await httpClient.PostAsJsonAsync(kycEndpoint, kycRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<KycCheckResponse>(cancellationToken: ct);
                    _logger.LogInformation("COMPLIANCE: KYC check completed for {KoreId}: {Status}", request.KoreId, result?.Status);
                    return result?.Verified ?? false;
                }
                
                _logger.LogWarning("COMPLIANCE: KYC service returned {StatusCode} for {KoreId}", response.StatusCode, request.KoreId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMPLIANCE: KYC check failed for {KoreId}", request.KoreId);
                throw;
            }
        }

        private async Task<bool> PerformSanctionsCheckAsync(ComplianceCheckRequest request, CancellationToken ct)
        {
            try
            {
                _logger.LogInformation("COMPLIANCE: Performing sanctions check for {KoreId}", request.KoreId);
                
                var sanctionsEndpoint = Environment.GetEnvironmentVariable("SANCTIONS_SCREENING_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/compliance/sanctions";
                
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var sanctionsRequest = new
                {
                    koreId = request.KoreId.ToString(),
                    checkType = request.CheckType,
                    counterpartyName = request.CounterpartyName,
                    counterpartyCountry = request.CounterpartyCountry,
                    screeningLists = new[] { "OFAC", "EU", "UN", "UK" },
                    timestamp = DateTime.UtcNow
                };
                
                var response = await httpClient.PostAsJsonAsync(sanctionsEndpoint, sanctionsRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SanctionsCheckResponse>(cancellationToken: ct);
                    _logger.LogInformation("COMPLIANCE: Sanctions check completed for {KoreId}: {Status}", request.KoreId, result?.Status);
                    return result?.Cleared ?? false;
                }
                
                _logger.LogWarning("COMPLIANCE: Sanctions service returned {StatusCode} for {KoreId}", response.StatusCode, request.KoreId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "COMPLIANCE: Sanctions check failed for {KoreId}", request.KoreId);
                throw;
            }
        }
        
        private class AmlCheckResponse
        {
            public bool Passed { get; set; }
            public string Status { get; set; } = string.Empty;
            public string RiskLevel { get; set; } = string.Empty;
        }
        
        private class KycCheckResponse
        {
            public bool Verified { get; set; }
            public string Status { get; set; } = string.Empty;
            public string VerificationLevel { get; set; } = string.Empty;
        }
        
        private class SanctionsCheckResponse
        {
            public bool Cleared { get; set; }
            public string Status { get; set; } = string.Empty;
            public List<string> MatchedLists { get; set; } = new();
        }

        #endregion
    }
}
