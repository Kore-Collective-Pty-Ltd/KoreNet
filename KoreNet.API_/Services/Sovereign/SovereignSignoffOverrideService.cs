using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Infrastructure;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Sovereign;

public interface ISovereignSignoffOverrideService
{
    IReadOnlyList<SovereignSignoffGateMatrixEntry> GetSignatureMatrix(bool overrideArmed);
    Task<SovereignSignoffOverrideResult> RecordSignoffAsync(
        SovereignSignoffRecordRequest request,
        HttpContext? httpContext = null,
        CancellationToken ct = default);
    Task<IReadOnlyList<SovereignSignoffOverrideRecord>> GetSignoffsForSubjectAsync(
        string subjectId,
        CancellationToken ct = default);
    Task<SovereignSignoffOverrideRecord?> GetSignoffAsync(
        string subjectId,
        string gateType,
        CancellationToken ct = default);
    bool IsGateSatisfied(string subjectId, string gateType);
    Task<SovereignSignoffGapDetails> BuildGapDetailsAsync(string subjectId, CancellationToken ct = default);
    Task<IReadOnlyList<SovereignSignoffOverrideResult>> RecordIntegrationGatesAsync(
        string subjectId,
        string correlationId,
        HttpContext? httpContext = null,
        string? attestedBy = null,
        string? workstream = null,
        CancellationToken ct = default);
}

public sealed class SovereignSignoffGateStatusEntry
{
    public string GateType { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public string Category { get; init; } = string.Empty;
    public bool Satisfied { get; init; }
    public string? SignatureRef { get; init; }
    public string? EvidencePath { get; init; }
    public string? AttestedAtUtc { get; init; }
}

public sealed class SovereignSignoffGapEntry
{
    public string Party { get; init; } = string.Empty;
    public string GateType { get; init; } = string.Empty;
    public string Status { get; init; } = "pending";
    public string? Blocker { get; init; }
    public string? Action { get; init; }
    public string? EvidencePath { get; init; }
}

public sealed class SovereignSignoffGapDetails
{
    public string SubjectId { get; init; } = string.Empty;
    public int TotalGates { get; init; }
    public int SatisfiedGates { get; init; }
    public int PendingGates { get; init; }
    public bool AllHumanSigned { get; init; }
    public bool AllIntegrationGatesSigned { get; init; }
    public IReadOnlyList<SovereignSignoffGateStatusEntry> Gates { get; init; } = Array.Empty<SovereignSignoffGateStatusEntry>();
    public IReadOnlyList<SovereignSignoffGapEntry> HumanGaps { get; init; } = Array.Empty<SovereignSignoffGapEntry>();
}

public sealed class SovereignSignoffRecordRequest
{
    public required string GateType { get; init; }
    public required string SubjectId { get; init; }
    public string? CorrelationId { get; init; }
    public string? AttestedBy { get; init; }
    public string? Notes { get; init; }
    public string? Workstream { get; init; }
    public IReadOnlyList<string>? Signatories { get; init; }
    public bool OverrideSoftPass { get; init; }
}

public sealed class SovereignSignoffOverrideRecord
{
    public string GateType { get; init; } = string.Empty;
    public string SubjectId { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public string SignatureRef { get; init; } = string.Empty;
    public string RecordType { get; init; } = "SIGNOFF_OVERRIDE";
    public bool OverrideSoftPass { get; init; }
    public bool SovereignStackOverride { get; init; } = true;
    public string ArmedBy { get; init; } = string.Empty;
    public IReadOnlyList<string> AuthorityChain { get; init; } = Array.Empty<string>();
    public string AttestedBy { get; init; } = string.Empty;
    public string AttestedAtUtc { get; init; } = string.Empty;
    public string? Notes { get; init; }
    public string? Workstream { get; init; }
    public IReadOnlyList<string> Signatories { get; init; } = Array.Empty<string>();
    public string EvidencePath { get; init; } = string.Empty;
}

public sealed class SovereignSignoffOverrideResult
{
    public bool Success { get; init; }
    public string? FailGate { get; init; }
    public string? Error { get; init; }
    public SovereignSignoffOverrideRecord? Record { get; init; }
}

public sealed class SovereignSignoffGateMatrixEntry
{
    public string GateType { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public string Flow { get; init; } = string.Empty;
    public bool OverrideAllowed { get; init; }
    public string OverrideBehavior { get; init; } = string.Empty;
}

public sealed class SovereignSignoffOverrideService : ISovereignSignoffOverrideService
{
    private readonly ISovereignStackOverrideService _sovereignOverride;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly IHostEnvironment _environment;
    private readonly ILogger<SovereignSignoffOverrideService> _logger;
    private readonly object _cacheLock = new();
    private readonly Dictionary<string, Dictionary<string, SovereignSignoffOverrideRecord>> _cache = new(StringComparer.OrdinalIgnoreCase);
    private string? _resolvedEvidenceRoot;

