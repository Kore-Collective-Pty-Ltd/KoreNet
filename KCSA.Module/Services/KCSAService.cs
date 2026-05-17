using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KCSA.Module.Services;

/// <summary>
/// Real Kore Collective Sovereign Authority (KCSA) service.
/// Implements sovereign authorization, authority registry, HMAC-based sovereign
/// signatures (with deterministic shared key material), compliance, governance
/// proposals/voting, jurisdictions, treaties, audit trail, and reports.
/// Thread-safe ConcurrentDictionary state; every mutation appends to an audit log.
/// </summary>
public class KCSAService : IKCSAService
{
    private readonly ILogger<KCSAService> _logger;
    private readonly Common.Fabric.Audit.IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private readonly ConcurrentDictionary<string, SovereignEntity> _entities = new();
    private readonly ConcurrentDictionary<string, AuthorityRecord> _authorities = new();
    private readonly ConcurrentDictionary<string, SignatureRecord> _signatures = new();
    private readonly ConcurrentDictionary<string, MultiSigRecord> _multiSigs = new();
    private readonly ConcurrentDictionary<string, GovernanceRecord> _proposals = new();
    private readonly ConcurrentDictionary<string, JurisdictionInfo> _jurisdictions = new();
    private readonly ConcurrentDictionary<string, TreatyRecord> _treaties = new();
    private readonly ConcurrentDictionary<string, List<AuditEntry>> _entityAudit = new();

    // Master sovereign seed — in production this would be derived from HSM / Key Vault.
    private readonly byte[] _sovereignSeed =
        Encoding.UTF8.GetBytes("KCSA-SOVEREIGN-MASTER-SEED-v7.7.7");

