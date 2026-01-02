using System;
using System.Collections.Generic;

namespace Common.Fabric.Models
{
    /// <summary>
    /// Global context that travels with every operation across all KoreNet modules
    /// Combines KorePassport, SymbolicContext, and operational metadata
    /// </summary>
    public class GlobalContext
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string OperationId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        
        // Passport information
        public KorePassport? Passport { get; set; }
        
        // Symbolic context
        public SymbolicContext? Symbolic { get; set; }
        
        // Operational metadata
        public Dictionary<string, object> Metadata { get; set; } = new();
        
        // Trace information
        public List<string> TraceChain { get; set; } = new();
        
        // Security context
        public SecurityContext Security { get; set; } = new();
        
        // Compliance context
        public ComplianceContext Compliance { get; set; } = new();
        
        public void AddTrace(string moduleName, string operation)
        {
            TraceChain.Add($"{DateTime.UtcNow:O}|{moduleName}|{operation}");
        }
        
        public void AddMetadata(string key, object value)
        {
            Metadata[key] = value;
        }
    }
    
    /// <summary>
    /// KorePassport - Global authentication and authorization passport
    /// Combines JWT, mTLS, LICK, KoreID, and role-based access control
    /// </summary>
    public class KorePassport
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public DateTime ExpiresAt { get; set; } = DateTime.UtcNow.AddHours(24);
        
        // Identity
        public string KoreId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        
        // Authentication layers
        public JwtAuthentication? Jwt { get; set; }
        public MtlsAuthentication? Mtls { get; set; }
        public LickAuthentication? Lick { get; set; }
        
        // Authorization
        public List<string> Roles { get; set; } = new();
        public List<string> Groups { get; set; } = new();
        public List<string> Jurisdictions { get; set; } = new();
        public int ClearanceLevel { get; set; } = 1; // 1-5 (Tier1-Tier5)
        
        // Allowed operations
        public List<string> AllowedRails { get; set; } = new(); // SWIFT, SEPA, blockchain networks
        public Dictionary<string, decimal> TransactionLimits { get; set; } = new();
        
        // Device/Environment
        public string DeviceId { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string UserAgent { get; set; } = string.Empty;
        
        public bool IsValid()
        {
            return DateTime.UtcNow < ExpiresAt && !string.IsNullOrEmpty(KoreId);
        }
        
        public bool HasRole(string role)
        {
            return Roles.Contains(role);
        }
        
        public bool HasClearanceLevel(int requiredLevel)
        {
            return ClearanceLevel >= requiredLevel;
        }
    }
    
    public class JwtAuthentication
    {
        public string Token { get; set; } = string.Empty;
        public string Issuer { get; set; } = string.Empty;
        public string Audience { get; set; } = string.Empty;
        public Dictionary<string, string> Claims { get; set; } = new();
    }
    
    public class MtlsAuthentication
    {
        public string CertificateThumbprint { get; set; } = string.Empty;
        public string CertificateSubject { get; set; } = string.Empty;
        public DateTime CertificateExpiry { get; set; }
        public bool IsValid { get; set; }
    }
    
    public class LickAuthentication
    {
        public string Timestamp { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string KeyId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
    }
    
    /// <summary>
    /// Symbolic context for semantic classification and graph relationships
    /// </summary>
    public class SymbolicContext
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        
        // Symbolic attributes
        public List<string> SymbolicTags { get; set; } = new(); // "flashloan", "credit-line", "sovereign", etc.
        public string LegalPersona { get; set; } = string.Empty; // "institutional", "retail", "sovereign"
        public string MissionProfile { get; set; } = string.Empty; // "military", "commercial", "sovereign"
        public int RiskTier { get; set; } = 1;
        public string ProductType { get; set; } = string.Empty;
        public string ScenarioType { get; set; } = string.Empty;
        
        // Graph relationships
        public List<string> RelatedKoreIds { get; set; } = new();
        public Dictionary<string, string> Relationships { get; set; } = new();
        
        // AI/ML signals
        public Dictionary<string, double> AiRiskScores { get; set; } = new();
        public List<string> AnomalyFlags { get; set; } = new();
        
        // Regulatory classification
        public List<string> RegulatoryCategories { get; set; } = new();
        public string ComplianceLevel { get; set; } = "standard";
        
        public void AddTag(string tag)
        {
            if (!SymbolicTags.Contains(tag))
                SymbolicTags.Add(tag);
        }
        
        public void AddRelationship(string koreId, string relationshipType)
        {
            if (!RelatedKoreIds.Contains(koreId))
                RelatedKoreIds.Add(koreId);
            Relationships[koreId] = relationshipType;
        }
    }
    
    public class SecurityContext
    {
        public string SecurityLevel { get; set; } = "standard"; // standard, enhanced, military, quantum
        public bool RequireMultiSig { get; set; }
        public int RequiredSignatures { get; set; } = 1;
        public List<string> RequiredSigners { get; set; } = new();
        public bool QuantumSecured { get; set; }
        public string EncryptionLevel { get; set; } = "AES256";
    }
    
    public class ComplianceContext
    {
        public bool KycVerified { get; set; }
        public bool AmlCleared { get; set; }
        public bool SanctionsCleared { get; set; }
        public List<string> ComplianceChecks { get; set; } = new();
        public Dictionary<string, string> RegulatoryApprovals { get; set; } = new();
        public string ComplianceOfficer { get; set; } = string.Empty;
        public DateTime LastComplianceCheck { get; set; }
    }
}