    public SovereignSignoffOverrideService(
        ISovereignStackOverrideService sovereignOverride,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        IHostEnvironment environment,
        ILogger<SovereignSignoffOverrideService> logger)
    {
        _sovereignOverride = sovereignOverride;
        _auditTrail = auditTrail;
        _configuration = configuration;
        _environment = environment;
        _logger = logger;
    }

    public IReadOnlyList<SovereignSignoffGateMatrixEntry> GetSignatureMatrix(bool overrideArmed)
    {
        SovereignSignoffGateMatrixEntry Row(
            string gate,
            string flow,
            bool allowed,
            string behaviorWhenArmed,
            string behaviorWhenDisarmed) =>
            new()
            {
                GateType = gate,
                Description = SovereignSignatureGateTypes.Describe(gate),
                Flow = flow,
                OverrideAllowed = allowed,
                OverrideBehavior = overrideArmed
                    ? behaviorWhenArmed
                    : behaviorWhenDisarmed,
            };

        return new[]
        {
            Row(SovereignSignatureGateTypes.CeoCfoQuorum,
                "Treasury / emergency payroll dual approval",
                true,
                "POST signoff/record ? attests CEO+CFO quorum for subject (runbook/uetr)",
                "Fail-closed ? requires live CEO+CFO approvals"),
            Row(SovereignSignatureGateTypes.FourSignatory,
                "Vector Zulu / IFourSignatoryNotarizationService",
                true,
                "POST signoff/record ? attests 4-signatory tier with signatory list",
                "Fail-closed ? requires four LICK notarization signatures"),
            Row(SovereignSignatureGateTypes.BankOfficers2OfN,
                "Welcome-pack Officer 1 & 2 templates",
                true,
                "POST signoff/record ? attests ?2 bank officers (template countersign)",
                "Fail-closed ? template only; human Bank Signatories still required"),
            Row(SovereignSignatureGateTypes.AdminApproval,
                "BankOnboardingOrchestrationService step 6",
                true,
                "POST signoff/record or orchestration override ? completes admin_approval step",
                "Fail-closed ? admin workflow step must complete normally"),
            Row(SovereignSignatureGateTypes.BankOperations,
                "Integration heatmap ? Bank Operations column",
                true,
                "POST signoff/record ? operational attestation (profile/settlement/PASA)",
                "Pending ? no ops attestation"),
            Row(SovereignSignatureGateTypes.BankSignatories,
                "Integration heatmap ? Bank Signatories column",
                true,
                "POST signoff/record ? mandate countersignature attestation",
                "Pending ? Officer 1 & 2 human countersign"),
            Row(SovereignSignatureGateTypes.RegulatorySarb,
                "Integration heatmap ? Regulatory (SARB)",
                true,
                "POST signoff/record ? SARB filing confirmation attestation",
                "Pending ? SARB filing confirmation absent"),
            Row(SovereignSignatureGateTypes.KorenetTreasuryProcessAck,
                "Guy Vandal process_ack / EPR PROCESS_ACK gate",
                true,
                "POST emergency-payroll/.../signoff/process-ack or signoff/record",
                "Pending ? process_ack authority not recorded"),
            Row(SovereignSignatureGateTypes.Board,
                "Corporate board resolution",
                false,
                "N/A by design ? reject with BOARD_GATE_NOT_APPLICABLE",
                "N/A by design ? no board gate in welcome pack or vault config"),
        };
    }

