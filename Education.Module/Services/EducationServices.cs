using Education.Module.Models;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;

namespace Education.Module.Services;

public interface IEducationCredentialService
{
    Task<EducationCredential> IssueCredentialAsync(EducationCredential credential, CancellationToken ct);
    Task<EducationCredential?> GetCredentialAsync(string credentialId, CancellationToken ct);
    Task<CredentialToken> GenerateTokenAsync(string credentialId, CancellationToken ct);
    Task<IReadOnlyList<EducationCredential>> GetByStudentAsync(string studentId, CancellationToken ct);
}

public interface ILearningRecordService
{
    Task<LearningRecord> EnrolAsync(LearningRecord record, CancellationToken ct);
    Task<LearningRecord?> GetRecordAsync(string recordId, CancellationToken ct);
    Task<LearningRecord> UpdateProgressAsync(string recordId, decimal progressPercent, CancellationToken ct);
    Task<LearningRecord> GraduateAsync(string recordId, CancellationToken ct);
    Task<IReadOnlyList<LearningRecord>> GetByStudentAsync(string studentId, CancellationToken ct);
}

public interface IInstitutionService
{
    Task<EducationInstitution> RegisterAsync(EducationInstitution institution, CancellationToken ct);
    Task<EducationInstitution?> GetInstitutionAsync(string institutionId, CancellationToken ct);
    Task<EducationInstitution> AccreditAsync(string institutionId, string accreditationRef, CancellationToken ct);
}

public sealed class EducationCredentialService : IEducationCredentialService
{
    private readonly ILogger<EducationCredentialService> _logger;
    private readonly ConcurrentDictionary<string, EducationCredential> _credentials = new();

    public EducationCredentialService(ILogger<EducationCredentialService> logger) => _logger = logger;

    public Task<EducationCredential> IssueCredentialAsync(EducationCredential credential, CancellationToken ct)
    {
        var hashInput = $"{credential.CredentialId}|{credential.StudentId}|{credential.InstitutionId}|{credential.ProgramName}|{credential.IssuedAt:O}";
        var auditHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(hashInput)));

        var issued = credential with
        {
            Status = "ISSUED",
            IssuedAt = DateTimeOffset.UtcNow,
            AuditHash = auditHash,
            ChainRef = $"CHAIN:EDU:{credential.CredentialId}:{auditHash[..16]}"
        };
        _credentials[credential.CredentialId] = issued;

        _logger.LogInformation("{\"event\":\"education.credential.issued\",\"credentialId\":\"{CredentialId}\",\"studentId\":\"{StudentId}\",\"type\":\"{Type}\",\"level\":\"{Level}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            credential.CredentialId, credential.StudentId, credential.CredentialType, credential.QualificationLevel, DateTimeOffset.UtcNow);

        return Task.FromResult(issued);
    }

    public Task<EducationCredential?> GetCredentialAsync(string credentialId, CancellationToken ct) =>
        Task.FromResult(_credentials.TryGetValue(credentialId, out var c) ? c : null);

    public Task<CredentialToken> GenerateTokenAsync(string credentialId, CancellationToken ct)
    {
        if (!_credentials.TryGetValue(credentialId, out var cred))
            throw new KeyNotFoundException($"EDU-CRED-001: Credential {credentialId} not found.");

        var tokenPayload = $"{cred.CredentialId}|{cred.StudentId}|{cred.InstitutionId}|{cred.AuditHash}";
        var signed = Convert.ToBase64String(Encoding.UTF8.GetBytes(tokenPayload));

        var token = new CredentialToken
        {
            TokenId = Guid.NewGuid().ToString("N"),
            CredentialId = credentialId,
            StudentId = cred.StudentId,
            SignedPayload = signed,
            VerificationUrl = $"https://verify.korenet.io/credentials/{credentialId}",
            IssuedAt = DateTimeOffset.UtcNow,
            ExpiresAt = DateTimeOffset.UtcNow.AddYears(10)
        };
        return Task.FromResult(token);
    }

    public Task<IReadOnlyList<EducationCredential>> GetByStudentAsync(string studentId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<EducationCredential>>(
            _credentials.Values.Where(c => c.StudentId == studentId).ToList());
}

public sealed class LearningRecordService : ILearningRecordService
{
    private readonly ILogger<LearningRecordService> _logger;
    private readonly ConcurrentDictionary<string, LearningRecord> _records = new();

    public LearningRecordService(ILogger<LearningRecordService> logger) => _logger = logger;

    public Task<LearningRecord> EnrolAsync(LearningRecord record, CancellationToken ct)
    {
        var stamped = record with { EnrolledAt = DateTimeOffset.UtcNow, EnrolmentStatus = "ACTIVE" };
        _records[record.RecordId] = stamped;
        _logger.LogInformation("{\"event\":\"education.learner.enrolled\",\"recordId\":\"{RecordId}\",\"studentId\":\"{StudentId}\",\"institution\":\"{Institution}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            record.RecordId, record.StudentId, record.InstitutionId, DateTimeOffset.UtcNow);
        return Task.FromResult(stamped);
    }

    public Task<LearningRecord?> GetRecordAsync(string recordId, CancellationToken ct) =>
        Task.FromResult(_records.TryGetValue(recordId, out var r) ? r : null);

    public Task<LearningRecord> UpdateProgressAsync(string recordId, decimal progressPercent, CancellationToken ct)
    {
        if (!_records.TryGetValue(recordId, out var existing))
            throw new KeyNotFoundException($"EDU-REC-001: Record {recordId} not found.");
        var updated = existing with { ProgressPercent = progressPercent };
        _records[recordId] = updated;
        return Task.FromResult(updated);
    }

    public Task<LearningRecord> GraduateAsync(string recordId, CancellationToken ct)
    {
        if (!_records.TryGetValue(recordId, out var existing))
            throw new KeyNotFoundException($"EDU-REC-001: Record {recordId} not found.");
        var graduated = existing with { EnrolmentStatus = "GRADUATED", GraduatedAt = DateTimeOffset.UtcNow, ProgressPercent = 100 };
        _records[recordId] = graduated;
        return Task.FromResult(graduated);
    }

    public Task<IReadOnlyList<LearningRecord>> GetByStudentAsync(string studentId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<LearningRecord>>(
            _records.Values.Where(r => r.StudentId == studentId).ToList());
}

public sealed class InstitutionService : IInstitutionService
{
    private readonly ILogger<InstitutionService> _logger;
    private readonly ConcurrentDictionary<string, EducationInstitution> _institutions = new();

    public InstitutionService(ILogger<InstitutionService> logger) => _logger = logger;

    public Task<EducationInstitution> RegisterAsync(EducationInstitution institution, CancellationToken ct)
    {
        var stamped = institution with { RegisteredAt = DateTimeOffset.UtcNow };
        _institutions[institution.InstitutionId] = stamped;
        return Task.FromResult(stamped);
    }

    public Task<EducationInstitution?> GetInstitutionAsync(string institutionId, CancellationToken ct) =>
        Task.FromResult(_institutions.TryGetValue(institutionId, out var i) ? i : null);

    public Task<EducationInstitution> AccreditAsync(string institutionId, string accreditationRef, CancellationToken ct)
    {
        if (!_institutions.TryGetValue(institutionId, out var existing))
            throw new KeyNotFoundException($"EDU-INST-001: Institution {institutionId} not found.");
        var accredited = existing with { Status = "ACCREDITED", AccreditationRef = accreditationRef };
        _institutions[institutionId] = accredited;
        return Task.FromResult(accredited);
    }
}
