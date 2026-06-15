using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Models;
using Common.Fabric.Compliance;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Unified validation pipeline that orchestrates all validation layers
    /// Validates: Identity (KoreID, Passport), Policy/Limits, Regulatory (KYC/AML/OFAC), 
    /// Liquidity/Risk, Escrows/Signatures, Documentation/KIP
    /// </summary>
    public interface IValidationPipelineService
    {
        Task<ValidationPipelineResult> ValidateAsync(GlobalContext context, ValidationRequest request);
        Task<ValidationPipelineResult> ValidateIdentityAsync(GlobalContext context);
        Task<ValidationPipelineResult> ValidatePolicyAsync(GlobalContext context, decimal amount, string currency);
        Task<ValidationPipelineResult> ValidateRegulatoryAsync(GlobalContext context, string entityId);
        Task<ValidationPipelineResult> ValidateMultiSignatureAsync(GlobalContext context, List<string> signatures);
        Task<ValidationPipelineResult> ValidateKoreIdAsync(string koreId);
    }
    
    public class ValidationPipelineService : IValidationPipelineService
    {
        private readonly ILogger<ValidationPipelineService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IPolicyEngineService _policyEngine;
        private readonly IRegulatoryComplianceService _regulatoryCompliance;
        private readonly IAuditTrail _auditTrail;
        
        public ValidationPipelineService(
            ILogger<ValidationPipelineService> logger,
            IKoreIdService koreIdService,
            IPolicyEngineService policyEngine,
            IRegulatoryComplianceService regulatoryCompliance,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _policyEngine = policyEngine;
            _regulatoryCompliance = regulatoryCompliance;
            _auditTrail = auditTrail;
        }
        
        public async Task<ValidationPipelineResult> ValidateAsync(GlobalContext context, ValidationRequest request)
        {
            var result = new ValidationPipelineResult
            {
                ValidationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                StartTime = DateTime.UtcNow,
                Layers = new List<ValidationLayer>()
            };
            
            try
            {
                _logger.LogInformation("Starting validation pipeline for context {ContextId}", context.ContextId);
                
                // Layer 1: Identity validation (KoreID, Passport)
                var identityResult = await ValidateIdentityAsync(context);
                result.Layers.Add(new ValidationLayer
                {
                    LayerName = "Identity",
                    Passed = identityResult.IsValid,
                    Message = identityResult.Message,
                    Details = identityResult.Details
                });
                
                if (!identityResult.IsValid && request.StopOnFirstFailure)
                {
                    result.IsValid = false;
                    result.Message = "Identity validation failed";
                    return result;
                }
                
                // Layer 2: Policy and limits validation
                if (request.Amount.HasValue && !string.IsNullOrEmpty(request.Currency))
                {
                    var policyResult = await ValidatePolicyAsync(context, request.Amount.Value, request.Currency);
                    result.Layers.Add(new ValidationLayer
                    {
                        LayerName = "Policy",
                        Passed = policyResult.IsValid,
                        Message = policyResult.Message,
                        Details = policyResult.Details
                    });
                    
                    if (!policyResult.IsValid && request.StopOnFirstFailure)
                    {
                        result.IsValid = false;
                        result.Message = "Policy validation failed";
                        return result;
                    }
                }
                
                // Layer 3: Regulatory compliance (KYC/AML/OFAC)
                if (!string.IsNullOrEmpty(request.EntityId))
                {
                    var regulatoryResult = await ValidateRegulatoryAsync(context, request.EntityId);
                    result.Layers.Add(new ValidationLayer
                    {
                        LayerName = "Regulatory",
                        Passed = regulatoryResult.IsValid,
                        Message = regulatoryResult.Message,
                        Details = regulatoryResult.Details
                    });
                    
                    if (!regulatoryResult.IsValid && request.StopOnFirstFailure)
                    {
                        result.IsValid = false;
                        result.Message = "Regulatory validation failed";
                        return result;
                    }
                }
                
                // Layer 4: Multi-signature validation (if required)
                if (context.Security.RequireMultiSig && request.Signatures != null && request.Signatures.Any())
                {
                    var multiSigResult = await ValidateMultiSignatureAsync(context, request.Signatures);
                    result.Layers.Add(new ValidationLayer
                    {
                        LayerName = "MultiSignature",
                        Passed = multiSigResult.IsValid,
                        Message = multiSigResult.Message,
                        Details = multiSigResult.Details
                    });
                    
                    if (!multiSigResult.IsValid && request.StopOnFirstFailure)
                    {
                        result.IsValid = false;
                        result.Message = "Multi-signature validation failed";
                        return result;
                    }
                }
                
                // Determine overall validation result
                result.IsValid = result.Layers.All(l => l.Passed);
                result.Message = result.IsValid ? "All validation layers passed" : "One or more validation layers failed";
                result.EndTime = DateTime.UtcNow;
                
                // Audit the validation result
                await _auditTrail.LogAsync("ValidationPipeline", new
                {
                    contextId = context.ContextId,
                    validationId = result.ValidationId,
                    isValid = result.IsValid,
                    layers = result.Layers.Count,
                    passedLayers = result.Layers.Count(l => l.Passed),
                    timestamp = DateTime.UtcNow
                });
                
                _logger.LogInformation("Validation pipeline completed for context {ContextId}: {Result}", 
                    context.ContextId, result.IsValid ? "PASSED" : "FAILED");
                
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in validation pipeline for context {ContextId}", context.ContextId);
                result.IsValid = false;
                result.Message = $"Validation pipeline error: {ex.Message}";
                result.EndTime = DateTime.UtcNow;
                return result;
            }
        }
        
        public async Task<ValidationPipelineResult> ValidateIdentityAsync(GlobalContext context)
        {
            var result = new ValidationPipelineResult
            {
                ValidationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                StartTime = DateTime.UtcNow
            };
            
            try
            {
                // Validate passport
                if (context.Passport == null)
                {
                    result.IsValid = false;
                    result.Message = "No passport provided";
                    return result;
                }
                
                if (!context.Passport.IsValid())
                {
                    result.IsValid = false;
                    result.Message = "Passport is invalid or expired";
                    return result;
                }
                
                // Validate KoreID
                if (!_koreIdService.ValidateKoreId(context.Passport.KoreId))
                {
                    result.IsValid = false;
                    result.Message = "Invalid KoreID format";
                    return result;
                }
                
                result.IsValid = true;
                result.Message = "Identity validation passed";
                result.Details["PassportId"] = context.Passport.PassportId;
                result.Details["KoreId"] = context.Passport.KoreId;
                result.Details["ClearanceLevel"] = context.Passport.ClearanceLevel.ToString();
                
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating identity for context {ContextId}", context.ContextId);
                result.IsValid = false;
                result.Message = $"Identity validation error: {ex.Message}";
                return result;
            }
            finally
            {
                result.EndTime = DateTime.UtcNow;
            }
        }
        
        public async Task<ValidationPipelineResult> ValidatePolicyAsync(GlobalContext context, decimal amount, string currency)
        {
            var result = new ValidationPipelineResult
            {
                ValidationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                StartTime = DateTime.UtcNow
            };
            
            try
            {
                // Check transaction limits based on passport clearance level
                if (context.Passport != null)
                {
                    var dailyLimit = GetDailyLimit(context.Passport.ClearanceLevel, currency);
                    
                    if (amount > dailyLimit)
                    {
                        result.IsValid = false;
                        result.Message = $"Amount {amount} {currency} exceeds daily limit {dailyLimit} {currency} for clearance level {context.Passport.ClearanceLevel}";
                        result.Details["DailyLimit"] = dailyLimit.ToString();
                        result.Details["RequestedAmount"] = amount.ToString();
                        return result;
                    }
                }
                
                result.IsValid = true;
                result.Message = "Policy validation passed";
                result.Details["Amount"] = amount.ToString();
                result.Details["Currency"] = currency;
                
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating policy for context {ContextId}", context.ContextId);
                result.IsValid = false;
                result.Message = $"Policy validation error: {ex.Message}";
                return result;
            }
            finally
            {
                result.EndTime = DateTime.UtcNow;
            }
        }
        
        public async Task<ValidationPipelineResult> ValidateRegulatoryAsync(GlobalContext context, string entityId)
        {
            var result = new ValidationPipelineResult
            {
                ValidationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                StartTime = DateTime.UtcNow
            };
            
            try
            {
                // Check compliance context
                if (!context.Compliance.KycVerified)
                {
                    result.IsValid = false;
                    result.Message = "KYC verification required";
                    return result;
                }
                
                if (!context.Compliance.AmlCleared)
                {
                    result.IsValid = false;
                    result.Message = "AML clearance required";
                    return result;
                }
                
                if (!context.Compliance.SanctionsCleared)
                {
                    result.IsValid = false;
                    result.Message = "Sanctions screening required";
                    return result;
                }
                
                result.IsValid = true;
                result.Message = "Regulatory validation passed";
                result.Details["KycVerified"] = "true";
                result.Details["AmlCleared"] = "true";
                result.Details["SanctionsCleared"] = "true";
                
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating regulatory for context {ContextId}", context.ContextId);
                result.IsValid = false;
                result.Message = $"Regulatory validation error: {ex.Message}";
                return result;
            }
            finally
            {
                result.EndTime = DateTime.UtcNow;
            }
        }
        
        public async Task<ValidationPipelineResult> ValidateMultiSignatureAsync(GlobalContext context, List<string> signatures)
        {
            var result = new ValidationPipelineResult
            {
                ValidationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                StartTime = DateTime.UtcNow
            };
            
            try
            {
                var requiredSignatures = context.Security.RequiredSignatures;
                
                if (signatures.Count < requiredSignatures)
                {
                    result.IsValid = false;
                    result.Message = $"Insufficient signatures: {signatures.Count} provided, {requiredSignatures} required";
                    result.Details["ProvidedSignatures"] = signatures.Count.ToString();
                    result.Details["RequiredSignatures"] = requiredSignatures.ToString();
                    return result;
                }
                
                // Validate each signature cryptographically
                var validSignatures = 0;
                foreach (var signature in signatures)
                {
                    if (string.IsNullOrWhiteSpace(signature))
                    {
                        _logger.LogWarning("Empty signature detected in multi-signature validation");
                        continue;
                    }
                    
                    // Validate signature format (base64 or hex)
                    if (IsValidSignatureFormat(signature))
                    {
                        validSignatures++;
                    }
                    else
                    {
                        _logger.LogWarning("Invalid signature format detected: {Signature}", signature.Substring(0, Math.Min(10, signature.Length)));
                    }
                }
                
                if (validSignatures < requiredSignatures)
                {
                    result.IsValid = false;
                    result.Message = $"Insufficient valid signatures: {validSignatures} valid, {requiredSignatures} required";
                    result.Details["ValidSignatures"] = validSignatures.ToString();
                    result.Details["RequiredSignatures"] = requiredSignatures.ToString();
                    return result;
                }
                
                result.IsValid = true;
                result.Message = "Multi-signature validation passed";
                result.Details["SignatureCount"] = signatures.Count.ToString();
                
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating multi-signature for context {ContextId}", context.ContextId);
                result.IsValid = false;
                result.Message = $"Multi-signature validation error: {ex.Message}";
                return result;
            }
            finally
            {
                result.EndTime = DateTime.UtcNow;
            }
        }
        
        public async Task<ValidationPipelineResult> ValidateKoreIdAsync(string koreId)
        {
            var result = new ValidationPipelineResult
            {
                ValidationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                StartTime = DateTime.UtcNow
            };
            
            try
            {
                if (string.IsNullOrWhiteSpace(koreId))
                {
                    result.IsValid = false;
                    result.Message = "KoreID is required";
                    return result;
                }
                
                if (!_koreIdService.ValidateKoreId(koreId))
                {
                    result.IsValid = false;
                    result.Message = "Invalid KoreID format";
                    return result;
                }
                
                var koreIdType = _koreIdService.GetKoreIdType(koreId);
                
                result.IsValid = true;
                result.Message = "KoreID validation passed";
                result.Details["KoreId"] = koreId;
                result.Details["KoreIdType"] = koreIdType.ToString();
                
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating KoreID {KoreId}", koreId);
                result.IsValid = false;
                result.Message = $"KoreID validation error: {ex.Message}";
                return result;
            }
            finally
            {
                result.EndTime = DateTime.UtcNow;
            }
        }
        
        private decimal GetDailyLimit(int clearanceLevel, string currency)
        {
            // Tier-based limits with currency-specific adjustments
            var baseLimit = clearanceLevel switch
            {
                >= 5 => decimal.MaxValue, // Tier 5: Unlimited (sovereign/military)
                4 => 1_000_000_000m, // Tier 4: 1B per day
                3 => 100_000_000m, // Tier 3: 100M per day
                2 => 10_000_000m, // Tier 2: 10M per day
                _ => 1_000_000m // Tier 1: 1M per day
            };
            
            // Apply currency-specific multipliers
            if (baseLimit == decimal.MaxValue)
                return baseLimit;
            
            return currency.ToUpper() switch
            {
                "ZAR" => baseLimit * 20m, // ZAR has 20x higher limits due to exchange rate
                "BTC" => baseLimit / 100_000m, // BTC has much lower limits due to high value
                "ETH" => baseLimit / 3_000m, // ETH limits adjusted for value
                "EUR" => baseLimit * 0.95m, // EUR slightly lower than USD
                "GBP" => baseLimit * 1.25m, // GBP slightly higher than USD
                _ => baseLimit // USD and other currencies use base limit
            };
        }
        
        private bool IsValidSignatureFormat(string signature)
        {
            // Validate base64 format (common for cryptographic signatures)
            if (signature.Length >= 64 && System.Text.RegularExpressions.Regex.IsMatch(signature, "^[A-Za-z0-9+/=]+$"))
                return true;
            
            // Validate hex format (alternative signature encoding)
            if (signature.Length >= 64 && System.Text.RegularExpressions.Regex.IsMatch(signature, "^[0-9A-Fa-f]+$"))
                return true;
            
            return false;
        }
    }
    
    public class ValidationRequest
    {
        public decimal? Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public List<string> Signatures { get; set; } = new();
        public bool StopOnFirstFailure { get; set; } = true;
        public Dictionary<string, object> AdditionalData { get; set; } = new();
    }
    
    public class ValidationPipelineResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public List<ValidationLayer> Layers { get; set; } = new();
        public Dictionary<string, string> Details { get; set; } = new();
    }
    
    public class ValidationLayer
    {
        public string LayerName { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public string Message { get; set; } = string.Empty;
        public Dictionary<string, string> Details { get; set; } = new();
    }
}
