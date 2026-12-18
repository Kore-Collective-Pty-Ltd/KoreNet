using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class KipResyncRequest
    {
        public string ResyncId { get; set; } = string.Empty;
        public string Mode { get; set; } = "detect-and-complete";
        public List<string> Uetrs { get; set; } = new();
        public List<string> TransactionReferences { get; set; } = new();
        // Support singular uetr field for convenience (will be added to Uetrs list)
        public string? Uetr { get; set; }
        // Support singular trn field for convenience
        public string? Trn { get; set; }
        public string? Pid { get; set; }
        public string? KoreId { get; set; }
        public string? Beneficiary { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? BeneficiaryName { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? SourceBic { get; set; }
        public string? DestinationBic { get; set; }
        public string? SourceAccount { get; set; }
        public string? DestinationAccount { get; set; }
        public List<string> Phases { get; set; } = new();
        public bool DetectMissingStages { get; set; } = true;
        public bool RebuildMissing { get; set; } = true;
        public bool ReconcileAndReport { get; set; } = true;
        public List<string> GenerateArtifacts { get; set; } = new();
        public bool AnchorToUll { get; set; } = true;
        public bool IncludeKyc { get; set; } = true;
        public bool IncludeAml { get; set; } = true;
        public string EscrowId { get; set; } = string.Empty;
    }

    public class KipResyncResult
    {
        public string ResyncId { get; set; } = string.Empty;
        public string Mode { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public List<KipResyncPhaseResult> PhaseResults { get; set; } = new List<KipResyncPhaseResult>();
        public Dictionary<string, string> ArtifactsGenerated { get; set; } = new Dictionary<string, string>();
        public List<string>? MissingStagesDetected { get; set; }
        public string? ReconciliationReport { get; set; }
        public string? UllAnchorHash { get; set; }
        public List<string> Errors { get; set; } = new List<string>();
    }

    public class KipResyncPhaseResult
    {
        public string Phase { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public int ArtifactsGenerated { get; set; }
        public string Details { get; set; } = string.Empty;
    }
}
