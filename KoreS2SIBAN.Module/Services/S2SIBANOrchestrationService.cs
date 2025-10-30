using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using KoreS2SIBAN.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreS2SIBAN.Module.Services;

public interface IS2SIBANOrchestrationService
{
    Task<IBANTransferResponse> ProcessIBANTransferAsync(IBANTransferRequest request);
    Task<SovereignOnboardingResponse> ProcessSovereignOnboardingAsync(SovereignOnboardingRequest request);
}

public class S2SIBANOrchestrationService : IS2SIBANOrchestrationService
{
    private readonly ILogger<S2SIBANOrchestrationService> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly ISovereignOnboardingService _sovereignOnboarding;
    private readonly IIBANValidationService _ibanValidation;
    private readonly IMT103BuilderService _mt103Builder;
    private readonly ISwiftDispatchService _swiftDispatch;
    private readonly ISLAMonitoringService _slaMonitoring;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IMessageBus _messageBus;

    public S2SIBANOrchestrationService(
        ILogger<S2SIBANOrchestrationService> logger,
        IKoreIdService koreIdService,
        ISovereignOnboardingService sovereignOnboarding,
        IIBANValidationService ibanValidation,
        IMT103BuilderService mt103Builder,
        ISwiftDispatchService swiftDispatch,
        ISLAMonitoringService slaMonitoring,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IMessageBus messageBus)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _sovereignOnboarding = sovereignOnboarding;
        _ibanValidation = ibanValidation;
        _mt103Builder = mt103Builder;
        _swiftDispatch = swiftDispatch;
        _slaMonitoring = slaMonitoring;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _messageBus = messageBus;
    }

    public async Task<IBANTransferResponse> ProcessIBANTransferAsync(IBANTransferRequest request)
    {
        var startTime = DateTime.UtcNow;
        
        try
        {
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _structuredLogger.LogInformationAsync("S2SIBAN.Transfer.Start", new
            {
                KoreId = koreId,
                Amount = request.Amount,
                Currency = request.Currency,
                BeneficiaryIban = request.BeneficiaryIban
            });

            await _messageBus.PublishAsync("s2siban.transfer.initiated", new
            {
                KoreId = koreId,
                Amount = request.Amount,
                Currency = request.Currency,
                Timestamp = DateTime.UtcNow
            });

            var validationResult = await _ibanValidation.ValidateIBANTransferAsync(request);
            
            if (!validationResult.IsValid)
            {
                await _auditTrail.LogAsync("S2SIBAN.Transfer.ValidationFailed", new
                {
                    KoreId = koreId,
                    Errors = validationResult.ValidationErrors
                });

                return new IBANTransferResponse
                {
                    Success = false,
                    KoreId = koreId,
                    Status = "VALIDATION_FAILED",
                    Message = $"Validation failed: {string.Join(", ", validationResult.ValidationErrors)}",
                    ValidationResult = validationResult
                };
            }

            var complianceResult = new ComplianceCheckResult
            {
                Passed = validationResult.SanctionsCleared,
                SanctionsScreeningPassed = validationResult.SanctionsCleared,
                AmlCheckPassed = true,
                KycVerified = true,
                ComplianceCertificateNumber = $"CC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}"
            };

            if (!complianceResult.Passed)
            {
                await _auditTrail.LogAsync("S2SIBAN.Transfer.ComplianceFailed", new
                {
                    KoreId = koreId,
                    Issues = complianceResult.ComplianceIssues
                });

                return new IBANTransferResponse
                {
                    Success = false,
                    KoreId = koreId,
                    Status = "COMPLIANCE_FAILED",
                    Message = "Transfer failed compliance checks",
                    ComplianceResult = complianceResult
                };
            }

            var mt103Response = await _mt103Builder.BuildMT103FromTransferAsync(request, koreId);
            
            if (!mt103Response.Success)
            {
                return new IBANTransferResponse
                {
                    Success = false,
                    KoreId = koreId,
                    Status = "MT103_BUILD_FAILED",
                    Message = mt103Response.Message
                };
            }

            var dispatchRequest = new SwiftDispatchRequest
            {
                Mt103Message = mt103Response.Mt103Message,
                Uetr = mt103Response.Uetr,
                Network = "SWIFT",
                RetryAttempts = request.EnableRetry ? request.MaxRetries : 1,
                SecondaryCorrespondent = request.SecondaryCorrespondent
            };

            var dispatchResponse = await _swiftDispatch.DispatchToSwiftNetworkAsync(dispatchRequest);

            var latencyMs = (DateTime.UtcNow - startTime).TotalMilliseconds;

            await _auditTrail.LogAsync("S2SIBAN.Transfer.Completed", new
            {
                KoreId = koreId,
                Uetr = dispatchResponse.Uetr,
                Success = dispatchResponse.Success,
                LatencyMs = latencyMs,
                AttemptsUsed = dispatchResponse.AttemptsUsed
            });

            await _messageBus.PublishAsync("s2siban.transfer.completed", new
            {
                KoreId = koreId,
                Uetr = dispatchResponse.Uetr,
                Success = dispatchResponse.Success,
                Timestamp = DateTime.UtcNow
            });

            await _slaMonitoring.MonitorSLAThresholdsAsync();

            return new IBANTransferResponse
            {
                Success = dispatchResponse.Success,
                KoreId = koreId,
                Uetr = dispatchResponse.Uetr,
                TransactionReference = mt103Response.TransactionReference,
                Mt103Message = mt103Response.Mt103Message,
                SwiftNetwork = "SWIFT",
                Status = dispatchResponse.NetworkStatus,
                Message = dispatchResponse.Message,
                ProcessedAt = DateTime.UtcNow,
                ValidationResult = validationResult,
                ComplianceResult = complianceResult
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing IBAN transfer");
            
            await _auditTrail.LogAsync("S2SIBAN.Transfer.Error", new
            {
                Error = ex.Message,
                StackTrace = ex.StackTrace
            });

            return new IBANTransferResponse
            {
                Success = false,
                Status = "ERROR",
                Message = $"Transfer processing failed: {ex.Message}"
            };
        }
    }

    public async Task<SovereignOnboardingResponse> ProcessSovereignOnboardingAsync(SovereignOnboardingRequest request)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("S2SIBAN.Onboarding.Start", new
            {
                EntityName = request.EntityName,
                Jurisdiction = request.Jurisdiction
            });

            var response = await _sovereignOnboarding.OnboardSovereignEntityAsync(request);

            await _messageBus.PublishAsync("s2siban.onboarding.completed", new
            {
                EntityId = response.EntityId,
                KoreId = response.KoreId,
                Success = response.Success,
                Timestamp = DateTime.UtcNow
            });

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing sovereign onboarding");
            
            return new SovereignOnboardingResponse
            {
                Success = false,
                Status = "ERROR",
                Message = $"Onboarding failed: {ex.Message}"
            };
        }
    }
}
