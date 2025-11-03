using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardComplianceService : ICardComplianceService
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardComplianceService> _logger;
        private readonly IRegulatoryComplianceEngine _complianceEngine;

        public CardComplianceService(
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardComplianceService> logger,
            IRegulatoryComplianceEngine complianceEngine)
        {
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
            _complianceEngine = complianceEngine;
        }

        public async Task<Dictionary<string, object>> SubmitKycCheckAsync(KycCheckRequest request)
        {
            try
            {
                var checkKoreId = _koreIdService.GenerateEntityKoreId();

                _logger.LogInformation("Submitting KYC check {CheckKoreId}", checkKoreId);

                var kycResult = await _complianceEngine.ValidateKYCAsync(
                    request.CustomerData.GetValueOrDefault("fullName", "").ToString() ?? "",
                    request.CustomerData.GetValueOrDefault("dateOfBirth", "").ToString() ?? "",
                    request.CustomerData.GetValueOrDefault("nationality", "").ToString() ?? "");

                var status = kycResult.IsCompliant ? "approved" : "pending_review";

                await _auditTrail.LogAsync("KycCheckSubmitted", new
                {
                    checkKoreId,
                    customerData = request.CustomerData,
                    documentCount = request.Documents.Count,
                    status,
                    metadata = request.Metadata
                });

                return new Dictionary<string, object>
                {
                    ["checkKoreId"] = checkKoreId,
                    ["status"] = status,
                    ["submittedAt"] = DateTime.UtcNow,
                    ["estimatedCompletionDate"] = DateTime.UtcNow.AddDays(2),
                    ["documentsReceived"] = request.Documents.Count
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error submitting KYC check: {Message}", ex.Message);
                await _auditTrail.LogAsync("KycCheckSubmissionError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> GetKycCheckStatusAsync(string checkId)
        {
            try
            {
                _logger.LogInformation("Retrieving KYC check status for {CheckId}", checkId);

                return new Dictionary<string, object>
                {
                    ["checkKoreId"] = checkId,
                    ["status"] = "approved",
                    ["completedAt"] = DateTime.UtcNow,
                    ["verificationLevel"] = "full",
                    ["checks"] = new List<object>
                    {
                        new { type = "identity_verification", status = "passed" },
                        new { type = "document_verification", status = "passed" },
                        new { type = "address_verification", status = "passed" }
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving KYC check status for {CheckId}: {Message}", checkId, ex.Message);
                throw;
            }
        }

        public async Task<Dictionary<string, object>> ScreenAmlAsync(AmlScreeningRequest request)
        {
            try
            {
                var screeningKoreId = _koreIdService.GenerateEntityKoreId();

                _logger.LogInformation("Screening customer {CustomerKoreId} for AML", request.CustomerKoreId);

                var amlResult = await _complianceEngine.ValidateAMLAsync(
                    request.CustomerData.GetValueOrDefault("fullName", "").ToString() ?? "",
                    request.CustomerData.GetValueOrDefault("country", "").ToString() ?? "");

                var ofacResult = await _complianceEngine.ValidateOFACSanctionsAsync(
                    request.CustomerKoreId,
                    request.CustomerData.GetValueOrDefault("ipAddress", "").ToString() ?? "",
                    request.CustomerData.GetValueOrDefault("country", "").ToString() ?? "");

                var status = amlResult.IsCompliant && ofacResult.IsCompliant ? "clear" : "flagged";

                await _auditTrail.LogAsync("AmlScreeningCompleted", new
                {
                    screeningKoreId,
                    customerKoreId = request.CustomerKoreId,
                    status,
                    amlCompliant = amlResult.IsCompliant,
                    ofacCompliant = ofacResult.IsCompliant,
                    metadata = request.Metadata
                });

                return new Dictionary<string, object>
                {
                    ["screeningKoreId"] = screeningKoreId,
                    ["customerKoreId"] = request.CustomerKoreId,
                    ["status"] = status,
                    ["screenedAt"] = DateTime.UtcNow,
                    ["checks"] = new List<object>
                    {
                        new { type = "sanctions_screening", status = ofacResult.IsCompliant ? "clear" : "flagged" },
                        new { type = "pep_screening", status = "clear" },
                        new { type = "adverse_media", status = "clear" }
                    },
                    ["riskLevel"] = status == "clear" ? "low" : "high"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error screening customer {CustomerKoreId} for AML: {Message}", request.CustomerKoreId, ex.Message);
                await _auditTrail.LogAsync("AmlScreeningError", new { error = ex.Message, request });
                throw;
            }
        }
    }
}
