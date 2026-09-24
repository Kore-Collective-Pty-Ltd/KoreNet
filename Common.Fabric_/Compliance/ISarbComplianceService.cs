using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface ISarbComplianceService
    {
        Task<SarbComplianceResult> ValidateTransactionAsync(SarbComplianceRequest request, CancellationToken ct = default);
        Task<SarbComplianceResult> ValidateCrossBorderAsync(SarbCrossBorderRequest request, CancellationToken ct = default);
    }

    public class SarbComplianceService : ISarbComplianceService
    {
        private readonly ILogger<SarbComplianceService> _logger;
        private readonly HttpClient _httpClient;

        private const decimal SingleDiscrectionaryAllowance = 1_000_000m;
        private const decimal ForeignInvestmentAllowance = 10_000_000m;
        private const decimal CorporateCrossBorderLimit = 500_000_000m;
        private const decimal InstitutionalLimit = 1_000_000_000_000m;

        private static readonly HashSet<string> SarbApprovedBopCategories = new(StringComparer.OrdinalIgnoreCase)
        {
            "TRADE_PAYMENT", "SERVICE_PAYMENT", "DIVIDEND_TRANSFER",
            "LOAN_REPAYMENT", "INVESTMENT_INCOME", "ROYALTY_PAYMENT",
            "CAPITAL_TRANSFER", "GIFT_DONATION", "EMIGRATION_TRANSFER",
            "TRAVEL_ALLOWANCE", "STUDY_ABROAD", "MEDICAL_TREATMENT",
            "LIFE_INSURANCE", "PENSION_ANNUITY", "INTERCOMPANY_TRANSFER",
            "TREASURY_SETTLEMENT", "INSTITUTIONAL_TRANSFER", "SOVEREIGN_TRANSFER"
        };

        private static readonly Dictionary<string, decimal> BopCategoryLimits = new(StringComparer.OrdinalIgnoreCase)
        {
            ["TRAVEL_ALLOWANCE"] = 1_000_000m,
            ["GIFT_DONATION"] = 100_000m,
            ["STUDY_ABROAD"] = 1_000_000m,
            ["SINGLE_DISCRETIONARY_ALLOWANCE"] = SingleDiscrectionaryAllowance,
            ["FOREIGN_INVESTMENT_ALLOWANCE"] = ForeignInvestmentAllowance,
            ["CORPORATE_CROSS_BORDER"] = CorporateCrossBorderLimit,
            ["INSTITUTIONAL_TRANSFER"] = InstitutionalLimit,
            ["SOVEREIGN_TRANSFER"] = InstitutionalLimit,
            ["TREASURY_SETTLEMENT"] = InstitutionalLimit
        };

        public SarbComplianceService(
            ILogger<SarbComplianceService> logger,
            HttpClient httpClient)
        {
            _logger = logger;
            _httpClient = httpClient;
        }

        public async Task<SarbComplianceResult> ValidateTransactionAsync(SarbComplianceRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("SARB compliance validation for entity: {EntityId}, Amount: {Amount} {Currency}",
                request.EntityId, request.Amount, request.Currency);

            var sarbEndpoint = Environment.GetEnvironmentVariable("SARB_COMPLIANCE_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";

            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "SarbComplianceService");

                var response = await _httpClient.PostAsJsonAsync($"{sarbEndpoint}/compliance/sarb/validate", request, ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SarbComplianceResult>(cancellationToken: ct);
                    if (result != null) return result;
                }

                _logger.LogWarning("SARB compliance endpoint returned {StatusCode}, using local validation", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "SARB compliance endpoint unavailable, using local validation");
            }

            return PerformLocalValidation(request);
        }

        public async Task<SarbComplianceResult> ValidateCrossBorderAsync(SarbCrossBorderRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("SARB cross-border validation: {SourceCountry} -> {DestinationCountry}, Amount: {Amount} {Currency}",
                request.SourceCountry, request.DestinationCountry, request.Amount, request.Currency);

            var sarbEndpoint = Environment.GetEnvironmentVariable("SARB_COMPLIANCE_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";

            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "SarbComplianceService");

                var response = await _httpClient.PostAsJsonAsync($"{sarbEndpoint}/compliance/sarb/cross-border", request, ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SarbComplianceResult>(cancellationToken: ct);
                    if (result != null) return result;
                }

                _logger.LogWarning("SARB cross-border endpoint returned {StatusCode}, using local validation", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "SARB cross-border endpoint unavailable, using local validation");
            }

            return PerformLocalCrossBorderValidation(request);
        }

        private SarbComplianceResult PerformLocalValidation(SarbComplianceRequest request)
        {
            var issues = new List<string>();
            var isApproved = true;

            if (!string.IsNullOrWhiteSpace(request.BopCategory) && !SarbApprovedBopCategories.Contains(request.BopCategory))
            {
                issues.Add($"BOP category '{request.BopCategory}' is not in SARB-approved list");
                isApproved = false;
            }

            if (!string.IsNullOrWhiteSpace(request.BopCategory) && BopCategoryLimits.TryGetValue(request.BopCategory, out var limit))
            {
                if (request.Amount > limit)
                {
                    issues.Add($"Amount {request.Amount:N2} {request.Currency} exceeds SARB limit of {limit:N2} for category '{request.BopCategory}'");
                    isApproved = false;
                }
            }

            if (request.Currency == "ZAR" && request.Amount > 25_000_000m && string.IsNullOrWhiteSpace(request.SarbApprovalReference))
            {
                issues.Add("Transactions exceeding ZAR 25,000,000 require prior SARB approval reference");
            }

            if (string.IsNullOrWhiteSpace(request.FicRegistrationNumber))
            {
                issues.Add("FIC registration number required for SARB compliance");
            }

            return new SarbComplianceResult
            {
                IsApproved = isApproved && issues.Count == 0,
                ComplianceStatus = isApproved && issues.Count == 0 ? "APPROVED" : "REQUIRES_REVIEW",
                RegulatoryBody = "South African Reserve Bank",
                EntityId = request.EntityId,
                Amount = request.Amount,
                Currency = request.Currency,
                BopCategory = request.BopCategory,
                Issues = issues,
                FicCompliant = !string.IsNullOrWhiteSpace(request.FicRegistrationNumber),
                ExchangeControlCompliant = isApproved,
                ValidationTimestamp = DateTime.UtcNow,
                ApprovalReference = isApproved ? $"SARB-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}" : string.Empty,
                NextReviewDate = DateTime.UtcNow.AddDays(30)
            };
        }

        private SarbComplianceResult PerformLocalCrossBorderValidation(SarbCrossBorderRequest request)
        {
            var issues = new List<string>();
            var isApproved = true;

            var isDomestic = request.SourceCountry.Equals("ZA", StringComparison.OrdinalIgnoreCase) &&
                             request.DestinationCountry.Equals("ZA", StringComparison.OrdinalIgnoreCase);

            if (!isDomestic && request.Amount > CorporateCrossBorderLimit && request.EntityType != "INSTITUTIONAL")
            {
                issues.Add($"Cross-border amount {request.Amount:N2} exceeds corporate limit of {CorporateCrossBorderLimit:N2}");
                isApproved = false;
            }

            if (!isDomestic && string.IsNullOrWhiteSpace(request.BopCode))
            {
                issues.Add("Balance of Payments (BOP) code required for cross-border transactions per SARB Exchange Control Regulations");
            }

            if (!isDomestic && string.IsNullOrWhiteSpace(request.AuthorizedDealerReference))
            {
                issues.Add("Authorized Dealer reference required for cross-border transactions");
            }

            return new SarbComplianceResult
            {
                IsApproved = isApproved && issues.Count == 0,
                ComplianceStatus = isApproved && issues.Count == 0 ? "APPROVED" : "REQUIRES_REVIEW",
                RegulatoryBody = "South African Reserve Bank",
                EntityId = request.EntityId,
                Amount = request.Amount,
                Currency = request.Currency,
                BopCategory = request.BopCode,
                Issues = issues,
                FicCompliant = true,
                ExchangeControlCompliant = isApproved,
                IsCrossBorder = !isDomestic,
                ValidationTimestamp = DateTime.UtcNow,
                ApprovalReference = isApproved ? $"SARB-XB-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}" : string.Empty,
                NextReviewDate = DateTime.UtcNow.AddDays(30)
            };
        }
    }

    public class SarbComplianceRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string BopCategory { get; set; } = string.Empty;
        public string FicRegistrationNumber { get; set; } = string.Empty;
        public string SarbApprovalReference { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
    }

    public class SarbCrossBorderRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceCountry { get; set; } = "ZA";
        public string DestinationCountry { get; set; } = string.Empty;
        public string BopCode { get; set; } = string.Empty;
        public string AuthorizedDealerReference { get; set; } = string.Empty;
    }

    public class SarbComplianceResult
    {
        public bool IsApproved { get; set; }
        public string ComplianceStatus { get; set; } = string.Empty;
        public string RegulatoryBody { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BopCategory { get; set; } = string.Empty;
        public List<string> Issues { get; set; } = new();
        public bool FicCompliant { get; set; }
        public bool ExchangeControlCompliant { get; set; }
        public bool IsCrossBorder { get; set; }
        public DateTime ValidationTimestamp { get; set; }
        public string ApprovalReference { get; set; } = string.Empty;
        public DateTime NextReviewDate { get; set; }
    }
}