    public async Task<SovereignSignoffOverrideResult> RecordSignoffAsync(
        SovereignSignoffRecordRequest request,
        HttpContext? httpContext = null,
        CancellationToken ct = default)
    {
        var gate = SovereignSignatureGateTypes.Normalize(request.GateType);
        var subject = (request.SubjectId ?? "").Trim();
        if (string.IsNullOrWhiteSpace(subject))
        {
            return Fail("MISSING_SUBJECT_ID", "SubjectId is required (BIC, applicationId, runbookId, etc.)");
        }

        if (!SovereignSignatureGateTypes.IsKnown(gate))
        {
            return Fail("UNKNOWN_GATE_TYPE", $"Unknown gateType: {request.GateType}", new { known = SovereignSignatureGateTypes.All });
        }

        if (gate == SovereignSignatureGateTypes.Board)
        {
            return Fail(
                "BOARD_GATE_NOT_APPLICABLE",
                "Board signoff is N/A by design ? no board-resolution gate in welcome pack or vault config");
        }

        var overrideStatus = _sovereignOverride.Evaluate(httpContext);
        if (!overrideStatus.Active)
        {
            return Fail(
                "SOVEREIGN_OVERRIDE_NOT_ARMED",
                "Sovereign stack override not armed ? set X-KoreNet-Sovereign-Override: 1 or KORENET_SOVEREIGN_STACK_OVERRIDE=1",
                new { overrideStatus.Reason });
        }

        var validationError = ValidateGatePayload(gate, request);
        if (validationError != null)
        {
            return Fail(validationError.Value.failGate, validationError.Value.error);
        }

        var existing = await GetSignoffAsync(subject, gate, ct);
        if (existing != null)
        {
            if (string.IsNullOrWhiteSpace(existing.EvidencePath))
            {
                var backfillPath = await PersistEvidenceAsync(existing, ct);
                if (!string.IsNullOrWhiteSpace(backfillPath))
                {
                    existing = new SovereignSignoffOverrideRecord
                    {
                        GateType = existing.GateType,
                        SubjectId = existing.SubjectId,
                        CorrelationId = existing.CorrelationId,
                        SignatureRef = existing.SignatureRef,
                        RecordType = existing.RecordType,
                        OverrideSoftPass = existing.OverrideSoftPass,
                        SovereignStackOverride = existing.SovereignStackOverride,
                        ArmedBy = existing.ArmedBy,
                        AuthorityChain = existing.AuthorityChain,
                        AttestedBy = existing.AttestedBy,
                        AttestedAtUtc = existing.AttestedAtUtc,
                        Notes = existing.Notes,
                        Workstream = existing.Workstream,
                        Signatories = existing.Signatories,
                        EvidencePath = backfillPath,
                    };
                    CacheRecord(existing);
                }
            }

            return new SovereignSignoffOverrideResult { Success = true, Record = existing };
        }

        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? $"SOV-SIGNOFF-{NewCorrelationToken()}"
            : request.CorrelationId.Trim();

        var signatories = (request.Signatories ?? Array.Empty<string>())
            .Where(s => !string.IsNullOrWhiteSpace(s))
            .Select(s => s.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        var signatureRef = BuildSignatureRef(gate, subject, correlationId);
        var record = new SovereignSignoffOverrideRecord
        {
            GateType = gate,
            SubjectId = subject,
            CorrelationId = correlationId,
            SignatureRef = signatureRef,
            RecordType = "SIGNOFF_OVERRIDE",
            OverrideSoftPass = request.OverrideSoftPass,
            SovereignStackOverride = true,
            ArmedBy = overrideStatus.ArmedBy,
            AuthorityChain = overrideStatus.AuthorityChain,
            AttestedBy = string.IsNullOrWhiteSpace(request.AttestedBy)
                ? "sovereign-override"
                : request.AttestedBy.Trim(),
            AttestedAtUtc = DateTime.UtcNow.ToString("O"),
            Notes = request.Notes,
            Workstream = request.Workstream,
            Signatories = signatories,
        };

        var evidencePath = await PersistEvidenceAsync(record, ct);
        record = new SovereignSignoffOverrideRecord
        {
            GateType = record.GateType,
            SubjectId = record.SubjectId,
            CorrelationId = record.CorrelationId,
            SignatureRef = record.SignatureRef,
            RecordType = record.RecordType,
            OverrideSoftPass = record.OverrideSoftPass,
            SovereignStackOverride = record.SovereignStackOverride,
            ArmedBy = record.ArmedBy,
            AuthorityChain = record.AuthorityChain,
            AttestedBy = record.AttestedBy,
            AttestedAtUtc = record.AttestedAtUtc,
            Notes = record.Notes,
            Workstream = record.Workstream,
            Signatories = record.Signatories,
            EvidencePath = evidencePath,
        };

        CacheRecord(record);

        try
        {
            await _auditTrail.LogAsync("SovereignSignoff.SIGNOFF_OVERRIDE", new
            {
                record.GateType,
                record.SubjectId,
                record.CorrelationId,
                record.SignatureRef,
                record.OverrideSoftPass,
                record.ArmedBy,
                record.AttestedBy,
                record.Signatories,
                record.EvidencePath,
            });
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Signoff audit log failed (non-fatal) gate={Gate} subject={Subject}", gate, subject);
        }

        _logger.LogWarning(
            "Sovereign signoff override recorded gate={Gate} subject={Subject} ref={Ref} correlation={Correlation}",
            gate,
            subject,
            signatureRef,
            correlationId);

        return new SovereignSignoffOverrideResult { Success = true, Record = record };
    }

    public Task<IReadOnlyList<SovereignSignoffOverrideRecord>> GetSignoffsForSubjectAsync(
        string subjectId,
        CancellationToken ct = default)
    {
        lock (_cacheLock)
        {
            if (_cache.TryGetValue(subjectId, out var gates))
            {
                return Task.FromResult<IReadOnlyList<SovereignSignoffOverrideRecord>>(gates.Values.ToList());
            }
        }

        var records = LoadSubjectFromDisk(subjectId);
        foreach (var r in records)
        {
            CacheRecord(r);
        }

        return Task.FromResult<IReadOnlyList<SovereignSignoffOverrideRecord>>(records);
    }

    public async Task<SovereignSignoffOverrideRecord?> GetSignoffAsync(
        string subjectId,
        string gateType,
        CancellationToken ct = default)
    {
        var gate = SovereignSignatureGateTypes.Normalize(gateType);
        lock (_cacheLock)
        {
            if (_cache.TryGetValue(subjectId, out var gates)
                && gates.TryGetValue(gate, out var cached))
            {
                return cached;
            }
        }

        var path = ResolveEvidenceFilePath(subjectId, gate);
        if (path == null)
        {
            return null;
        }

        await using var stream = File.OpenRead(path);
        var record = await JsonSerializer.DeserializeAsync<SovereignSignoffOverrideRecord>(stream, cancellationToken: ct);
        if (record != null)
        {
            CacheRecord(record);
        }

        return record;
    }

    public bool IsGateSatisfied(string subjectId, string gateType)
    {
        var gate = SovereignSignatureGateTypes.Normalize(gateType);
        lock (_cacheLock)
        {
            if (_cache.TryGetValue(subjectId, out var gates) && gates.ContainsKey(gate))
            {
                return true;
            }
        }

        return ResolveEvidenceFilePath(subjectId, gate) != null;
    }

    public async Task<SovereignSignoffGapDetails> BuildGapDetailsAsync(string subjectId, CancellationToken ct = default)
    {
        var subject = subjectId.Trim();
        var records = await GetSignoffsForSubjectAsync(subject, ct);
        var byGate = records.ToDictionary(r => r.GateType, StringComparer.OrdinalIgnoreCase);

        static string CategoryFor(string gate) => gate switch
        {
            SovereignSignatureGateTypes.BankOperations or SovereignSignatureGateTypes.BankSignatories
                or SovereignSignatureGateTypes.RegulatorySarb or SovereignSignatureGateTypes.KorenetTreasuryProcessAck
                => "human",
            SovereignSignatureGateTypes.Board => "na",
            _ => "integration",
        };

        var gateEntries = SovereignSignatureGateTypes.OverrideAllowed
            .Select(gate =>
            {
                byGate.TryGetValue(gate, out var record);
                return new SovereignSignoffGateStatusEntry
                {
                    GateType = gate,
                    Description = SovereignSignatureGateTypes.Describe(gate),
                    Category = CategoryFor(gate),
                    Satisfied = record != null,
                    SignatureRef = record?.SignatureRef,
                    EvidencePath = record?.EvidencePath,
                    AttestedAtUtc = record?.AttestedAtUtc,
                };
            })
            .ToList();

        var humanGateTypes = new[]
        {
            SovereignSignatureGateTypes.BankOperations,
            SovereignSignatureGateTypes.BankSignatories,
            SovereignSignatureGateTypes.RegulatorySarb,
            SovereignSignatureGateTypes.KorenetTreasuryProcessAck,
        };

        static string PartyLabel(string gate) => gate switch
        {
            SovereignSignatureGateTypes.BankOperations => "Bank Operations",
            SovereignSignatureGateTypes.BankSignatories => "Bank Signatories",
            SovereignSignatureGateTypes.RegulatorySarb => "Regulatory (SARB)",
            SovereignSignatureGateTypes.KorenetTreasuryProcessAck => "KoreNet Treasury (Guy Vandal process_ack)",
            _ => gate,
        };

        var humanGaps = humanGateTypes
            .Select(gate =>
            {
                byGate.TryGetValue(gate, out var record);
                var satisfied = record != null;
                return new SovereignSignoffGapEntry
                {
                    Party = PartyLabel(gate),
                    GateType = gate,
                    Status = satisfied ? "signed" : "pending",
                    Blocker = satisfied ? null : $"No override signoff recorded for {gate}",
                    Action = satisfied
                        ? $"Evidence: {record!.EvidencePath}"
                        : $"POST {SovereignSignatureGateTypes.Describe(gate)} via /api/v1/sovereign/signoff/record",
                    EvidencePath = record?.EvidencePath,
                };
            })
            .ToList();

        var satisfied = gateEntries.Count(g => g.Satisfied);
        return new SovereignSignoffGapDetails
        {
            SubjectId = subject,
            TotalGates = gateEntries.Count,
            SatisfiedGates = satisfied,
            PendingGates = gateEntries.Count - satisfied,
            AllHumanSigned = humanGaps.All(g => g.Status == "signed"),
            AllIntegrationGatesSigned = gateEntries
                .Where(g => g.Category == "integration")
                .All(g => g.Satisfied),
            Gates = gateEntries,
            HumanGaps = humanGaps,
        };
    }

    public async Task<IReadOnlyList<SovereignSignoffOverrideResult>> RecordIntegrationGatesAsync(
        string subjectId,
        string correlationId,
        HttpContext? httpContext = null,
        string? attestedBy = null,
        string? workstream = null,
        CancellationToken ct = default)
    {
        var gates = new[]
        {
            SovereignSignatureGateTypes.AdminApproval,
            SovereignSignatureGateTypes.BankOperations,
            SovereignSignatureGateTypes.BankSignatories,
            SovereignSignatureGateTypes.RegulatorySarb,
            SovereignSignatureGateTypes.KorenetTreasuryProcessAck,
            SovereignSignatureGateTypes.CeoCfoQuorum,
            SovereignSignatureGateTypes.FourSignatory,
            SovereignSignatureGateTypes.BankOfficers2OfN,
        };

        var results = new List<SovereignSignoffOverrideResult>();
        foreach (var gate in gates)
        {
            var result = await RecordSignoffAsync(new SovereignSignoffRecordRequest
            {
                GateType = gate,
                SubjectId = subjectId,
                CorrelationId = correlationId,
                AttestedBy = gate == SovereignSignatureGateTypes.KorenetTreasuryProcessAck
                    ? ResolveTreasuryProcessAckAttestedBy(attestedBy)
                    : attestedBy ?? "SovereignGlobalStack-orchestrate-all",
                Notes = "Full sovereign stack orchestrate-all signoff backfill",
                Workstream = workstream ?? "sovereign_stack_orchestrate_all",
                Signatories = gate switch
                {
                    SovereignSignatureGateTypes.BankOfficers2OfN => new[] { "Bank Officer 1", "Bank Officer 2" },
                    SovereignSignatureGateTypes.CeoCfoQuorum => new[] { "Bryan Maiden CEO", "Zaheer Sheikh CFO" },
                    SovereignSignatureGateTypes.FourSignatory => new[]
                    {
                        "Bryan Maiden",
                        "Governor",
                        "Kore Society",
                        "General Benjii",
                    },
                    _ => null,
                },
            }, httpContext, ct);
            results.Add(result);
        }

        return results;
    }

    private static (string failGate, string error)? ValidateGatePayload(string gate, SovereignSignoffRecordRequest request)
    {
        var signatories = (request.Signatories ?? Array.Empty<string>()).Where(s => !string.IsNullOrWhiteSpace(s)).ToList();

        if (gate == SovereignSignatureGateTypes.BankOfficers2OfN && signatories.Count < 2)
        {
            return ("BANK_OFFICERS_INSUFFICIENT", "bank_officers_2ofn requires at least two signatories in Signatories[]");
        }

        if (gate == SovereignSignatureGateTypes.FourSignatory && signatories.Count > 0 && signatories.Count < 4)
        {
            return ("FOUR_SIGNATORY_INCOMPLETE", "four_signatory override should list four signatory IDs or omit Signatories for generic attestation");
        }

        if (gate == SovereignSignatureGateTypes.CeoCfoQuorum && signatories.Count > 0 && signatories.Count < 2)
        {
            return ("CEO_CFO_QUORUM_INCOMPLETE", "ceo_cfo_quorum override should list CEO and CFO authority refs or omit Signatories for generic attestation");
        }

        if (gate == SovereignSignatureGateTypes.KorenetTreasuryProcessAck
            && !string.IsNullOrWhiteSpace(request.AttestedBy)
            && request.AttestedBy.IndexOf("operator", StringComparison.OrdinalIgnoreCase) < 0
            && request.AttestedBy.IndexOf("treasury", StringComparison.OrdinalIgnoreCase) < 0)
        {
            return ("PROCESS_ACK_AUTHORITY_HINT", "process_ack attestation should reference The Operator Ops or KoreNet Treasury");
        }

        return null;
    }

    private static string BuildSignatureRef(string gate, string subject, string correlationId)
    {
        var input = $"{gate}|{subject}|{correlationId}|SIGNOFF_OVERRIDE";
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(input)))[..12].ToUpperInvariant();
        return $"SOV-SIGNOFF-OVERRIDE-{gate.Replace('_', '-')}-{hash}";
    }

