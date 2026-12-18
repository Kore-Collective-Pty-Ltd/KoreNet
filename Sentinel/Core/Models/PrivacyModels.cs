using System;

namespace Sentinel.Core.Models;

public class ZeroKnowledgeProofResult
{
    public string ProofId { get; set; } = string.Empty;
    public string Commitment { get; set; } = string.Empty;
    public string Challenge { get; set; } = string.Empty;
    public string Response { get; set; } = string.Empty;
    public string ClaimType { get; set; } = string.Empty;
    public DateTime GeneratedTimestamp { get; set; }
    public string Protocol { get; set; } = string.Empty;
}

public class HomomorphicEncryptionResult
{
    public string Ciphertext { get; set; } = string.Empty;
    public string PublicKey { get; set; } = string.Empty;
    public string EncryptionScheme { get; set; } = string.Empty;
    public bool CanPerformAddition { get; set; }
    public bool CanPerformMultiplication { get; set; }
    public DateTime EncryptedTimestamp { get; set; }
}

public class SecureMultiPartyComputationResult
{
    public string ComputationId { get; set; } = string.Empty;
    public int ParticipantCount { get; set; }
    public string ProtocolUsed { get; set; } = string.Empty;
    public bool ResultAvailable { get; set; }
    public bool PrivacyPreserved { get; set; }
    public DateTime ComputedTimestamp { get; set; }
    public double AggregatedRiskScore { get; set; }
}

public class DifferentialPrivacyResult
{
    public double OriginalValue { get; set; }
    public double NoisyValue { get; set; }
    public double Epsilon { get; set; }
    public double PrivacyBudget { get; set; }
    public string Mechanism { get; set; } = string.Empty;
    public DateTime AppliedTimestamp { get; set; }
}
