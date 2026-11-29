using KoreVeritas.Module.Models;

namespace KoreVeritas.Module.Services;

public interface IVeritasService
{
    /// <summary>
    /// Emit a Verifiable Narrative Object.
    /// Fail closed if OmniView drift indicates divergence — divergence itself becomes a DivergenceProof.
    /// PII and financial amounts must NEVER appear in the VNO.
    /// </summary>
    Task<VnoProof> EmitProofAsync(EmitProofRequest request, CancellationToken ct = default);

    /// <summary>Get a previously emitted VNO proof by proof ID.</summary>
    Task<VnoProof?> GetProofAsync(string proofId, CancellationToken ct = default);
}