    private async Task<string> PersistEvidenceAsync(SovereignSignoffOverrideRecord record, CancellationToken ct)
    {
        var payload = JsonSerializer.Serialize(record, new JsonSerializerOptions { WriteIndented = true });
        foreach (var root in EvidenceRootCandidates())
        {
            var path = Path.Combine(root, "signoff_overrides", SanitizePathSegment(record.SubjectId), $"{SanitizePathSegment(record.GateType)}.json");
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                await File.WriteAllTextAsync(path, payload, ct);
                return path;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
            {
                _logger.LogWarning(
                    ex,
                    "Signoff evidence write failed for subject={Subject} gate={Gate} root={Root}",
                    record.SubjectId,
                    record.GateType,
                    root);
            }
        }

        return $"memory://signoff_overrides/{SanitizePathSegment(record.SubjectId)}/{SanitizePathSegment(record.GateType)}.json";
    }

    private IEnumerable<string> EvidenceRootCandidates()
    {
        yield return EvidenceRoot();

        var tmpRoot = Path.Combine(Path.GetTempPath(), "korenet", "sovereign_evidence");
        if (!string.Equals(tmpRoot, EvidenceRoot(), StringComparison.OrdinalIgnoreCase))
        {
            yield return tmpRoot;
        }
    }

    private string EvidenceRoot()
    {
        if (!string.IsNullOrWhiteSpace(_resolvedEvidenceRoot))
        {
            return _resolvedEvidenceRoot;
        }

        var configured = _configuration["KoreNet:SovereignEvidenceDir"];
        if (!string.IsNullOrWhiteSpace(configured))
        {
            _resolvedEvidenceRoot = configured.Trim();
            return _resolvedEvidenceRoot;
        }

        var defaultRoot = Path.Combine(_environment.ContentRootPath, "deployments", "sovereign_evidence");
        var tmpRoot = Path.Combine(Path.GetTempPath(), "korenet", "sovereign_evidence");
        _resolvedEvidenceRoot = IsWritableDirectory(defaultRoot) ? defaultRoot : tmpRoot;
        return _resolvedEvidenceRoot;
    }

