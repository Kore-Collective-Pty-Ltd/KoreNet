using System.Collections.Generic;

namespace Common.Fabric.Models
{
    public class ComplianceValidationResult
    {
        public bool IsCompliant { get; set; }

        public string ProofHash { get; set; } = string.Empty;

        public List<string> Issues { get; set; } = new();
    }
}
