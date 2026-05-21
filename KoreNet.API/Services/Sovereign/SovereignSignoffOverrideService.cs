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
                "POST signoff/record ù attests CEO+CFO quorum for subject (runbook/uetr)",
                "Fail-closed ù requires live CEO+CFO approvals"),
            Row(SovereignSignatureGateTypes.FourSignatory,
                "Vector Zulu / IFourSignatoryNotarizationService",
                true,
                "POST signoff/record ù attests 4-signatory tier with signatory list",
                "Fail-closed ù requires four LICK notarization signatures"),
            Row(SovereignSignatureGateTypes.BankOfficers2OfN,
                "Welcome-pack Officer 1 & 2 templates",
                true,
                "POST signoff/record ù attests ?2 bank officers (template countersign)",
                "Fail-closed ù template only; human Bank Signatories still required"),
            Row(SovereignSignatureGateTypes.AdminApproval,
                "BankOnboardingOrchestrationService step 6",
                true,
                "POST signoff/record or orchestration override ù completes admin_approval step",
                "Fail-closed ù admin workflow step must complete normally"),
            Row(SovereignSignatureGateTypes.BankOperations,
                "Integration heatmap ù Bank Operations column",
                true,
                "POST signoff/record ù operational attestation (profile/settlement/PASA)",
                "Pending ù no ops attestation"),
            Row(SovereignSignatureGateTypes.BankSignatories,
                "Integration heatmap ù Bank Signatories column",
                true,
                "POST signoff/record ù mandate countersignature attestation",
                "Pending ù Officer 1 & 2 human countersign"),
            Row(SovereignSignatureGateTypes.RegulatorySarb,
                "Integration heatmap ù Regulatory (SARB)",
                true,
                "POST signoff/record ù SARB filing confirmation attestation",
                "Pending ù SARB filing confirmation absent"),
            Row(SovereignSignatureGateTypes.KorenetTreasuryProcessAck,
                "Guy Vandal process_ack / EPR PROCESS_ACK gate",
                true,
                "POST emergency-payroll/.../signoff/process-ack or signoff/record",
                "Pending ù process_ack authority not recorded"),
            Row(SovereignSignatureGateTypes.Board,
                "Corporate board resolution",
                false,
                "N/A by design ù reject with BOARD_GATE_NOT_APPLICABLE",
                "N/A by design ù no board gate in welcome pack or vault config"),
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
                "Board signoff is N/A by design ù no board-resolution gate in welcome pack or vault config");
        }

        var overrideStatus = _sovereignOverride.Evaluate(httpContext);
        if (!overrideStatus.Active)
        {
            return Fail(
                "SOVEREIGN_OVERRIDE_NOT_ARMED",
                "Sovereign stack override not armed ù set X-KoreNet-Sovereign-Override: 1 or KORENET_SOVEREIGN_STACK_OVERRIDE=1",
                new { overrideStatus.Reason });
        }

        var validationError = ValidateGatePayload(gate, request);
        if (validationError != null)
        {
            return Fail(validationError.Value.failGate, validationError.Value.error);
        }

        var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? $"SOV-SIGNOFF-{Guid.NewGuid():N[..16].ToUpperInvariant()}"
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
        });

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

        var path = EvidenceFilePath(subjectId, gate);
        if (!File.Exists(path))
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

        return File.Exists(EvidenceFilePath(subjectId, gate));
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
            && request.AttestedBy.IndexOf("guy", StringComparison.OrdinalIgnoreCase) < 0
            && request.AttestedBy.IndexOf("vandal", StringComparison.OrdinalIgnoreCase) < 0
            && request.AttestedBy.IndexOf("treasury", StringComparison.OrdinalIgnoreCase) < 0)
        {
            return ("PROCESS_ACK_AUTHORITY_HINT", "process_ack attestation should reference Guy Vandal Ops or KoreNet Treasury");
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
        var path = EvidenceFilePath(record.SubjectId, record.GateType);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        await File.WriteAllTextAsync(
            path,
            JsonSerializer.Serialize(record, new JsonSerializerOptions { WriteIndented = true }),
            ct);
        return path;
    }

    private string EvidenceRoot() =>
        _configuration["KoreNet:SovereignEvidenceDir"]
        ?? Path.Combine(_environment.ContentRootPath, "deployments", "sovereign_evidence");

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

    private static SovereignSignoffOverrideResult Fail(string failGate, string error, object? context = null) =>
        new()
        {
            Success = false,
            FailGate = failGate,
            Error = context == null ? error : $"{error} ({JsonSerializer.Serialize(context)})",
        };
}
