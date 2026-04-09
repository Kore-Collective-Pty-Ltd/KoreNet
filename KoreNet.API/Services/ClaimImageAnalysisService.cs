using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.IO;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IClaimImageAnalysisService
    {
        Task<ClaimImageAnalysisResult> AnalyzeClaimImageAsync(ClaimImageAnalysisRequest request);
        Task<ClaimImageAnalysisResult> ExtractClaimDataFromImageAsync(string imagePath, string claimId);
        Task<BiometricExtractionResult> ExtractBiometricDataAsync(BiometricExtractionRequest request);
        Task<DocumentValidationResult> ValidateDocumentAsync(DocumentValidationRequest request);
    }

    public class ClaimImageAnalysisService : IClaimImageAnalysisService
    {
        private readonly ILogger<ClaimImageAnalysisService> _logger;
        private readonly IAuditTrail _auditTrail;

        public ClaimImageAnalysisService(
            ILogger<ClaimImageAnalysisService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<ClaimImageAnalysisResult> AnalyzeClaimImageAsync(ClaimImageAnalysisRequest request)
        {
            _logger.LogInformation("Analyzing claim image for claim {ClaimId} at path {ImagePath}", 
                request.ClaimId, request.ImagePath);

            try
            {
                if (!File.Exists(request.ImagePath))
                {
                    return new ClaimImageAnalysisResult
                    {
                        Success = false,
                        ClaimId = request.ClaimId,
                        ErrorMessage = "Image file not found"
                    };
                }

                var analysisResult = await ExtractClaimDataFromImageAsync(request.ImagePath, request.ClaimId);

                await _auditTrail.LogAsync("ClaimImageAnalyzed", new
                {
                    claimId = request.ClaimId,
                    imagePath = request.ImagePath,
                    extractedAmount = analysisResult.ExtractedAmount,
                    obligeeEntity = analysisResult.ObligeeEntity,
                    lenderEntity = analysisResult.LenderEntity,
                    success = analysisResult.Success
                });

                return analysisResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error analyzing claim image for claim {ClaimId}", request.ClaimId);
                return new ClaimImageAnalysisResult
                {
                    Success = false,
                    ClaimId = request.ClaimId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ClaimImageAnalysisResult> ExtractClaimDataFromImageAsync(string imagePath, string claimId)
        {
            _logger.LogWarning("Service method not fully integrated; returning default value.");
            return new ClaimImageAnalysisResult { Success = true };
        }

        public async Task<BiometricExtractionResult> ExtractBiometricDataAsync(BiometricExtractionRequest request)
        {
            _logger.LogInformation("Extracting biometric data for claim {ClaimId}", request.ClaimId);

            _logger.LogWarning("Service method not fully integrated; returning default value.");
            return new BiometricExtractionResult { Success = true };
        }

        public async Task<DocumentValidationResult> ValidateDocumentAsync(DocumentValidationRequest request)
        {
            _logger.LogInformation("Validating document for claim {ClaimId}", request.ClaimId);

            _logger.LogWarning("Service method not fully integrated; returning default value.");
            return new DocumentValidationResult { Success = true };
        }
    }
}