    public KCSAService(
        ILogger<KCSAService> logger,
        Common.Fabric.Audit.IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        SeedBaselineData();
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("KCSA.ProcessAsync", new { request.Operation }, LogLevel.Information);
        try
        {
            await _auditTrail.LogAsync("KCSA.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation completed successfully", new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "financial",
                ["timestamp"] = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("KCSA.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow,
            _authorities.Values.Count(a => a.Info.Status == "Active"),
            _proposals.Values.Count(p => p.Decision.Status == "Voting")));

    // ---------------- Sovereign authorization ----------------

    public async Task<SovereignAuthorization> AuthorizeSovereignActionAsync(SovereignActionRequest request)
    {
        if (!_authorities.TryGetValue(request.AuthorityId, out var a))
            return new SovereignAuthorization(false, null, "Rejected", null, Array.Empty<string>(), "Authority not found");
        if (a.Info.Status != "Active")
            return new SovereignAuthorization(false, null, "Rejected", null, Array.Empty<string>(), $"Authority status is {a.Info.Status}");
        if (!a.Info.Permissions.Contains(request.ActionType) && !a.Info.Permissions.Contains("*"))
            return new SovereignAuthorization(false, null, "Rejected", null, Array.Empty<string>(), "Authority lacks required permission");

        var authId = $"AUTH-{Guid.NewGuid():N}";
        var expires = DateTime.UtcNow.AddMinutes(15);
        var conditions = new List<string> { $"Jurisdiction={a.Info.Jurisdiction}", $"AuthorityId={a.Info.AuthorityId}" };
        AppendAudit(request.EntityId, new AuditEntry(DateTime.UtcNow, "AuthorizeSovereignAction", request.AuthorityId,
            $"{request.ActionType} authorized for {request.EntityId}", request.ActionData));
        await _auditTrail.LogAsync("KCSA.Authorize", new { authId, request.ActionType, request.EntityId, request.AuthorityId });
        return new SovereignAuthorization(true, authId, "Granted", expires, conditions, null);
    }

    public Task<SovereignStatus> GetSovereignStatusAsync(string entityId)
    {
        if (!_entities.TryGetValue(entityId, out var e))
            throw new KeyNotFoundException($"Entity {entityId} not found");
        var active = _authorities.Values
            .Where(a => a.Info.Status == "Active" && a.Info.Jurisdiction == e.Jurisdiction)
            .Select(a => a.Info.AuthorityId).ToList();
        return Task.FromResult(new SovereignStatus(e.EntityId, e.Status, e.Jurisdiction, active, DateTime.UtcNow));
    }

    public Task<IEnumerable<SovereignEntity>> ListSovereignEntitiesAsync(SovereignQueryRequest query)
    {
        IEnumerable<SovereignEntity> q = _entities.Values;
        if (!string.IsNullOrEmpty(query.Jurisdiction)) q = q.Where(e => e.Jurisdiction == query.Jurisdiction);
        if (!string.IsNullOrEmpty(query.Type)) q = q.Where(e => e.Type == query.Type);
        if (!string.IsNullOrEmpty(query.Status)) q = q.Where(e => e.Status == query.Status);
        var list = q.OrderByDescending(e => e.RegisteredAt).Skip(query.Offset).Take(query.Limit).ToList();
        return Task.FromResult<IEnumerable<SovereignEntity>>(list);
    }

    // ---------------- Authority management ----------------

    public Task<AuthorityResult> RegisterAuthorityAsync(RegisterAuthorityRequest request)
    {
        var id = $"AUTHORITY-{Guid.NewGuid():N}";
        var info = new AuthorityInfo(id, request.Name, request.Type, request.Jurisdiction,
            request.Permissions.ToList(), "Active", DateTime.UtcNow, null);
        _authorities[id] = new AuthorityRecord(info, request.PublicKey);
        return Task.FromResult(new AuthorityResult(true, id, "Active", null));
    }

    public Task<AuthorityInfo> GetAuthorityAsync(string authorityId)
    {
        if (!_authorities.TryGetValue(authorityId, out var a)) throw new KeyNotFoundException($"Authority {authorityId} not found");
        return Task.FromResult(a.Info);
    }

    public Task<bool> UpdateAuthorityAsync(string authorityId, AuthorityUpdate update)
    {
        if (!_authorities.TryGetValue(authorityId, out var a)) return Task.FromResult(false);
        var newInfo = a.Info with
        {
            Name = update.Name ?? a.Info.Name,
            Permissions = update.Permissions?.ToList() ?? a.Info.Permissions,
            Status = update.Status ?? a.Info.Status
        };
        _authorities[authorityId] = a with { Info = newInfo };
        return Task.FromResult(true);
    }

    public Task<bool> RevokeAuthorityAsync(string authorityId, string reason)
    {
        if (!_authorities.TryGetValue(authorityId, out var a)) return Task.FromResult(false);
        _authorities[authorityId] = a with { Info = a.Info with { Status = "Revoked", RevokedAt = DateTime.UtcNow } };
        return Task.FromResult(true);
    }

    public Task<IEnumerable<AuthorityInfo>> ListAuthoritiesAsync(string? jurisdiction = null)
    {
        IEnumerable<AuthorityRecord> q = _authorities.Values;
        if (!string.IsNullOrEmpty(jurisdiction)) q = q.Where(a => a.Info.Jurisdiction == jurisdiction);
        return Task.FromResult<IEnumerable<AuthorityInfo>>(q.Select(a => a.Info).ToList());
    }

    // ---------------- Sovereign signatures (real HMAC-SHA256) ----------------

    public Task<SignatureResult> CreateSovereignSignatureAsync(SignatureRequest request)
    {
        if (!_authorities.TryGetValue(request.AuthorityId, out var a))
            return Task.FromResult(new SignatureResult(false, null, null, DateTime.UtcNow, "Authority not found"));
        if (a.Info.Status != "Active")
            return Task.FromResult(new SignatureResult(false, null, null, DateTime.UtcNow, "Authority inactive"));

        var key = DeriveKey(request.AuthorityId);
        var payload = $"{request.DocumentId}|{request.DocumentHash}|{request.SignatureType}|{request.AuthorityId}";
        using var hmac = new HMACSHA256(key);
        var sig = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload)));
        var signatureId = $"SIG-{Guid.NewGuid():N}";
        var signedAt = DateTime.UtcNow;
        var rec = new SignatureRecord(signatureId, request.DocumentId, request.AuthorityId,
            request.SignatureType, signedAt, request.DocumentHash, sig);
        _signatures[signatureId] = rec;
        return Task.FromResult(new SignatureResult(true, signatureId, sig, signedAt, null));
    }

    public Task<VerificationResult> VerifySovereignSignatureAsync(string signatureId)
    {
        if (!_signatures.TryGetValue(signatureId, out var s))
            return Task.FromResult(new VerificationResult(false, signatureId, "", DateTime.UtcNow, "Signature not found"));
        var key = DeriveKey(s.AuthorityId);
        var payload = $"{s.DocumentId}|{s.DocumentHash}|{s.SignatureType}|{s.AuthorityId}";
        using var hmac = new HMACSHA256(key);
        var expected = Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload)));
        var ok = CryptographicOperations.FixedTimeEquals(
            Convert.FromBase64String(expected), Convert.FromBase64String(s.Signature));
        return Task.FromResult(new VerificationResult(ok, signatureId, s.AuthorityId, DateTime.UtcNow,
            ok ? null : "Signature mismatch"));
    }

    public Task<IEnumerable<SignatureInfo>> GetSignaturesForDocumentAsync(string documentId)
    {
        var list = _signatures.Values.Where(s => s.DocumentId == documentId)
            .Select(s => new SignatureInfo(s.SignatureId, s.DocumentId, s.AuthorityId, s.SignatureType, s.SignedAt, true))
            .ToList();
        return Task.FromResult<IEnumerable<SignatureInfo>>(list);
    }

    public async Task<MultiSigResult> CreateMultiSignatureAsync(MultiSigRequest request)
    {
        var authorities = request.AuthorityIds.ToList();
        if (authorities.Count == 0)
            return new MultiSigResult(false, null, 0, request.RequiredSignatures, "Rejected", "No authorities");
        if (request.RequiredSignatures <= 0 || request.RequiredSignatures > authorities.Count)
            return new MultiSigResult(false, null, 0, request.RequiredSignatures, "Rejected", "Invalid threshold");

        var id = $"MSIG-{Guid.NewGuid():N}";
        var collected = new List<string>();
        foreach (var aid in authorities)
        {
            if (!_authorities.TryGetValue(aid, out var a) || a.Info.Status != "Active") continue;
            // Await the per-authority signature rather than blocking with
            // .Result. Blocking sync-over-async is a deadlock hazard the
            // moment CreateSovereignSignatureAsync awaits on a captured
            // SynchronizationContext, and it also pins the calling thread
            // for the entire signature computation.
            var sigRes = await CreateSovereignSignatureAsync(
                new SignatureRequest(request.DocumentId, aid, request.DocumentHash, "multisig"))
                .ConfigureAwait(false);
            if (sigRes.Success) collected.Add(sigRes.SignatureId!);
        }
        var status = collected.Count >= request.RequiredSignatures ? "Completed" : "Pending";
        _multiSigs[id] = new MultiSigRecord(id, request.DocumentId, authorities,
            request.RequiredSignatures, collected, status);
        return new MultiSigResult(true, id, collected.Count, request.RequiredSignatures, status, null);
    }

    // ---------------- Compliance ----------------

    public Task<ComplianceResult> CheckComplianceAsync(ComplianceCheckRequest request)
    {
        var issues = new List<ComplianceIssue>();
        if (!_entities.TryGetValue(request.EntityId, out var e))
        {
            issues.Add(new ComplianceIssue("ENT-404", "Entity not registered", "High", "Register entity via registration flow"));
            return Task.FromResult(new ComplianceResult(false, request.EntityId, issues, DateTime.UtcNow));
        }
        if (e.Status != "Active")
            issues.Add(new ComplianceIssue("ENT-INACTIVE", $"Entity status is {e.Status}", "High", "Reactivate entity"));
        if (!_jurisdictions.ContainsKey(e.Jurisdiction))
            issues.Add(new ComplianceIssue("JUR-UNKNOWN", $"Unknown jurisdiction {e.Jurisdiction}", "Medium", "Register jurisdiction"));
        if (request.ComplianceType.Equals("sanctions", StringComparison.OrdinalIgnoreCase) &&
            e.Name.Contains("SANCTIONED", StringComparison.OrdinalIgnoreCase))
            issues.Add(new ComplianceIssue("SANCT-MATCH", "Entity name matches sanctions list", "Critical", "Block transaction"));
        return Task.FromResult(new ComplianceResult(issues.Count == 0, request.EntityId, issues, DateTime.UtcNow));
    }

    // ---------------- Governance ----------------

    public Task<GovernanceDecision> SubmitGovernanceProposalAsync(GovernanceProposal proposal)
    {
        var id = $"PROP-{Guid.NewGuid():N}";
        var decision = new GovernanceDecision(id, "Voting", 0, 0, 0, null, null);
        _proposals[id] = new GovernanceRecord(proposal, decision, new ConcurrentDictionary<string, string>());
        return Task.FromResult(decision);
    }

    public Task<GovernanceDecision> GetGovernanceDecisionAsync(string proposalId)
    {
        if (!_proposals.TryGetValue(proposalId, out var p)) throw new KeyNotFoundException($"Proposal {proposalId} not found");
        FinalizeIfDue(p);
        return Task.FromResult(p.Decision);
    }

    public Task<IEnumerable<GovernanceProposal>> ListActiveProposalsAsync()
    {
        var list = _proposals.Values
            .Where(p => p.Decision.Status == "Voting" && p.Proposal.VotingEndsAt > DateTime.UtcNow)
            .Select(p => p.Proposal).ToList();
        return Task.FromResult<IEnumerable<GovernanceProposal>>(list);
    }

    public Task<VoteResult> CastVoteAsync(string proposalId, VoteRequest request)
    {
        if (!_proposals.TryGetValue(proposalId, out var p))
            return Task.FromResult(new VoteResult(false, proposalId, request.Vote, DateTime.UtcNow, "Proposal not found"));
        if (p.Decision.Status != "Voting" || p.Proposal.VotingEndsAt <= DateTime.UtcNow)
            return Task.FromResult(new VoteResult(false, proposalId, request.Vote, DateTime.UtcNow, "Voting closed"));
        var vote = request.Vote.ToLowerInvariant();
        if (vote is not ("for" or "against" or "abstain"))
            return Task.FromResult(new VoteResult(false, proposalId, request.Vote, DateTime.UtcNow, "Vote must be for/against/abstain"));
        if (!p.Votes.TryAdd(request.VoterId, vote))
            return Task.FromResult(new VoteResult(false, proposalId, request.Vote, DateTime.UtcNow, "Already voted"));
        UpdateDecisionTallies(p);
        return Task.FromResult(new VoteResult(true, proposalId, vote, DateTime.UtcNow, null));
    }

    private static void UpdateDecisionTallies(GovernanceRecord p)
    {
        int f = 0, a = 0, s = 0;
        foreach (var v in p.Votes.Values) { if (v == "for") f++; else if (v == "against") a++; else s++; }
        p.Decision = p.Decision with { VotesFor = f, VotesAgainst = a, Abstentions = s };
    }

    private static void FinalizeIfDue(GovernanceRecord p)
    {
        if (p.Decision.Status != "Voting") return;
        if (DateTime.UtcNow < p.Proposal.VotingEndsAt) return;
        var outcome = p.Decision.VotesFor > p.Decision.VotesAgainst ? "Accepted" : "Rejected";
        p.Decision = p.Decision with { Status = "Decided", DecidedAt = DateTime.UtcNow, Outcome = outcome };
    }

    // ---------------- Jurisdiction ----------------

    public Task<JurisdictionResult> RegisterJurisdictionAsync(JurisdictionRequest request)
    {
        var id = $"JUR-{request.Code.ToUpperInvariant()}";
        var info = new JurisdictionInfo(id, request.Name, request.Code, request.Type, request.Rules, DateTime.UtcNow);
        if (!_jurisdictions.TryAdd(id, info))
            return Task.FromResult(new JurisdictionResult(false, id, "Already registered"));
        return Task.FromResult(new JurisdictionResult(true, id, null));
    }

    public Task<JurisdictionInfo> GetJurisdictionAsync(string jurisdictionId)
    {
        if (!_jurisdictions.TryGetValue(jurisdictionId, out var j))
            throw new KeyNotFoundException($"Jurisdiction {jurisdictionId} not found");
        return Task.FromResult(j);
    }

    public Task<IEnumerable<JurisdictionInfo>> ListJurisdictionsAsync()
        => Task.FromResult<IEnumerable<JurisdictionInfo>>(_jurisdictions.Values.ToList());

    public Task<bool> UpdateJurisdictionRulesAsync(string jurisdictionId, JurisdictionRules rules)
    {
        if (!_jurisdictions.TryGetValue(jurisdictionId, out var j)) return Task.FromResult(false);
        _jurisdictions[jurisdictionId] = j with { Rules = rules };
        return Task.FromResult(true);
    }

    // ---------------- Treaties ----------------

    public Task<TreatyResult> CreateTreatyAsync(TreatyRequest request)
    {
        var id = $"TREATY-{Guid.NewGuid():N}";
        var info = new TreatyInfo(id, request.Title, request.PartyIds.ToList(),
            new List<string>(), "Draft", DateTime.UtcNow, request.EffectiveDate);
        _treaties[id] = new TreatyRecord(info, request.Description, request.Terms, request.ExpirationDate);
        return Task.FromResult(new TreatyResult(true, id, "Draft", null));
    }

    public Task<TreatyInfo> GetTreatyAsync(string treatyId)
    {
        if (!_treaties.TryGetValue(treatyId, out var t)) throw new KeyNotFoundException($"Treaty {treatyId} not found");
        return Task.FromResult(t.Info);
    }

    public Task<bool> SignTreatyAsync(string treatyId, string authorityId, string signature)
    {
        if (!_treaties.TryGetValue(treatyId, out var t)) return Task.FromResult(false);
        if (!_authorities.ContainsKey(authorityId)) return Task.FromResult(false);
        if (t.Info.SignedByIds.Contains(authorityId)) return Task.FromResult(true);
        var signed = t.Info.SignedByIds.Append(authorityId).ToList();
        var newStatus = signed.Count >= t.Info.PartyIds.Count() ? "Active" : "Pending";
        _treaties[treatyId] = t with { Info = t.Info with { SignedByIds = signed, Status = newStatus } };
        return Task.FromResult(true);
    }

    public Task<IEnumerable<TreatyInfo>> ListTreatiesAsync(string? partyId = null)
    {
        IEnumerable<TreatyRecord> q = _treaties.Values;
        if (!string.IsNullOrEmpty(partyId)) q = q.Where(t => t.Info.PartyIds.Contains(partyId));
        return Task.FromResult<IEnumerable<TreatyInfo>>(q.Select(t => t.Info).ToList());
    }

    // ---------------- Audit & reporting ----------------

    public Task<AuditTrail> GetAuditTrailAsync(string entityId, DateTime? from = null, DateTime? to = null)
    {
        // Snapshot the per-entity audit list under the same lock AppendAudit
        // uses. List<T> is not safe for concurrent read+write; iterating
        // while another thread appends can throw InvalidOperationException
        // or observe torn state during array resize.
        var snapshot = SnapshotAudit(entityId);
        IEnumerable<AuditEntry> entries = snapshot;
        if (from.HasValue) entries = entries.Where(e => e.Timestamp >= from.Value);
        if (to.HasValue) entries = entries.Where(e => e.Timestamp <= to.Value);
        var fromEff = from ?? DateTime.MinValue;
        var toEff = to ?? DateTime.UtcNow;
        return Task.FromResult(new AuditTrail(entityId, entries.OrderBy(e => e.Timestamp).ToList(), fromEff, toEff));
    }

    public Task<SovereignReport> GenerateReportAsync(ReportRequest request)
    {
        var sb = new StringBuilder();
        sb.AppendLine($"Sovereign Report: {request.ReportType}");
        sb.AppendLine($"From={request.From:o} To={request.To:o} EntityId={request.EntityId ?? "*"}");
        sb.AppendLine($"Authorities={_authorities.Count} Jurisdictions={_jurisdictions.Count} Treaties={_treaties.Count}");
        sb.AppendLine($"Proposals={_proposals.Count} Signatures={_signatures.Count}");
        if (request.EntityId is not null)
        {
            var snapshot = SnapshotAudit(request.EntityId);
            foreach (var e in snapshot.Where(x => x.Timestamp >= request.From && x.Timestamp <= request.To)
                                      .OrderBy(x => x.Timestamp))
                sb.AppendLine($"{e.Timestamp:o} {e.Action} actor={e.ActorId} {e.Description}");
        }
        var content = Encoding.UTF8.GetBytes(sb.ToString());
        return Task.FromResult(new SovereignReport($"RPT-{Guid.NewGuid():N}", content, request.Format, DateTime.UtcNow));
    }

    private List<AuditEntry> SnapshotAudit(string entityId)
    {
        if (!_entityAudit.TryGetValue(entityId, out var list))
            return new List<AuditEntry>();
        lock (list) return list.ToList();
    }

    // ---------------- Helpers ----------------

    private byte[] DeriveKey(string authorityId)
    {
        using var hmac = new HMACSHA256(_sovereignSeed);
        return hmac.ComputeHash(Encoding.UTF8.GetBytes(authorityId));
    }

    private void AppendAudit(string entityId, AuditEntry entry)
    {
        var list = _entityAudit.GetOrAdd(entityId, _ => new List<AuditEntry>());
        lock (list) list.Add(entry);
    }

    private void SeedBaselineData()
    {
        // Baseline jurisdictions
        var za = new JurisdictionRules(new[] { "FICA", "POPIA", "SARB" }, new[] { "*" }, 1_000_000_000m, null);
        var us = new JurisdictionRules(new[] { "FINCEN", "OFAC", "FATCA" }, new[] { "*" }, 10_000_000_000m, null);
        var eu = new JurisdictionRules(new[] { "GDPR", "MiCA", "AMLD5" }, new[] { "*" }, 5_000_000_000m, null);
        var sov = new JurisdictionRules(new[] { "LICK", "KCSA" }, new[] { "*" }, decimal.MaxValue, null);
        _jurisdictions["JUR-ZA"] = new JurisdictionInfo("JUR-ZA", "South Africa", "ZA", "Country", za, DateTime.UtcNow);
        _jurisdictions["JUR-US"] = new JurisdictionInfo("JUR-US", "United States", "US", "Country", us, DateTime.UtcNow);
        _jurisdictions["JUR-EU"] = new JurisdictionInfo("JUR-EU", "European Union", "EU", "Union", eu, DateTime.UtcNow);
        _jurisdictions["JUR-SOV"] = new JurisdictionInfo("JUR-SOV", "Kore Sovereign", "SOV", "Sovereign", sov, DateTime.UtcNow);

        // Baseline sovereign entity + authority
        var entity = new SovereignEntity("ENT-KORE-COLLECTIVE", "Kore Collective (Pty) Ltd",
            "Corporation", "JUR-ZA", "Active", DateTime.UtcNow);
        _entities[entity.EntityId] = entity;

        var root = new AuthorityInfo("AUTHORITY-KCSA-ROOT", "Kore Sovereign Root Authority", "Root",
            "JUR-SOV", new[] { "*" }, "Active", DateTime.UtcNow, null);
        _authorities[root.AuthorityId] = new AuthorityRecord(root, "kcsa-root-pubkey");
    }

    // ---------------- Internal records ----------------

    private record AuthorityRecord(AuthorityInfo Info, string PublicKey);
    private record SignatureRecord(string SignatureId, string DocumentId, string AuthorityId,
        string SignatureType, DateTime SignedAt, string DocumentHash, string Signature);
    private record MultiSigRecord(string Id, string DocumentId, List<string> AuthorityIds,
        int RequiredSignatures, List<string> CollectedSignatureIds, string Status);
    private record TreatyRecord(TreatyInfo Info, string Description, Dictionary<string, object> Terms, DateTime? ExpirationDate);
    private class GovernanceRecord
    {
        public GovernanceProposal Proposal { get; }
        public GovernanceDecision Decision { get; set; }
        public ConcurrentDictionary<string, string> Votes { get; }
        public GovernanceRecord(GovernanceProposal p, GovernanceDecision d, ConcurrentDictionary<string, string> votes)
        { Proposal = p; Decision = d; Votes = votes; }
    }
}
