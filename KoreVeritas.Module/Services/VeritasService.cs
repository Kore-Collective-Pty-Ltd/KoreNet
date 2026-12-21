using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Messaging;
using ControlPlaneEvents;
using ControlPlaneEvents.Models;
using ControlPlaneEvents.Publisher;
using FleetToolsClient;
using FleetToolsClient.Models;
using KoreVeritas.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreVeritas.Module.Services;

/// <summary>
/// KoreVeritas — Public Truth / Proof Emission.
/// Emits Verifiable Narrative Objects (VNOs) to the control plane.
/// Fail closed: if OmniView drift is detected, emits a DivergenceProof and blocks the original emission.
/// PII and financial amounts are structurally excluded.
/// </summary>
public sealed class VeritasService : IVeritasService
{
    private readonly IMessageBus _bus;
    private readonly IControlPlaneEventPublisher _cpEvents;
    private readonly IFleetToolsClient _fleet;
    private readonly ILogger<VeritasService> _logger;

    private readonly Dictionary<string, VnoProof> _proofs = new();
    private readonly object _lock = new();

    // OmniView drift threshold — production: loaded from configuration + Sentinel gate.
    private bool _omniviewDriftActive = false;

    /// <summary>For testing only: injects OmniView drift state without a Sentinel event.</summary>
    internal void SetOmniViewDrift(bool active) => _omniviewDriftActive = active;

    public VeritasService(
        IMessageBus bus,
        IControlPlaneEventPublisher cpEvents,
        IFleetToolsClient fleet,
        ILogger<VeritasService> logger)
    {
        _bus = bus;
        _cpEvents = cpEvents;
        _fleet = fleet;
        _logger = logger;
    }

    public async Task<VnoProof> EmitProofAsync(EmitProofRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Veritas: proof emission requested type={ProofType} correlationId={CorrelationId}",
            request.ProofType, request.CorrelationId);

        // Fail closed: if OmniView drift is active, emit divergence proof and reject the original.
        if (_omniviewDriftActive && request.ProofType != VnoProofType.DivergenceProof)
        {
            var divergence = await EmitDivergenceProofAsync(request.CorrelationId, request.Source, ct)
                .ConfigureAwait(false);

            _logger.LogError(
                "Veritas: OmniView drift active — proof emission blocked, divergence proof emitted proofId={ProofId}",
                divergence.ProofId);

            throw new InvalidOperationException(
                $"OmniView drift detected. Proof emission blocked. DivergenceProof emitted: {divergence.ProofId}");
        }

        // Structural guard: strip any claim keys that look like PII or financial amounts.
        var safeClaims = SanitiseClaims(request.Claims);

        var proof = new VnoProof
        {
            CorrelationId = request.CorrelationId,
            ProofType = request.ProofType,
            SubjectHash = request.SubjectHash,
            Claims = safeClaims,
            EvidenceRefs = request.EvidenceRefs,
            Signatures = ComputeSignatures(request),
            OmniviewDriftOk = !_omniviewDriftActive,
            Source = request.Source
        };

        lock (_lock)
        {
            _proofs[proof.ProofId] = proof;
        }

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.VnoProofEmitted,
            request.CorrelationId,
            "KoreVeritas",
            "INFO",
            new { proof.ProofId, proof.ProofType, proof.SubjectHash, proof.Source },
            request.EvidenceRefs,
            ct).ConfigureAwait(false);

        return proof;
    }

    public Task<VnoProof?> GetProofAsync(string proofId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            _proofs.TryGetValue(proofId, out var proof);
            return Task.FromResult(proof);
        }
    }

    private async Task<VnoProof> EmitDivergenceProofAsync(string correlationId, string source, CancellationToken ct)
    {
        var proof = new VnoProof
        {
            CorrelationId = correlationId,
            ProofType = VnoProofType.DivergenceProof,
            SubjectHash = ComputeSubjectHash($"DIVERGENCE:{correlationId}:{DateTimeOffset.UtcNow:O}"),
            Claims = new Dictionary<string, string>
            {
                ["divergence_detected_at"] = DateTimeOffset.UtcNow.ToString("O"),
                ["omniview_status"] = "DRIFT_ACTIVE"
            },
            OmniviewDriftOk = false,
            Source = source
        };

        lock (_lock)
        {
            _proofs[proof.ProofId] = proof;
        }

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.DivergenceProofEmitted,
            correlationId,
            "KoreVeritas",
            "CRITICAL",
            new { proof.ProofId, OmniviewDrift = true },
            ct: ct).ConfigureAwait(false);

        return proof;
    }

    /// <summary>Removes PII-adjacent claim keys to prevent leakage into public VNOs.</summary>
    private static IReadOnlyDictionary<string, string> SanitiseClaims(
        IReadOnlyDictionary<string, string> claims)
    {
        var blocked = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "amount", "balance", "account", "iban", "bic", "swift", "name",
            "email", "phone", "address", "id_number", "passport", "ssn", "tax_id"
        };

        return claims
            .Where(kv => !blocked.Contains(kv.Key))
            .ToDictionary(kv => kv.Key, kv => kv.Value);
    }

    private static IReadOnlyList<string> ComputeSignatures(EmitProofRequest request)
    {
        // Production: delegated to LICK service. Here: deterministic hash-based placeholder.
        var raw = $"{request.CorrelationId}|{request.ProofType}|{request.SubjectHash}";
        var hash = ComputeSubjectHash(raw);
        return [$"VERITAS-SIG:{hash}"];
    }

    private static string ComputeSubjectHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
