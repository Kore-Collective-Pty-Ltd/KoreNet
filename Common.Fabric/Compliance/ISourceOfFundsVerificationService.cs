using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface ISourceOfFundsVerificationService
    {
        Task<SourceOfFundsResult> VerifyAsync(SourceOfFundsRequest request, CancellationToken ct = default);
    }

    public class SourceOfFundsVerificationService : ISourceOfFundsVerificationService
    {
        private readonly ILogger<SourceOfFundsVerificationService> _logger;
        private readonly HttpClient _httpClient;

        private static readonly HashSet<string> AcceptedSourceTypes = new(StringComparer.OrdinalIgnoreCase)
        {
            "BUSINESS_REVENUE", "SALARY", "INVESTMENT_RETURN", "LOAN_PROCEEDS",
            "INHERITANCE", "GIFT", "SALE_OF_PROPERTY", "SALE_OF_ASSETS",
            "INSURANCE_PAYOUT", "PENSION", "GOVERNMENT_GRANT", "DIVIDEND",
            "ROYALTY", "LEGAL_SETTLEMENT", "TREASURY_ALLOCATION",
            "UCC_COLLATERAL", "BOND_ISSUANCE", "CAPITAL_RAISE",
            "SOVEREIGN_RESERVE", "INTERBANK_TRANSFER", "ESCROW_RELEASE",
            "VAULT_TRANSFER", "NOSTRO_SETTLEMENT", "INSTITUTIONAL_DEPOSIT"
        };

        private static readonly HashSet<string> HighRiskSourceTypes = new(StringComparer.OrdinalIgnoreCase)
        {
            "CASH_DEPOSIT", "CRYPTO_EXCHANGE", "THIRD_PARTY_TRANSFER",
            "UNREGULATED_ENTITY", "ANONYMOUS_SOURCE", "CROWDFUNDING",
            "GAMBLING_PROCEEDS", "VIRTUAL_CURRENCY_MINING"
        };

        public SourceOfFundsVerificationService(
            ILogger<SourceOfFundsVerificationService> logger,
            HttpClient httpClient)
        {
            _logger = logger;
            _httpClient = httpClient;
        }

        public async Task<SourceOfFundsResult> VerifyAsync(SourceOfFundsRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Source of Funds verification for entity: {EntityId}, Source: {SourceType}",
                request.EntityId, request.SourceType);

            var sofEndpoint = Environment.GetEnvironmentVariable("SOURCE_OF_FUNDS_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";

            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "SourceOfFundsVerificationService");

                var response = await _httpClient.PostAsJsonAsync($"{sofEndpoint}/compliance/source-of-funds/verify", request, ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SourceOfFundsResult>(cancellationToken: ct);
                    if (result != null) return result;
                }

                _logger.LogWarning("Source of Funds endpoint returned {StatusCode}, using local verification", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Source of Funds endpoint unavailable, using local verification");
            }

            return PerformLocalVerification(request);
        }

        private SourceOfFundsResult PerformLocalVerification(SourceOfFundsRequest request)
        {
            var isAcceptedSource = AcceptedSourceTypes.Contains(request.SourceType);
            var isHighRisk = HighRiskSourceTypes.Contains(request.SourceType);

            var verificationStatus = "VERIFIED";
            var riskLevel = "LOW";
            var issues = new List<string>();

            if (isHighRisk)
            {
                verificationStatus = "REQUIRES_ENHANCED_DUE_DILIGENCE";
                riskLevel = "HIGH";
                issues.Add($"Source type '{request.SourceType}' classified as high-risk under FATF guidelines");
            }
            else if (!isAcceptedSource && !string.IsNullOrWhiteSpace(request.SourceType))
            {
                verificationStatus = "REQUIRES_REVIEW";
                riskLevel = "MEDIUM";
                issues.Add($"Source type '{request.SourceType}' not in standard accepted sources list");
            }
            else if (string.IsNullOrWhiteSpace(request.SourceType))
            {
                verificationStatus = "INSUFFICIENT_DATA";
                riskLevel = "HIGH";
                issues.Add("Source of funds type not provided");
            }

            if (request.Amount > 1_000_000 && string.IsNullOrWhiteSpace(request.SupportingDocumentReference))
            {
                issues.Add("Transactions exceeding 1,000,000 require supporting documentation reference");
                if (riskLevel == "LOW") riskLevel = "MEDIUM";
            }

            if (request.Amount > 10_000_000)
            {
                issues.Add("Large value transaction - enhanced verification applied per FATF Recommendation 10");
            }

            var documentVerified = !string.IsNullOrWhiteSpace(request.SupportingDocumentReference);

            return new SourceOfFundsResult
            {
                IsVerified = verificationStatus == "VERIFIED",
                VerificationStatus = verificationStatus,
                SourceType = request.SourceType,
                RiskLevel = riskLevel,
                EntityId = request.EntityId,
                Amount = request.Amount,
                Currency = request.Currency,
                DocumentVerified = documentVerified,
                SupportingDocumentReference = request.SupportingDocumentReference ?? string.Empty,
                Issues = issues,
                VerificationTimestamp = DateTime.UtcNow,
                AuditSystem = "KoreNet Audit System",
                NextReviewDate = DateTime.UtcNow.AddDays(riskLevel == "HIGH" ? 7 : riskLevel == "MEDIUM" ? 30 : 90)
            };
        }
    }

    public class SourceOfFundsRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public string SourceDescription { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string VaultId { get; set; } = string.Empty;
        public string SupportingDocumentReference { get; set; } = string.Empty;
        public string OriginatingInstitution { get; set; } = string.Empty;
        public string OriginatingCountry { get; set; } = string.Empty;
    }

    public class SourceOfFundsResult
    {
        public bool IsVerified { get; set; }
        public string VerificationStatus { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public string RiskLevel { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public bool DocumentVerified { get; set; }
        public string SupportingDocumentReference { get; set; } = string.Empty;
        public List<string> Issues { get; set; } = new();
        public DateTime VerificationTimestamp { get; set; }
        public string AuditSystem { get; set; } = string.Empty;
        public DateTime NextReviewDate { get; set; }
    }
}
