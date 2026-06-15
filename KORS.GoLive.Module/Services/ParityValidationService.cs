using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 12 — Parity Validation.
/// Verifies alignment between rails, core ledgers, general ledgers,
/// nostro accounts, and vault mirrors. All balances must converge.
/// If not converged → corridor remains frozen.
/// </summary>
public interface IParityValidationService
{
    Task<ParityValidationResult> ValidateCorridorParityAsync(string corridor, CanonicalLedgerView snapshot, CancellationToken ct = default);
    Task<List<ParityValidationResult>> ValidateAllParityAsync(List<CanonicalLedgerView> snapshots, CancellationToken ct = default);
}

public class ParityValidationService : IParityValidationService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<ParityValidationService> _logger;

    public ParityValidationService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<ParityValidationService> logger)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<List<ParityValidationResult>> ValidateAllParityAsync(
        List<CanonicalLedgerView> snapshots, CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 12] Starting parity validation for {Count} corridors", snapshots.Count);

        var results = new List<ParityValidationResult>();
        foreach (var snapshot in snapshots)
        {
            var result = await ValidateCorridorParityAsync(snapshot.Corridor, snapshot, ct);
            results.Add(result);
        }

        var converged = results.Count(r => r.AllConverged);
        _logger.LogInformation("[SECTION 12] Parity validation complete: {Converged}/{Total} corridors converged",
            converged, results.Count);

        await _auditTrail.LogAsync("ParityValidationComplete", new
        {
            TotalCorridors = results.Count,
            ConvergedCorridors = converged,
            FrozenCorridors = results.Count - converged
        });

        return results;
    }

    public async Task<ParityValidationResult> ValidateCorridorParityAsync(
        string corridor, CanonicalLedgerView snapshot, CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 12] Validating parity for corridor {Corridor}", corridor);

        var layerBalances = new Dictionary<string, decimal>
        {
            ["Rail"] = snapshot.RailState.Balance,
            ["CoreLedger"] = snapshot.CoreLedgerState.Balance,
            ["GeneralLedger"] = snapshot.GeneralLedgerState.Balance,
            ["Nostro"] = snapshot.NostroState.Balance,
            ["VaultMirror"] = snapshot.VaultMirrorState.Balance
        };

        var checks = new List<ParityCheck>();
        var layers = layerBalances.ToList();

        for (int i = 0; i < layers.Count; i++)
        {
            for (int j = i + 1; j < layers.Count; j++)
            {
                var variance = Math.Abs(layers[i].Value - layers[j].Value);
                // Convergence tolerance: 0.01% of the larger balance
                var maxBalance = Math.Max(Math.Abs(layers[i].Value), Math.Abs(layers[j].Value));
                var tolerance = maxBalance * 0.0001m;
                var converged = variance <= tolerance;

                checks.Add(new ParityCheck(
                    CheckId: $"PC-{corridor}-{layers[i].Key}-{layers[j].Key}",
                    Layer1: layers[i].Key,
                    Layer2: layers[j].Key,
                    Balance1: layers[i].Value,
                    Balance2: layers[j].Value,
                    Variance: variance,
                    Converged: converged,
                    Explanation: converged
                        ? $"Aligned within tolerance ({tolerance:N2})"
                        : $"VARIANCE: {variance:N2} exceeds tolerance ({tolerance:N2})"));
            }
        }

        var allConverged = checks.All(c => c.Converged);
        var maxVariance = checks.Any() ? checks.Max(c => c.Variance) : 0;

        var validationPayload = JsonSerializer.Serialize(new { corridor, allConverged, maxVariance });
        var lickSignature = _lickSigner.Sign(validationPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var result = new ParityValidationResult(
            ValidationId: $"PV-{corridor}-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Corridor: corridor,
            AllConverged: allConverged,
            LayerBalances: layerBalances,
            MaxVariance: maxVariance,
            Checks: checks,
            ValidatedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        if (!allConverged)
        {
            _logger.LogWarning("[SECTION 12] Corridor {Corridor} NOT CONVERGED — remains FROZEN (max variance: {Variance:N2})",
                corridor, maxVariance);
        }
        else
        {
            _logger.LogInformation("[SECTION 12] Corridor {Corridor} CONVERGED", corridor);
        }

        await _auditTrail.LogAsync("CorridorParityValidation", new
        {
            result.ValidationId,
            result.Corridor,
            result.AllConverged,
            result.MaxVariance,
            CheckCount = checks.Count,
            FailedChecks = checks.Count(c => !c.Converged)
        });

        return result;
    }
}
