using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ILickOrchestrationService
    {
        Task<LickOrchestrationResult> CoordinateCrossModuleOperation(
            string operationId, 
            List<LickModuleOperation> operations, 
            string authorizedBy);
        Task<bool> ValidateCrossModuleSignatures(
            Dictionary<string, string> moduleSignatures, 
            string authorizedBy);
    }

    public class LickOrchestrationService : ILickOrchestrationService
    {
        private readonly ILickSignatureService _signatureService;
        private readonly ILogger<LickOrchestrationService> _logger;

        public LickOrchestrationService(
            ILickSignatureService signatureService,
            ILogger<LickOrchestrationService> logger)
        {
            _signatureService = signatureService;
            _logger = logger;
        }

        public async Task<LickOrchestrationResult> CoordinateCrossModuleOperation(
            string operationId, 
            List<LickModuleOperation> operations, 
            string authorizedBy)
        {
            _logger.LogInformation($"Coordinating cross-module operation {operationId} across {operations.Count} modules");
            
            var result = new LickOrchestrationResult
            {
                OperationId = operationId,
                StartedAt = DateTime.UtcNow,
                ModuleResults = new Dictionary<string, LickModuleResult>()
            };

            foreach (var operation in operations)
            {
                try
                {
                    var signature = await _signatureService.GenerateLickSignature(
                        $"{operationId}_{operation.ModuleName}_{operation.Data}", 
                        authorizedBy);
                    
                    result.ModuleResults[operation.ModuleName] = new LickModuleResult
                    {
                        ModuleName = operation.ModuleName,
                        Success = true,
                        Signature = signature,
                        ExecutedAt = DateTime.UtcNow
                    };
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, $"Failed to coordinate operation for module {operation.ModuleName}");
                    result.ModuleResults[operation.ModuleName] = new LickModuleResult
                    {
                        ModuleName = operation.ModuleName,
                        Success = false,
                        Error = ex.Message
                    };
                }
            }

            result.CompletedAt = DateTime.UtcNow;
            result.OverallSuccess = result.ModuleResults.Values.All(r => r.Success);
            return result;
        }

        public async Task<bool> ValidateCrossModuleSignatures(
            Dictionary<string, string> moduleSignatures, 
            string authorizedBy)
        {
            foreach (var sig in moduleSignatures)
            {
                var isValid = await _signatureService.VerifyLickSignature(sig.Value, authorizedBy);
                if (!isValid)
                {
                    _logger.LogWarning($"Invalid LICK signature for module {sig.Key}");
                    return false;
                }
            }
            return true;
        }
    }

    public class LickOrchestrationResult
    {
        public string OperationId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool OverallSuccess { get; set; }
        public Dictionary<string, LickModuleResult> ModuleResults { get; set; } = new Dictionary<string, LickModuleResult>();
    }

    public class LickModuleOperation
    {
        public string ModuleName { get; set; } = string.Empty;
        public string Data { get; set; } = string.Empty;
    }

    public class LickModuleResult
    {
        public string ModuleName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Signature { get; set; }
        public string? Error { get; set; }
        public DateTime? ExecutedAt { get; set; }
    }
}
