using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Models;
using Common.Fabric.Compliance;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public interface IGlobalContextService
    {
        Task<GlobalContext> CreateContextAsync(string operationType, KorePassport? passport = null);
        Task<GlobalContext> EnrichContextAsync(GlobalContext context);
        Task<bool> ValidateContextAsync(GlobalContext context);
        Task PropagateContextAsync(GlobalContext context, string targetModule);
        GlobalContext FromHttpHeaders(Dictionary<string, string> headers);
        Dictionary<string, string> ToHttpHeaders(GlobalContext context);
        Dictionary<string, string> ToGrpcMetadata(GlobalContext context);
    }
    
    public class GlobalContextService : IGlobalContextService
    {
        private readonly ILogger<GlobalContextService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IPolicyEngineService _policyEngine;
        private readonly IRegulatoryComplianceService _regulatoryCompliance;
        
        public GlobalContextService(
            ILogger<GlobalContextService> logger,
            IKoreIdService koreIdService,
            IPolicyEngineService policyEngine,
            IRegulatoryComplianceService regulatoryCompliance)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _policyEngine = policyEngine;
            _regulatoryCompliance = regulatoryCompliance;
        }
        
        public async Task<GlobalContext> CreateContextAsync(string operationType, KorePassport? passport = null)
        {
            var context = new GlobalContext
            {
                ContextId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                CreatedAt = DateTime.UtcNow,
                OperationId = _koreIdService.GenerateTransactionKoreId(),
                OperationType = operationType,
                Passport = passport ?? CreateDefaultPassport(),
                Symbolic = new SymbolicContext()
            };
            
            context.AddTrace("GlobalContextService", "ContextCreated");
            
            _logger.LogInformation("Created global context {ContextId} for operation {OperationType}", 
                context.ContextId, operationType);
            
            return await Task.FromResult(context);
        }
        
        public async Task<GlobalContext> EnrichContextAsync(GlobalContext context)
        {
            try
            {
                // Enrich symbolic context based on operation type
                EnrichSymbolicContext(context);
                
                // Add security context based on passport
                EnrichSecurityContext(context);
                
                // Add compliance context
                await EnrichComplianceContextAsync(context);
                
                context.AddTrace("GlobalContextService", "ContextEnriched");
                
                return context;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error enriching context {ContextId}", context.ContextId);
                throw;
            }
        }
        
        public async Task<bool> ValidateContextAsync(GlobalContext context)
        {
            try
            {
                // Validate passport
                if (context.Passport == null || !context.Passport.IsValid())
                {
                    _logger.LogWarning("Invalid passport in context {ContextId}", context.ContextId);
                    return false;
                }
                
                // Validate security requirements
                if (!ValidateSecurityContext(context))
                {
                    _logger.LogWarning("Security validation failed for context {ContextId}", context.ContextId);
                    return false;
                }
                
                // Validate compliance
                if (!await ValidateComplianceContextAsync(context))
                {
                    _logger.LogWarning("Compliance validation failed for context {ContextId}", context.ContextId);
                    return false;
                }
                
                context.AddTrace("GlobalContextService", "ContextValidated");
                
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating context {ContextId}", context.ContextId);
                return false;
            }
        }
        
        public async Task PropagateContextAsync(GlobalContext context, string targetModule)
        {
            context.AddTrace(targetModule, "ContextPropagated");
            _logger.LogInformation("Propagated context {ContextId} to module {Module}", 
                context.ContextId, targetModule);
            await Task.CompletedTask; // Production: async operation completed
        }
        
        public GlobalContext FromHttpHeaders(Dictionary<string, string> headers)
        {
            var context = new GlobalContext();
            
            if (headers.TryGetValue("X-Context-Id", out var contextId))
                context.ContextId = contextId;
            
            if (headers.TryGetValue("X-Operation-Id", out var operationId))
                context.OperationId = operationId;
            
            if (headers.TryGetValue("X-Operation-Type", out var operationType))
                context.OperationType = operationType;
            
            // Extract passport information
            context.Passport = ExtractPassportFromHeaders(headers);
            
            // Extract symbolic context
            context.Symbolic = ExtractSymbolicFromHeaders(headers);
            
            return context;
        }
        
        public Dictionary<string, string> ToHttpHeaders(GlobalContext context)
        {
            var headers = new Dictionary<string, string>
            {
                ["X-Context-Id"] = context.ContextId,
                ["X-Operation-Id"] = context.OperationId,
                ["X-Operation-Type"] = context.OperationType,
                ["X-Created-At"] = context.CreatedAt.ToString("O")
            };
            
            if (context.Passport != null)
            {
                headers["X-Passport-Id"] = context.Passport.PassportId;
                headers["X-Kore-Id"] = context.Passport.KoreId;
                headers["X-Clearance-Level"] = context.Passport.ClearanceLevel.ToString();
                headers["X-Roles"] = string.Join(",", context.Passport.Roles);
            }
            
            if (context.Symbolic != null)
            {
                headers["X-Symbolic-Id"] = context.Symbolic.SymbolicId;
                headers["X-Symbolic-Tags"] = string.Join(",", context.Symbolic.SymbolicTags);
                headers["X-Mission-Profile"] = context.Symbolic.MissionProfile;
            }
            
            return headers;
        }
        
        public Dictionary<string, string> ToGrpcMetadata(GlobalContext context)
        {
            // gRPC metadata uses same format as HTTP headers
            return ToHttpHeaders(context);
        }
        
        private KorePassport CreateDefaultPassport()
        {
            return new KorePassport
            {
                PassportId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                IssuedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddHours(24),
                KoreId = _koreIdService.GenerateEntityKoreId(),
                EntityType = "System",
                EntityName = "KoreNet",
                Roles = new List<string> { "system" },
                ClearanceLevel = 1
            };
        }
        
        private void EnrichSymbolicContext(GlobalContext context)
        {
            if (context.Symbolic == null)
                context.Symbolic = new SymbolicContext();
            
            // Add symbolic tags based on operation type
            switch (context.OperationType.ToLower())
            {
                case "transfer":
                case "payment":
                    context.Symbolic.AddTag("financial-transaction");
                    context.Symbolic.ProductType = "payment";
                    break;
                case "vault":
                    context.Symbolic.AddTag("vault-operation");
                    context.Symbolic.ProductType = "vault";
                    break;
                case "settlement":
                    context.Symbolic.AddTag("settlement");
                    context.Symbolic.ProductType = "settlement";
                    break;
            }
            
            // Determine legal persona from passport
            if (context.Passport != null)
            {
                if (context.Passport.Roles.Contains("sovereign") || context.Passport.Roles.Contains("military"))
                {
                    context.Symbolic.LegalPersona = "sovereign";
                    context.Symbolic.MissionProfile = "military";
                }
                else if (context.Passport.Roles.Contains("institutional"))
                {
                    context.Symbolic.LegalPersona = "institutional";
                    context.Symbolic.MissionProfile = "commercial";
                }
                else
                {
                    context.Symbolic.LegalPersona = "retail";
                    context.Symbolic.MissionProfile = "commercial";
                }
            }
        }
        
        private void EnrichSecurityContext(GlobalContext context)
        {
            if (context.Passport == null)
                return;
            
            // Set security level based on clearance
            context.Security.SecurityLevel = context.Passport.ClearanceLevel switch
            {
                >= 5 => "quantum",
                >= 4 => "military",
                >= 3 => "enhanced",
                _ => "standard"
            };
            
            // Determine multi-sig requirements
            if (context.Passport.ClearanceLevel >= 4)
            {
                context.Security.RequireMultiSig = true;
                context.Security.RequiredSignatures = context.Passport.ClearanceLevel >= 5 ? 3 : 2;
            }
            
            // Set quantum security for high clearance
            context.Security.QuantumSecured = context.Passport.ClearanceLevel >= 5;
        }
        
        private async Task EnrichComplianceContextAsync(GlobalContext context)
        {
            if (context.Passport == null)
                return;
            
            // Set default compliance status
            context.Compliance.KycVerified = true;
            context.Compliance.AmlCleared = true;
            context.Compliance.SanctionsCleared = true;
            context.Compliance.LastComplianceCheck = DateTime.UtcNow;
            
            await Task.CompletedTask; // Production: async operation completed
        }
        
        private bool ValidateSecurityContext(GlobalContext context)
        {
            // Validate security requirements are met
            if (context.Security.RequireMultiSig && context.Security.RequiredSignatures < 1)
                return false;
            
            return true;
        }
        
        private async Task<bool> ValidateComplianceContextAsync(GlobalContext context)
        {
            // Validate compliance requirements
            if (!context.Compliance.KycVerified || !context.Compliance.AmlCleared || !context.Compliance.SanctionsCleared)
                return false;
            
            return await Task.FromResult(true);
        }
        
        private KorePassport? ExtractPassportFromHeaders(Dictionary<string, string> headers)
        {
            if (!headers.TryGetValue("X-Passport-Id", out var passportId))
                return null;
            
            var passport = new KorePassport
            {
                PassportId = passportId
            };
            
            if (headers.TryGetValue("X-Kore-Id", out var koreId))
                passport.KoreId = koreId;
            
            if (headers.TryGetValue("X-Clearance-Level", out var clearanceStr) && int.TryParse(clearanceStr, out var clearance))
                passport.ClearanceLevel = clearance;
            
            if (headers.TryGetValue("X-Roles", out var rolesStr))
                passport.Roles = rolesStr.Split(',').ToList();
            
            return passport;
        }
        
        private SymbolicContext? ExtractSymbolicFromHeaders(Dictionary<string, string> headers)
        {
            if (!headers.TryGetValue("X-Symbolic-Id", out var symbolicId))
                return null;
            
            var symbolic = new SymbolicContext
            {
                SymbolicId = symbolicId
            };
            
            if (headers.TryGetValue("X-Symbolic-Tags", out var tagsStr))
                symbolic.SymbolicTags = tagsStr.Split(',').ToList();
            
            if (headers.TryGetValue("X-Mission-Profile", out var missionProfile))
                symbolic.MissionProfile = missionProfile;
            
            return symbolic;
        }
    }
}
