using System;
using System.Collections.Generic;

namespace KoreNet.API.Services
{
    
    public class VaultOperationResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public Dictionary<string, object> Results { get; set; } = new();
    }

    public class QuantumIntegrationResult
    {
        public string IntegrationId { get; set; } = string.Empty;
        public string ModuleId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string QuantumSecurityLevel { get; set; } = string.Empty;
        public string EncryptionAlgorithm { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
        public DateTime Timestamp { get; set; }
        public List<QuantumLayerResult> Layers { get; set; } = new();
        public bool AllLayersIntegrated { get; set; }
    }

    public class QuantumLayerResult
    {
        public string LayerName { get; set; } = string.Empty;
        public int LayerLevel { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

    public enum SecurityLevel
    {
        Basic = 1,
        Standard = 2,
        Advanced = 2,
        Enhanced = 3,
        Expert = 3,
        Enterprise = 4,
        Master = 4,
        MilitaryGrade = 6,
        Military = 6,
        WorldExpert = 5,
        QuantumResistant = 7
    }
}
