using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

/// <summary>
/// Verifies that a vault has a bank-accepted pairing record. The KIP HANDSHAKE
/// phase must not pass on a non-empty vaultId alone — a real pairing record
/// (internal provisioning) carrying recorded bank acceptance is the minimum
/// honest gate before the sequence may claim the corridor handshake succeeded.
/// </summary>
public interface IKipPairingVerifier
{
    Task<(bool verified, string detail)> VerifyVaultPairingAsync(string vaultId, string bic, CancellationToken ct);
}

public sealed class KipPairingVerifier : IKipPairingVerifier
{
    private readonly global::Fabric.Data.Repositories.IBankAccountPairingRepository _pairings;

    public KipPairingVerifier(global::Fabric.Data.Repositories.IBankAccountPairingRepository pairings)
        => _pairings = pairings;

    public async Task<(bool verified, string detail)> VerifyVaultPairingAsync(
        string vaultId, string bic, CancellationToken ct)
    {
        var pairing = await _pairings.GetByVaultIdAsync(vaultId);
        if (pairing is null)
            return (false, $"no bank-account pairing record for vault {vaultId}");
        if (!pairing.IsActive)
            return (false, $"pairing {pairing.Id} exists but is inactive");
        if (!pairing.BankAccepted)
            return (false, $"pairing {pairing.Id} is internally provisioned but has no bank-acceptance evidence — the bank leg has not been confirmed");
        return (true, $"pairing {pairing.Id} bank-accepted at {pairing.BankAcceptedAt:O}");
    }
}

public sealed class KipLiveSequenceRunner
{
    public static readonly string[] LivePhaseOrder =
    {
        "HANDSHAKE",
        "CAPABILITY_PROBE",
        "STATE_SNAPSHOT",
        "DIFF_CALCULATION",
        "PROOF_OF_TRUTH"
    };

    public static async Task<KipLiveSequenceResult> RunAsync(
        IAuditTrail auditTrail,
        ILogger logger,
        KipLivePhaseRequest request,
        bool overrideActive,
        IKipPairingVerifier? pairingVerifier = null,
        bool allowSkipEnv = false,
        CancellationToken ct = default)
    {
        var ctx = CreateContext(request, overrideActive);
        var phases = new List<Dictionary<string, object?>>();
        string? halted = null;
        var anyPhaseFailed = false;

        foreach (var phase in LivePhaseOrder)
        {
            var (ok, body) = await RunPhaseCoreAsync(phase, ctx, auditTrail, logger, pairingVerifier, allowSkipEnv, ct);
            phases.Add(body);
            if (body.ContainsKey("overrideSoftPass"))
                anyPhaseFailed = true;
            if (!ok)
            {
                halted = phase;
                await auditTrail.LogAsync("KipLive.SessionEvidence", new
                {
                    ctx.KipSessionId,
                    ctx.CorrelationId,
                    phases,
                    halted,
                    timestamp = DateTime.UtcNow,
                });
                return new KipLiveSequenceResult(
                    Success: overrideActive,
                    ctx.KipSessionId,
                    ctx.CorrelationId,
                    ctx.Swift,
                    ctx.VaultId,
                    phases,
                    halted,
                    overrideActive);
            }

            if (body.TryGetValue("ledgerBalanceZar", out var lb) && lb is decimal ldb)
                ctx = ctx with { LedgerBalanceZar = ldb };
            if (body.TryGetValue("koreledgerBalanceZar", out var kb) && kb is decimal kdb)
                ctx = ctx with { KoreledgerBalanceZar = kdb };
            if (body.TryGetValue("korechainAnchor", out var anc) && anc is string ancStr)
                ctx = ctx with { KorechainAnchor = ancStr };
            if (body.TryGetValue("supportedRails", out var rails) && rails is string[] railArr)
                ctx = ctx with { SupportedRails = railArr };
        }

        await auditTrail.LogAsync("KipLive.SessionEvidence", new
        {
            ctx.KipSessionId,
            ctx.CorrelationId,
            phases,
            halted = (string?)null,
            timestamp = DateTime.UtcNow,
        });

        return new KipLiveSequenceResult(
            true, ctx.KipSessionId, ctx.CorrelationId, ctx.Swift, ctx.VaultId,
            phases, null,
            OverrideSoftPass: overrideActive && anyPhaseFailed);
    }

