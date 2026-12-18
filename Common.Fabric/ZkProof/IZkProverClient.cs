using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.ZkProof
{
    /// <summary>
    /// Client interface for external ZK-SNARK prover service
    /// Connects to production ZK prover infrastructure for Groth16 proof generation on BN254 curve
    /// As per U.B.L. Whitepaper V2.0 Layer 2 - Settlement Core Layer
    /// </summary>
    public interface IZkProverClient
    {
        Task<ZkProverProofResult> GenerateGroth16ProofAsync(ZkProverRequest request, CancellationToken ct = default);
        Task<ZkProverVerificationResult> VerifyGroth16ProofAsync(ZkProverVerificationRequest request, CancellationToken ct = default);
        Task<ZkProverProofResult> GenerateComplianceProofAsync(ZkComplianceProverRequest request, CancellationToken ct = default);
        Task<ZkProverProofResult> GenerateReserveProofAsync(ZkReserveProverRequest request, CancellationToken ct = default);
        Task<ZkProverProofResult> AggregateProofsAsync(ZkAggregationRequest request, CancellationToken ct = default);
        Task<ZkProverHealthResult> CheckHealthAsync(CancellationToken ct = default);
    }

    public class ZkProverRequest
    {
        public string CircuitType { get; set; } = "settlement_v1";
        public Dictionary<string, string> PublicInputs { get; set; } = new();
        public Dictionary<string, string> PrivateInputs { get; set; } = new();
        public string Protocol { get; set; } = "groth16";
        public string Curve { get; set; } = "bn254";
    }

    public class ZkProverProofResult
    {
        public bool Success { get; set; }
        public string ProofId { get; set; } = string.Empty;
        public string ProofA_X { get; set; } = string.Empty;
        public string ProofA_Y { get; set; } = string.Empty;
        public List<string> ProofB_X { get; set; } = new();
        public List<string> ProofB_Y { get; set; } = new();
        public string ProofC_X { get; set; } = string.Empty;
        public string ProofC_Y { get; set; } = string.Empty;
        public string PublicInputsHash { get; set; } = string.Empty;
        public string ProofHash { get; set; } = string.Empty;
        public List<string> WitnessElements { get; set; } = new();
        public long GenerationTimeMs { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ZkProverProof
    {
        public ZkG1Point A { get; set; } = new();
        public ZkG2Point B { get; set; } = new();
        public ZkG1Point C { get; set; } = new();
        public string Protocol { get; set; } = "groth16";
        public string Curve { get; set; } = "bn254";
    }

    public class ZkG1Point
    {
        public string X { get; set; } = string.Empty;
        public string Y { get; set; } = string.Empty;
    }

    public class ZkG2Point
    {
        public string[] X { get; set; } = Array.Empty<string>();
        public string[] Y { get; set; } = Array.Empty<string>();
    }

    public class ZkProverVerificationRequest
    {
        public string ProofA_X { get; set; } = string.Empty;
        public string ProofA_Y { get; set; } = string.Empty;
        public List<string> ProofB_X { get; set; } = new();
        public List<string> ProofB_Y { get; set; } = new();
        public string ProofC_X { get; set; } = string.Empty;
        public string ProofC_Y { get; set; } = string.Empty;
        public string PublicInputsHash { get; set; } = string.Empty;
        public string Protocol { get; set; } = "groth16";
        public string Curve { get; set; } = "bn254";
    }

    public class ZkProverVerificationResult
    {
        public bool Success { get; set; }
        public bool IsValid { get; set; }
        public long VerificationTimeMs { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ZkComplianceProverRequest
    {
        public string JurisdictionCode { get; set; } = string.Empty;
        public string ComplianceRulesHash { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public List<string> ComplianceChecks { get; set; } = new();
        public bool AllChecksPassed { get; set; }
    }

    public class ZkReserveProverRequest
    {
        public string ReserveBalanceHash { get; set; } = string.Empty;
        public string ThresholdHash { get; set; } = string.Empty;
        public string CustodianId { get; set; } = string.Empty;
        public string AssetType { get; set; } = string.Empty;
        public bool MeetsThreshold { get; set; }
    }

    public class ZkAggregationRequest
    {
        public List<string> ProofIds { get; set; } = new();
        public List<string> ProofHashes { get; set; } = new();
        public string AggregationType { get; set; } = "recursive_snark";
    }

    public class ZkProverHealthResult
    {
        public bool IsHealthy { get; set; }
        public string Version { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int QueueDepth { get; set; }
        public long AverageProofTimeMs { get; set; }
    }
}