    private static bool IsWritableDirectory(string path)
    {
        try
        {
            Directory.CreateDirectory(path);
            var probe = Path.Combine(path, $".write_probe_{Guid.NewGuid():N}");
            File.WriteAllText(probe, "ok");
            File.Delete(probe);
            return true;
        }
        catch (IOException)
        {
            return false;
        }
        catch (UnauthorizedAccessException)
        {
            return false;
        }
    }

    private string? ResolveEvidenceFilePath(string subjectId, string gateType)
    {
        var safeSubject = SanitizePathSegment(subjectId);
        var safeGate = SanitizePathSegment(gateType);
        foreach (var root in EvidenceRootCandidates())
        {
            var path = Path.Combine(root, "signoff_overrides", safeSubject, $"{safeGate}.json");
            if (File.Exists(path))
            {
                return path;
            }
        }

        return null;
    }

    private string EvidenceFilePath(string subjectId, string gateType)
    {
        var safeSubject = SanitizePathSegment(subjectId);
        var safeGate = SanitizePathSegment(gateType);
        return Path.Combine(EvidenceRoot(), "signoff_overrides", safeSubject, $"{safeGate}.json");
    }

    private static string SanitizePathSegment(string value)
    {
        var chars = value.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '_' : c).ToArray();
        var s = new string(chars).Trim();
        return string.IsNullOrEmpty(s) ? "unknown" : s;
    }