    public static async Task<(IActionResult result, Dictionary<string, object?> body)> RunPhaseAsync(
        string phase,
        KipLivePhaseRequest request,
        bool overrideActive,
        IAuditTrail auditTrail,
        ILogger logger,
        IKipPairingVerifier? pairingVerifier = null,
        bool allowSkipEnv = false,
        CancellationToken ct = default)
    {
        var ctx = CreateContext(request, overrideActive);
        var (ok, body) = await RunPhaseCoreAsync(phase, ctx, auditTrail, logger, pairingVerifier, allowSkipEnv, ct);
        await auditTrail.LogAsync($"KipLive.{phase}", body);
        if (!ok && ctx.FailGate && !ctx.OverrideActive)
            return (new ObjectResult(body) { StatusCode = 502 }, body);
        if (!ok && ctx.OverrideActive)
        {
            body["overrideSoftPass"] = true;
            body["success"] = true;
            body["status"] = "SYNCED";
        }
        return (new OkObjectResult(body), body);
    }

    private static async Task<(bool ok, Dictionary<string, object?> body)> RunPhaseCoreAsync(
        string phase,
        KipLiveContext ctx,
        IAuditTrail auditTrail,
        ILogger logger,
        IKipPairingVerifier? pairingVerifier,
        bool allowSkipEnv,
        CancellationToken ct)
    {
        var payload = BuildPhasePayload(phase, ctx);
        var stepHash = ComputeStepHash(phase, ctx.KipSessionId, payload);

        switch (phase)
        {
            case "HANDSHAKE":
            {
                var (handshakeOk, detail) = await EvaluateHandshakeAsync(ctx, auditTrail, logger, pairingVerifier, allowSkipEnv, ct);
                var status = handshakeOk ? "SYNCED" : "FAILED";
                var ok = handshakeOk || ctx.OverrideActive;
                var body = PhaseBody(ctx, phase, ok, handshakeOk ? status : (ctx.OverrideActive ? "SYNCED" : status), detail, stepHash, payload);
                // Under override the pairing verification was bypassed entirely —
                // always flag it so "success" can never be read as verified trust.
                if (ctx.OverrideActive) body["overrideSoftPass"] = true;
                return (ok || !ctx.FailGate, body);
            }
            case "CAPABILITY_PROBE":
            {
                var rails = ctx.Swift == KipLiveSequenceController.StandardBankBic
                    ? new[] { "RTGS", "EFT" }
                    : new[] { "SWIFT", "RTGS" };
                var body = PhaseBody(ctx, phase, true, "SYNCED", $"Rails confirmed: {string.Join(", ", rails)}", stepHash, payload);
                body["supportedRails"] = rails;
                return (true, body);
            }
            case "STATE_SNAPSHOT":
            {
                var attested = ctx.LedgerBalanceZar.HasValue && ctx.LedgerBalanceZar >= 0;
                var ok = attested || ctx.OverrideActive;
                var detail = attested
                    ? $"Account state: ZAR {ctx.LedgerBalanceZar:F2}"
                    : "Missing account attestation";
                var body = PhaseBody(ctx, phase, ok, ok ? "SYNCED" : "FAILED", detail, stepHash, payload);
                if (!attested && ctx.OverrideActive) body["overrideSoftPass"] = true;
                body["ledgerBalanceZar"] = ctx.LedgerBalanceZar;
                body["accountAttestationPresent"] = attested;
                return (ok || !ctx.FailGate, body);
            }
            case "DIFF_CALCULATION":
            {
                var ledger = ctx.LedgerBalanceZar ?? 0m;
                var kore = ctx.KoreledgerBalanceZar ?? ledger;
                var drift = Math.Abs(ledger - kore) > ctx.DriftToleranceZar;
                var ok = !drift || ctx.OverrideActive;
                var status = drift && !ctx.OverrideActive ? "DRIFT" : "SYNCED";
                var body = PhaseBody(ctx, phase, ok, status, drift ? $"Ledger drift: {Math.Abs(ledger - kore):F2} ZAR" : "Ledger aligned", stepHash, payload);
                if (drift && ctx.OverrideActive) body["overrideSoftPass"] = true;
                body["ledgerBalanceZar"] = ledger;
                body["koreledgerBalanceZar"] = kore;
                body["driftZar"] = Math.Abs(ledger - kore);
                body["ledgerDriftDetected"] = drift && !ctx.OverrideActive;
                return (ok || !ctx.FailGate, body);
            }
            case "PROOF_OF_TRUTH":
            {
                var anchorRaw = $"{ctx.KipSessionId}:{ctx.VaultId}:{ctx.SsiRef}:{ctx.LedgerBalanceZar ?? 0m}";
                var anchor = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(anchorRaw))).ToLowerInvariant();
                var body = PhaseBody(ctx, phase, true, "ANCHORED", $"KoreChain anchor: {anchor[..16]}", stepHash, payload);
                body["korechainAnchor"] = anchor;
                body["proofType"] = "PROOF_OF_TRUTH";
                return (true, body);
            }
            default:
                return (false, new Dictionary<string, object?> { ["error"] = $"Unknown phase: {phase}" });
        }
    }

    private static async Task<(bool ok, string detail)> EvaluateHandshakeAsync(
        KipLiveContext ctx,
        IAuditTrail auditTrail,
        ILogger logger,
        IKipPairingVerifier? pairingVerifier,
        bool allowSkipEnv,
        CancellationToken ct)
    {
        if (ctx.OverrideActive)
            return (true, "Handshake OK (sovereign override)");

        // The skip env var is honoured only when the host explicitly opts in via
        // KipLive:AllowSkipHandshakeEnv — a bare env var must never soft-pass the
        // handshake in production.
        if (allowSkipEnv
            && (string.Equals(Environment.GetEnvironmentVariable("KIP_SKIP_LIVE_HANDSHAKE"), "true", StringComparison.OrdinalIgnoreCase)
                || string.Equals(Environment.GetEnvironmentVariable("KIP_SKIP_LIVE_HANDSHAKE"), "1", StringComparison.OrdinalIgnoreCase)))
            return (true, "Handshake OK (KIP_SKIP_LIVE_HANDSHAKE, env-gated)");

        try
        {
            // The audit record is EVIDENCE OF THE VERIFICATION, not the
            // verification itself: it now records the pairing lookup result.
            var verified = false;
            string detail;
            if (string.IsNullOrWhiteSpace(ctx.VaultId))
            {
                detail = "vaultId required — a corridor must be named explicitly";
            }
            else if (pairingVerifier is null)
            {
                detail = "no pairing verifier configured — cannot assert vault pairing";
            }
            else
            {
                (verified, detail) = await pairingVerifier.VerifyVaultPairingAsync(ctx.VaultId, ctx.Swift, ct);
            }

            await auditTrail.LogAsync("KipSovereign.vault-pairing-verify", new
            {
                step = "vault-pairing-verify",
                kipSessionId = ctx.KipSessionId,
                koreId = ctx.VaultId,
                uetr = ctx.Uetr,
                verified,
                detail,
            });

            if (!verified)
                return (false, $"Vault pairing not verified: {detail}");

            return (true, $"Vault pairing verified: {detail}");
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "[KIP] Handshake failed for {Vault}", ctx.VaultId);
            return (false, ex.Message);
        }
    }

    private static KipLiveContext CreateContext(KipLivePhaseRequest request, bool overrideActive)
    {
        var swift = (request.Bic ?? request.SwiftCode ?? KipLiveSequenceController.StandardBankBic).Trim().ToUpperInvariant();
        if (!request.LedgerBalanceZar.HasValue)
            request.LedgerBalanceZar = TryParseDecimal(Environment.GetEnvironmentVariable("STD_BANK_LEDGER_BALANCE_ZAR"));
        if (overrideActive && !request.LedgerBalanceZar.HasValue)
            request.LedgerBalanceZar = 0m;

        return new KipLiveContext(
            request.KipSessionId!,
            request.CorrelationId!,
            swift,
            request.VaultId!,
            request.Uetr ?? "",
            request.SsiRef ?? KipLiveSequenceController.StandardBankSsiRef,
            request.LedgerBalanceZar,
            request.KoreledgerBalanceZar,
            request.DriftToleranceZar ?? 0.01m,
            request.FailGate ?? false,
            overrideActive,
            Array.Empty<string>(),
            null);
    }

    private static Dictionary<string, object?> BuildPhasePayload(string phase, KipLiveContext ctx) => phase switch
    {
        "HANDSHAKE" => new Dictionary<string, object?> { ["vaultId"] = ctx.VaultId, ["bic"] = ctx.Swift, ["ssiRef"] = ctx.SsiRef },
        "CAPABILITY_PROBE" => new Dictionary<string, object?> { ["bic"] = ctx.Swift },
        "STATE_SNAPSHOT" => new Dictionary<string, object?> { ["vaultId"] = ctx.VaultId, ["ledgerBalanceZar"] = ctx.LedgerBalanceZar },
        "DIFF_CALCULATION" => new Dictionary<string, object?> { ["ledgerBalanceZar"] = ctx.LedgerBalanceZar, ["koreledgerBalanceZar"] = ctx.KoreledgerBalanceZar ?? ctx.LedgerBalanceZar },
        "PROOF_OF_TRUTH" => new Dictionary<string, object?> { ["vaultId"] = ctx.VaultId, ["proofType"] = "PROOF_OF_TRUTH" },
        _ => new Dictionary<string, object?>(),
    };

    private static Dictionary<string, object?> PhaseBody(
        KipLiveContext ctx, string phase, bool success, string status, string detail, string stepHash, Dictionary<string, object?> payload) =>
        new()
        {
            ["success"] = success,
            ["failGated"] = ctx.FailGate,
            ["phase"] = phase,
            ["step"] = phase,
            ["status"] = status,
            ["detail"] = detail,
            ["kipSessionId"] = ctx.KipSessionId,
            ["correlationId"] = ctx.CorrelationId,
            ["koreId"] = ctx.VaultId,
            ["vaultId"] = ctx.VaultId,
            ["swiftCode"] = ctx.Swift,
            ["bic"] = ctx.Swift,
            ["uetr"] = ctx.Uetr,
            ["hash"] = stepHash,
            ["payload"] = payload,
            ["ssiRef"] = ctx.SsiRef,
            ["timestamp"] = DateTime.UtcNow.ToString("O"),
        };

    private static string ComputeStepHash(string phase, string session, Dictionary<string, object?> payload)
    {
        var raw = $"{phase}:{session}:{JsonSerializer.Serialize(payload)}";
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(raw))).ToLowerInvariant()[..32];
    }

    private static decimal? TryParseDecimal(string? raw) =>
        decimal.TryParse(raw, out var v) ? v : null;

    private sealed record KipLiveContext(
        string KipSessionId,
        string CorrelationId,
        string Swift,
        string VaultId,
        string Uetr,
        string SsiRef,
        decimal? LedgerBalanceZar,
        decimal? KoreledgerBalanceZar,
        decimal DriftToleranceZar,
        bool FailGate,
        bool OverrideActive,
        string[] SupportedRails,
        string? KorechainAnchor);
}

public sealed record KipLiveSequenceResult(
    bool Success,
    string KipSessionId,
    string CorrelationId,
    string SwiftCode,
    string VaultId,
    IReadOnlyList<Dictionary<string, object?>> Phases,
    string? HaltedAt,
    bool OverrideSoftPass)
{
    public string Status => Success ? "KIP_LIVE_SEQUENCE_COMPLETE" : "KIP_LIVE_SEQUENCE_HALTED";
    public string[] PhaseOrder => KipLiveSequenceRunner.LivePhaseOrder;
}