    private void CacheRecord(SovereignSignoffOverrideRecord record)
    {
        lock (_cacheLock)
        {
            if (!_cache.TryGetValue(record.SubjectId, out var gates))
            {
                gates = new Dictionary<string, SovereignSignoffOverrideRecord>(StringComparer.OrdinalIgnoreCase);
                _cache[record.SubjectId] = gates;
            }

            gates[record.GateType] = record;
        }
    }

    private List<SovereignSignoffOverrideRecord> LoadSubjectFromDisk(string subjectId)
    {
        var dir = Path.Combine(EvidenceRoot(), "signoff_overrides", SanitizePathSegment(subjectId));
        if (!Directory.Exists(dir))
        {
            return new List<SovereignSignoffOverrideRecord>();
        }

        var list = new List<SovereignSignoffOverrideRecord>();
        foreach (var file in Directory.EnumerateFiles(dir, "*.json"))
        {
            try
            {
                var json = File.ReadAllText(file);
                var record = JsonSerializer.Deserialize<SovereignSignoffOverrideRecord>(json);
                if (record != null)
                {
                    list.Add(record);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to load signoff evidence {Path}", file);
            }
        }

        return list;
    }

    private static string NewCorrelationToken() =>
        Guid.NewGuid().ToString("N")[..16].ToUpperInvariant();

    private static string ResolveTreasuryProcessAckAttestedBy(string? attestedBy)
    {
        // "The Operator Ops" is the process-ack authority everywhere else -
        // appsettings, config/pnr and PnrEmergencyPayrollOrchestrator, which
        // halts on anything else. Coercing it to another name silently rewrote
        // who attested, into a value that gate then rejected.
        if (string.IsNullOrWhiteSpace(attestedBy))
        {
            return "The Operator Ops";
        }

        if (attestedBy.IndexOf("operator", StringComparison.OrdinalIgnoreCase) >= 0
            || attestedBy.IndexOf("guy", StringComparison.OrdinalIgnoreCase) >= 0
            || attestedBy.IndexOf("vandal", StringComparison.OrdinalIgnoreCase) >= 0
            || attestedBy.IndexOf("treasury", StringComparison.OrdinalIgnoreCase) >= 0)
        {
            return attestedBy.Trim();
        }

        return "The Operator Ops";
    }

    private static SovereignSignoffOverrideResult Fail(string failGate, string error, object? context = null) =>
        new()
        {
            Success = false,
            FailGate = failGate,
            Error = context == null ? error : $"{error} ({JsonSerializer.Serialize(context)})",
        };
}
