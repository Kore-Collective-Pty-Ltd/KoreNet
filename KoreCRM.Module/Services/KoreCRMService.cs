using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;

namespace KoreCRM.Module.Services;

public class KoreCRMService : IKoreCRMService
{
    private readonly ILogger<KoreCRMService> _logger;
    private readonly ConcurrentDictionary<string, ContactEntity> _contacts = new();
    private readonly ConcurrentDictionary<string, List<InteractionEntity>> _interactions = new();
    private readonly ConcurrentDictionary<string, List<NoteEntity>> _notes = new();
    private readonly ConcurrentDictionary<string, RelationshipEntity> _relationships = new();
    private readonly ConcurrentDictionary<string, BeneficiaryLinkEntity> _beneficiaryLinks = new();
    private readonly List<AuditEntry> _auditTrail = new();
    private readonly ConcurrentDictionary<string, CrmDlqEntryDto> _dlq = new();
    private readonly ConcurrentDictionary<string, CrmApprovalDto> _approvals = new();
    private readonly object _interactionLock = new();
    private readonly object _noteLock = new();
    private readonly object _counterLock = new();
    private readonly string _lickHmacKey;

    public KoreCRMService(ILogger<KoreCRMService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _lickHmacKey = configuration["Lick:HmacKey"]
            ?? configuration["KORE_LICK_HMAC_KEY"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
            ?? "";
    }

    private string GenerateId(string prefix) => $"{prefix}-{Guid.NewGuid().ToString("N")[..12]}";

    private string LickSign(string payload)
    {
        if (string.IsNullOrEmpty(_lickHmacKey)) return "";
        var key = Encoding.UTF8.GetBytes(_lickHmacKey);
        var data = Encoding.UTF8.GetBytes(payload);
        using var hmac = new HMACSHA256(key);
        return Convert.ToHexString(hmac.ComputeHash(data)).ToLowerInvariant();
    }

    private void Audit(string entityType, string entityId, string action, string actor = "system", string tenantId = "")
    {
        var entry = new AuditEntry(GenerateId("CAUD"), entityType, entityId, action, actor, tenantId, DateTime.UtcNow.ToString("o"));
        lock (_auditTrail) { _auditTrail.Add(entry); }
        _logger.LogInformation("CRM AUDIT: {Action} {EntityType} {EntityId} by {Actor}", action, entityType, entityId, actor);
    }

    public Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new ServiceResult(true, "KoreCRM processed", new Dictionary<string, object>
        {
            ["operation"] = request.Operation,
            ["module"] = "KoreCRM",
            ["version"] = "7.7.7"
        }));
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public Task<ContactDto> CreateContactAsync(CreateContactDto dto, CancellationToken ct = default)
    {
        var resolvedName = !string.IsNullOrWhiteSpace(dto.FullName)
            ? dto.FullName
            : $"{dto.FirstName} {dto.LastName}".Trim();
        if (string.IsNullOrWhiteSpace(resolvedName) && string.IsNullOrWhiteSpace(dto.OrganizationName))
            throw new ArgumentException("Contact must have a name or organization_name");

        var entity = new ContactEntity
        {
            ContactId = GenerateId("CRM"),
            ContactType = dto.ContactType,
            Status = "ACTIVE",
            FullName = resolvedName ?? dto.OrganizationName ?? "",
            OrganizationName = dto.OrganizationName,
            Email = dto.Email,
            Phone = dto.Phone,
            Mobile = dto.Mobile,
            Country = dto.Country,
            PrimaryBic = dto.PrimaryBic,
            PrimaryAccount = dto.PrimaryAccount,
            PrimaryBankName = dto.PrimaryBankName,
            PrimaryBranchCode = dto.PrimaryBranchCode,
            PrimaryCurrency = dto.PrimaryCurrency,
            KycStatus = "NOT_STARTED",
            RiskRating = "UNRATED",
            SanctionsStatus = "CLEAR",
            Segment = dto.Segment,
            Tier = dto.Tier,
            Tags = dto.Tags ?? new List<string>(),
            TenantId = dto.TenantId,
            AssignedTo = dto.AssignedTo,
            CreatedAt = DateTime.UtcNow.ToString("o"),
            CreatedBy = dto.CreatedBy ?? "system"
        };
        entity.LickSignature = LickSign(JsonSerializer.Serialize(new { entity.ContactId, entity.FullName, entity.CreatedAt }));

        _contacts[entity.ContactId] = entity;
        _interactions[entity.ContactId] = new List<InteractionEntity>();
        _notes[entity.ContactId] = new List<NoteEntity>();

        Audit("CONTACT", entity.ContactId, "CREATE", dto.CreatedBy ?? "system", dto.TenantId);
        return Task.FromResult(MapToDto(entity));
    }

    public Task<ContactDto?> GetContactAsync(string contactId, CancellationToken ct = default)
    {
        return Task.FromResult(_contacts.TryGetValue(contactId, out var entity) ? MapToDto(entity) : null);
    }

    public Task<ContactDto> UpdateContactAsync(string contactId, UpdateContactDto dto, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var entity))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        if (dto.FirstName != null)
        {
            var parts = entity.FullName.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            var rest = parts.Length > 1 ? string.Join(' ', parts.Skip(1)) : "";
            entity.FullName = string.IsNullOrEmpty(rest) ? dto.FirstName : $"{dto.FirstName} {rest}".Trim();
        }
        if (dto.LastName != null)
        {
            var parts = entity.FullName.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            var head = parts.Length > 1 ? string.Join(' ', parts.Take(parts.Length - 1)) : (parts.Length == 1 ? parts[0] : "");
            entity.FullName = string.IsNullOrEmpty(head) ? dto.LastName : $"{head} {dto.LastName}".Trim();
        }
        if (dto.FullName != null) entity.FullName = dto.FullName;
        if (dto.Email != null) entity.Email = dto.Email;
        if (dto.Phone != null) entity.Phone = dto.Phone;
        if (dto.Mobile != null) entity.Mobile = dto.Mobile;
        if (dto.Country != null) entity.Country = dto.Country;
        if (dto.PrimaryBic != null) entity.PrimaryBic = dto.PrimaryBic;
        if (dto.PrimaryAccount != null) entity.PrimaryAccount = dto.PrimaryAccount;
        if (dto.Status != null) entity.Status = dto.Status;
        if (dto.Segment != null) entity.Segment = dto.Segment;
        if (dto.Tier != null) entity.Tier = dto.Tier;
        if (dto.AssignedTo != null) entity.AssignedTo = dto.AssignedTo;
        entity.UpdatedAt = DateTime.UtcNow.ToString("o");
        entity.LickSignature = LickSign(JsonSerializer.Serialize(new { entity.ContactId, entity.FullName, entity.UpdatedAt }));

        Audit("CONTACT", contactId, "UPDATE", dto.UpdatedBy ?? "system", entity.TenantId);
        return Task.FromResult(MapToDto(entity));
    }

    public Task<ContactDto> DeleteContactAsync(string contactId, bool permanent = false, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var entity))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        if (permanent)
        {
            _contacts.TryRemove(contactId, out _);
            _interactions.TryRemove(contactId, out _);
            _notes.TryRemove(contactId, out _);
            var linkIds = _beneficiaryLinks.Where(kv => kv.Value.ContactId == contactId).Select(kv => kv.Key).ToList();
            foreach (var linkId in linkIds) _beneficiaryLinks.TryRemove(linkId, out _);
            var relIds = _relationships.Where(kv => kv.Value.SourceContactId == contactId || kv.Value.TargetContactId == contactId).Select(kv => kv.Key).ToList();
            foreach (var relId in relIds) _relationships.TryRemove(relId, out _);
            Audit("CONTACT", contactId, "HARD_DELETE", "system", entity.TenantId);
        }
        else
        {
            entity.Status = "ARCHIVED";
            entity.UpdatedAt = DateTime.UtcNow.ToString("o");
            Audit("CONTACT", contactId, "ARCHIVE", "system", entity.TenantId);
        }
        return Task.FromResult(MapToDto(entity));
    }

    public Task<List<ContactDto>> SearchContactsAsync(SearchContactsDto dto, CancellationToken ct = default)
    {
        var results = _contacts.Values.AsEnumerable();

        if (!string.IsNullOrWhiteSpace(dto.Name))
            results = results.Where(c => c.FullName.Contains(dto.Name, StringComparison.OrdinalIgnoreCase)
                || c.OrganizationName.Contains(dto.Name, StringComparison.OrdinalIgnoreCase));
        if (!string.IsNullOrWhiteSpace(dto.Email))
            results = results.Where(c => c.Email == dto.Email);
        if (!string.IsNullOrWhiteSpace(dto.Country))
            results = results.Where(c => c.Country == dto.Country);
        if (!string.IsNullOrWhiteSpace(dto.ContactType))
            results = results.Where(c => c.ContactType == dto.ContactType);
        if (!string.IsNullOrWhiteSpace(dto.Status))
            results = results.Where(c => c.Status == dto.Status);
        if (!string.IsNullOrWhiteSpace(dto.KycStatus))
            results = results.Where(c => c.KycStatus == dto.KycStatus);
        if (!string.IsNullOrWhiteSpace(dto.RiskRating))
            results = results.Where(c => c.RiskRating == dto.RiskRating);
        if (!string.IsNullOrWhiteSpace(dto.TenantId))
            results = results.Where(c => c.TenantId == dto.TenantId);
        if (!string.IsNullOrWhiteSpace(dto.Bic))
            results = results.Where(c => c.PrimaryBic == dto.Bic);
        if (!string.IsNullOrWhiteSpace(dto.Segment))
            results = results.Where(c => c.Segment == dto.Segment);
        if (!string.IsNullOrWhiteSpace(dto.Tag))
            results = results.Where(c => c.Tags.Contains(dto.Tag));

        return Task.FromResult(results
            .OrderByDescending(c => c.CreatedAt)
            .Skip(dto.Offset)
            .Take(dto.Limit)
            .Select(MapToDto)
            .ToList());
    }

    public Task<BeneficiaryLinkDto> LinkBeneficiaryAsync(string contactId, string beneficiaryId, bool isPrimary = false, CancellationToken ct = default)
    {
        if (!_contacts.ContainsKey(contactId))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var existing = _beneficiaryLinks.Values.FirstOrDefault(l => l.ContactId == contactId && l.BeneficiaryId == beneficiaryId);
        if (existing != null)
            throw new InvalidOperationException($"Beneficiary {beneficiaryId} already linked to {contactId}");

        var link = new BeneficiaryLinkEntity
        {
            LinkId = GenerateId("BLINK"),
            ContactId = contactId,
            BeneficiaryId = beneficiaryId,
            IsPrimary = isPrimary,
            LinkedAt = DateTime.UtcNow.ToString("o")
        };
        _beneficiaryLinks[link.LinkId] = link;
        Audit("BENEFICIARY_LINK", link.LinkId, "LINK", "system", _contacts[contactId].TenantId);
        return Task.FromResult(new BeneficiaryLinkDto(link.LinkId, link.ContactId, link.BeneficiaryId, link.IsPrimary, link.LinkedAt));
    }

    public Task UnlinkBeneficiaryAsync(string contactId, string beneficiaryId, CancellationToken ct = default)
    {
        var link = _beneficiaryLinks.Values.FirstOrDefault(l => l.ContactId == contactId && l.BeneficiaryId == beneficiaryId);
        if (link == null) throw new KeyNotFoundException($"No link between {contactId} and {beneficiaryId}");
        _beneficiaryLinks.TryRemove(link.LinkId, out _);
        Audit("BENEFICIARY_LINK", link.LinkId, "UNLINK", "system");
        return Task.CompletedTask;
    }

    public Task<List<BeneficiaryLinkDto>> GetContactBeneficiariesAsync(string contactId, CancellationToken ct = default)
    {
        if (!_contacts.ContainsKey(contactId))
            throw new KeyNotFoundException($"Contact {contactId} not found");
        return Task.FromResult(_beneficiaryLinks.Values
            .Where(l => l.ContactId == contactId)
            .Select(l => new BeneficiaryLinkDto(l.LinkId, l.ContactId, l.BeneficiaryId, l.IsPrimary, l.LinkedAt))
            .ToList());
    }

    public Task<ContactDto> UpdateKYCStatusAsync(string contactId, KYCUpdateDto dto, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var entity))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        entity.KycStatus = dto.KycStatus;
        if (dto.KycStatus == "VERIFIED") entity.KycVerifiedAt = DateTime.UtcNow.ToString("o");
        if (dto.RiskRating != null) entity.RiskRating = dto.RiskRating;
        if (dto.PepStatus != null) entity.PepStatus = dto.PepStatus;
        if (dto.SanctionsStatus != null) entity.SanctionsStatus = dto.SanctionsStatus;
        entity.UpdatedAt = DateTime.UtcNow.ToString("o");
        entity.LickSignature = LickSign(JsonSerializer.Serialize(new { entity.ContactId, entity.KycStatus, entity.UpdatedAt }));

        Audit("CONTACT", contactId, "KYC_UPDATE", dto.Reviewer, entity.TenantId);
        return Task.FromResult(MapToDto(entity));
    }

    public Task<ScreeningResultDto> RunSanctionsScreeningAsync(string contactId, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var entity))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var highRiskCountries = new HashSet<string> { "IR", "KP", "SY", "CU", "VE", "MM", "AF", "IQ", "LY", "SO", "SS", "YE" };
        var riskScore = highRiskCountries.Contains(entity.Country.ToUpperInvariant()) ? 75.0 : 0.0;
        var status = riskScore >= 75 ? "ELEVATED_RISK" : "CLEAR";

        entity.SanctionsStatus = status;
        entity.RiskRating = riskScore >= 75 ? "HIGH" : riskScore >= 50 ? "MEDIUM" : "LOW";
        entity.UpdatedAt = DateTime.UtcNow.ToString("o");

        Audit("CONTACT", contactId, "SANCTIONS_SCREENING", "system", entity.TenantId);
        return Task.FromResult(new ScreeningResultDto(contactId, entity.FullName, entity.Country, status, riskScore, DateTime.UtcNow.ToString("o"), false, false, ""));
    }

    public Task<InteractionDto> AddInteractionAsync(string contactId, AddInteractionDto dto, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var contact))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var entity = new InteractionEntity
        {
            InteractionId = GenerateId("INT"),
            ContactId = contactId,
            InteractionType = dto.InteractionType,
            Subject = dto.Subject,
            Description = dto.Description,
            Outcome = dto.Outcome,
            PerformedBy = dto.PerformedBy,
            ReferenceId = dto.ReferenceId,
            ReferenceType = dto.ReferenceType,
            CreatedAt = DateTime.UtcNow.ToString("o")
        };

        lock (_interactionLock)
        {
            if (!_interactions.ContainsKey(contactId))
                _interactions[contactId] = new List<InteractionEntity>();
            _interactions[contactId].Add(entity);
        }
        Interlocked.Increment(ref contact.InteractionCount);
        contact.LastInteractionAt = entity.CreatedAt;

        return Task.FromResult(new InteractionDto(entity.InteractionId, entity.ContactId, entity.InteractionType, entity.Subject, entity.Description, entity.PerformedBy, entity.CreatedAt));
    }

    public Task<List<InteractionDto>> GetInteractionsAsync(string contactId, string? interactionType = null, int limit = 50, CancellationToken ct = default)
    {
        if (!_contacts.ContainsKey(contactId))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        List<InteractionEntity> snapshot;
        lock (_interactionLock)
        {
            snapshot = _interactions.GetValueOrDefault(contactId, new List<InteractionEntity>()).ToList();
        }
        var interactions = snapshot.AsEnumerable();
        if (!string.IsNullOrWhiteSpace(interactionType))
            interactions = interactions.Where(i => i.InteractionType == interactionType);

        return Task.FromResult(interactions
            .OrderByDescending(i => i.CreatedAt)
            .Take(limit)
            .Select(i => new InteractionDto(i.InteractionId, i.ContactId, i.InteractionType, i.Subject, i.Description, i.PerformedBy, i.CreatedAt))
            .ToList());
    }

    public Task<NoteDto> AddNoteAsync(string contactId, AddNoteDto dto, CancellationToken ct = default)
    {
        if (!_contacts.ContainsKey(contactId))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var entity = new NoteEntity
        {
            NoteId = GenerateId("NOTE"),
            ContactId = contactId,
            Title = dto.Title,
            Body = dto.Body,
            Author = dto.Author,
            Pinned = dto.Pinned,
            CreatedAt = DateTime.UtcNow.ToString("o")
        };
        lock (_noteLock)
        {
            if (!_notes.ContainsKey(contactId))
                _notes[contactId] = new List<NoteEntity>();
            _notes[contactId].Add(entity);
        }

        return Task.FromResult(new NoteDto(entity.NoteId, entity.ContactId, entity.Title, entity.Body, entity.Author, entity.Pinned, entity.CreatedAt));
    }

    public Task<List<NoteDto>> GetNotesAsync(string contactId, CancellationToken ct = default)
    {
        if (!_contacts.ContainsKey(contactId))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        List<NoteEntity> noteSnapshot;
        lock (_noteLock)
        {
            noteSnapshot = _notes.GetValueOrDefault(contactId, new List<NoteEntity>()).ToList();
        }
        var pinned = noteSnapshot.Where(n => n.Pinned).Select(n => new NoteDto(n.NoteId, n.ContactId, n.Title, n.Body, n.Author, n.Pinned, n.CreatedAt));
        var unpinned = noteSnapshot.Where(n => !n.Pinned).OrderByDescending(n => n.CreatedAt).Select(n => new NoteDto(n.NoteId, n.ContactId, n.Title, n.Body, n.Author, n.Pinned, n.CreatedAt));
        return Task.FromResult(pinned.Concat(unpinned).ToList());
    }

    public Task<RelationshipDto> AddRelationshipAsync(AddRelationshipDto dto, CancellationToken ct = default)
    {
        if (!_contacts.ContainsKey(dto.SourceContactId))
            throw new KeyNotFoundException($"Contact {dto.SourceContactId} not found");
        if (!_contacts.ContainsKey(dto.TargetContactId))
            throw new KeyNotFoundException($"Contact {dto.TargetContactId} not found");

        var entity = new RelationshipEntity
        {
            RelationshipId = GenerateId("REL"),
            SourceContactId = dto.SourceContactId,
            TargetContactId = dto.TargetContactId,
            RelationshipType = dto.RelationshipType,
            Description = dto.Description,
            EffectiveFrom = dto.EffectiveFrom,
            EffectiveTo = dto.EffectiveTo,
            CreatedAt = DateTime.UtcNow.ToString("o")
        };
        _relationships[entity.RelationshipId] = entity;
        Audit("RELATIONSHIP", entity.RelationshipId, "CREATE", "system", _contacts[dto.SourceContactId].TenantId);

        return Task.FromResult(new RelationshipDto(entity.RelationshipId, entity.SourceContactId, entity.TargetContactId, entity.RelationshipType, entity.Description, entity.CreatedAt));
    }

    public Task<List<RelationshipDto>> GetRelationshipsAsync(string contactId, string direction = "all", CancellationToken ct = default)
    {
        if (!_contacts.ContainsKey(contactId))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var results = _relationships.Values.Where(r =>
            ((direction is "all" or "outgoing") && r.SourceContactId == contactId) ||
            ((direction is "all" or "incoming") && r.TargetContactId == contactId)
        );
        return Task.FromResult(results.Select(r => new RelationshipDto(r.RelationshipId, r.SourceContactId, r.TargetContactId, r.RelationshipType, r.Description, r.CreatedAt)).ToList());
    }

    public Task<PaymentRecordDto> RecordPaymentAsync(string contactId, RecordPaymentDto dto, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var entity))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        Interlocked.Increment(ref entity.TotalPayments);
        lock (_counterLock) { entity.TotalPaymentValueZar += dto.AmountZar; }
        entity.UpdatedAt = DateTime.UtcNow.ToString("o");

        lock (_interactionLock)
        {
            _interactions.GetOrAdd(contactId, _ => new List<InteractionEntity>()).Add(new InteractionEntity
            {
                InteractionId = GenerateId("INT"),
                ContactId = contactId,
                InteractionType = "PAYMENT",
                Subject = $"Payment: {dto.AmountZar:F2} ZAR ({dto.PaymentType})",
                Description = $"Kore ID: {dto.KoreId}, UETR: {dto.Uetr}",
                PerformedBy = "system",
                ReferenceId = dto.KoreId,
                ReferenceType = "PAYMENT",
                CreatedAt = DateTime.UtcNow.ToString("o")
            });
        }

        return Task.FromResult(new PaymentRecordDto(contactId, entity.TotalPayments, Math.Round(entity.TotalPaymentValueZar, 2)));
    }

    public Task<SettlementRecordDto> RecordSettlementAsync(string contactId, RecordSettlementDto dto, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var entity))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        Interlocked.Increment(ref entity.TotalSettlements);
        entity.UpdatedAt = DateTime.UtcNow.ToString("o");

        lock (_interactionLock)
        {
            _interactions.GetOrAdd(contactId, _ => new List<InteractionEntity>()).Add(new InteractionEntity
            {
                InteractionId = GenerateId("INT"),
                ContactId = contactId,
                InteractionType = "SETTLEMENT",
                Subject = $"Settlement: {dto.AmountZar:F2} ZAR ({dto.SettlementType})",
                Description = $"Settlement ID: {dto.SettlementId}",
                PerformedBy = "system",
                ReferenceId = dto.SettlementId,
                ReferenceType = "SETTLEMENT",
                CreatedAt = DateTime.UtcNow.ToString("o")
            });
        }

        return Task.FromResult(new SettlementRecordDto(contactId, entity.TotalSettlements));
    }

    public Task<Contact360Dto> GetContact360Async(string contactId, CancellationToken ct = default)
    {
        if (!_contacts.TryGetValue(contactId, out var entity))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var beneficiaries = _beneficiaryLinks.Values
            .Where(l => l.ContactId == contactId)
            .Select(l => new BeneficiaryLinkDto(l.LinkId, l.ContactId, l.BeneficiaryId, l.IsPrimary, l.LinkedAt))
            .ToList();
        List<InteractionEntity> intSnapshot;
        lock (_interactionLock)
        {
            intSnapshot = _interactions.GetValueOrDefault(contactId, new List<InteractionEntity>()).ToList();
        }
        var interactions = intSnapshot
            .OrderByDescending(i => i.CreatedAt).Take(100)
            .Select(i => new InteractionDto(i.InteractionId, i.ContactId, i.InteractionType, i.Subject, i.Description, i.PerformedBy, i.CreatedAt))
            .ToList();
        List<NoteEntity> noteSnap;
        lock (_noteLock)
        {
            noteSnap = _notes.GetValueOrDefault(contactId, new List<NoteEntity>()).ToList();
        }
        var notes = noteSnap
            .Select(n => new NoteDto(n.NoteId, n.ContactId, n.Title, n.Body, n.Author, n.Pinned, n.CreatedAt))
            .ToList();
        var relationships = _relationships.Values
            .Where(r => r.SourceContactId == contactId || r.TargetContactId == contactId)
            .Select(r => new RelationshipDto(r.RelationshipId, r.SourceContactId, r.TargetContactId, r.RelationshipType, r.Description, r.CreatedAt))
            .ToList();

        return Task.FromResult(new Contact360Dto(MapToDto(entity), beneficiaries, interactions, notes, relationships, ""));
    }

    public Task<DashboardDto> GetDashboardAsync(CancellationToken ct = default)
    {
        var all = _contacts.Values;
        int auditCount;
        lock (_auditTrail) { auditCount = _auditTrail.Count; }

        return Task.FromResult(new DashboardDto(
            all.Count,
            all.Count(c => c.Status == "ACTIVE"),
            _beneficiaryLinks.Count,
            InteractionCountSnapshot(),
            NoteCountSnapshot(),
            _relationships.Count,
            auditCount,
            JsonSerializer.Serialize(new
            {
                by_type = all.GroupBy(c => c.ContactType).ToDictionary(g => g.Key, g => g.Count()),
                by_kyc = all.GroupBy(c => c.KycStatus).ToDictionary(g => g.Key, g => g.Count()),
                by_risk = all.GroupBy(c => c.RiskRating).ToDictionary(g => g.Key, g => g.Count()),
                total_payment_value_zar = Math.Round(all.Sum(c => c.TotalPaymentValueZar), 2)
            })
        ));
    }

    public Task<CrmDlqEntryDto> DeadLetterAsync(CreateCrmDlqEntryDto dto, CancellationToken ct = default)
    {
        var entry = new CrmDlqEntryDto(
            GenerateId("dlq"), dto.Source, dto.EventType, dto.Reason,
            dto.Payload, dto.ContactId, dto.RelatedId,
            DateTime.UtcNow.ToString("o"));
        _dlq[entry.DlqId] = entry;
        _logger.LogWarning("CRM dead-letter {DlqId}: {EventType} from {Source} — {Reason}",
            entry.DlqId, entry.EventType, entry.Source, entry.Reason);
        return Task.FromResult(entry);
    }

    public Task<CrmDlqStatsDto> GetDlqStatsAsync(CancellationToken ct = default) =>
        Task.FromResult(new CrmDlqStatsDto(_dlq.Count, _dlq.Count, 0, 0));

    public Task<CrmApprovalDto> RequestApprovalAsync(
        string contactId, CreateCrmApprovalDto dto, CancellationToken ct = default)
    {
        var approval = new CrmApprovalDto(
            GenerateId("appr"), contactId, dto.ApprovalType, dto.Title,
            dto.Description, dto.Amount, dto.Currency, dto.RequestedBy,
            dto.RequiredApprovals <= 0 ? 1 : dto.RequiredApprovals,
            dto.EligibleApprovers ?? [], [], "PENDING",
            dto.RelatedId, dto.RelatedType, DateTime.UtcNow.ToString("o"));
        _approvals[approval.ApprovalId] = approval;
        _logger.LogInformation("CRM approval {ApprovalId} requested ({ApprovalType}) for contact {ContactId}",
            approval.ApprovalId, approval.ApprovalType, contactId);
        return Task.FromResult(approval);
    }

    public Task<CrmApprovalDto?> GetApprovalAsync(string approvalId, CancellationToken ct = default) =>
        Task.FromResult(_approvals.TryGetValue(approvalId, out var a) ? a : null);

    public Task<List<CrmApprovalDto>> GetApprovalQueueAsync(
        string? status, string? contactId, int limit, CancellationToken ct = default)
    {
        if (limit <= 0) limit = 100;
        var q = _approvals.Values.AsEnumerable();
        if (!string.IsNullOrWhiteSpace(status))
            q = q.Where(a => string.Equals(a.Status, status, StringComparison.OrdinalIgnoreCase));
        if (!string.IsNullOrWhiteSpace(contactId))
            q = q.Where(a => a.ContactId == contactId);
        return Task.FromResult(q.OrderBy(a => a.CreatedAt).Take(limit).ToList());
    }

    private int InteractionCountSnapshot()
    {
        lock (_interactionLock) { return _interactions.Values.Sum(l => l.Count); }
    }

    private int NoteCountSnapshot()
    {
        lock (_noteLock) { return _notes.Values.Sum(l => l.Count); }
    }

    private static ContactDto MapToDto(ContactEntity e) => new(
        e.ContactId, e.ContactType, e.Status, e.FullName, e.OrganizationName,
        e.Email, e.Phone, e.Country, e.PrimaryBic, e.PrimaryAccount,
        e.KycStatus, e.RiskRating, e.SanctionsStatus, e.TenantId,
        e.TotalPayments, Math.Round(e.TotalPaymentValueZar, 2), e.TotalSettlements,
        e.CreatedAt, e.LickSignature, ""
    );

    // --- Internal entities ---

    private class ContactEntity
    {
        public string ContactId { get; set; } = "";
        public string ContactType { get; set; } = "INDIVIDUAL";
        public string Status { get; set; } = "ACTIVE";
        public string FullName { get; set; } = "";
        public string OrganizationName { get; set; } = "";
        public string Email { get; set; } = "";
        public string Phone { get; set; } = "";
        public string Mobile { get; set; } = "";
        public string Country { get; set; } = "ZA";
        public string PrimaryBic { get; set; } = "";
        public string PrimaryAccount { get; set; } = "";
        public string PrimaryBankName { get; set; } = "";
        public string PrimaryBranchCode { get; set; } = "";
        public string PrimaryCurrency { get; set; } = "ZAR";
        public string KycStatus { get; set; } = "NOT_STARTED";
        public string KycVerifiedAt { get; set; } = "";
        public string RiskRating { get; set; } = "UNRATED";
        public string SanctionsStatus { get; set; } = "CLEAR";
        public string PepStatus { get; set; } = "NOT_CHECKED";
        public string Segment { get; set; } = "";
        public string Tier { get; set; } = "";
        public List<string> Tags { get; set; } = new();
        public string TenantId { get; set; } = "";
        public string AssignedTo { get; set; } = "";
        public int TotalPayments;
        public double TotalPaymentValueZar { get; set; }
        public int TotalSettlements;
        public int InteractionCount;
        public string LastInteractionAt { get; set; } = "";
        public string CreatedAt { get; set; } = "";
        public string UpdatedAt { get; set; } = "";
        public string CreatedBy { get; set; } = "system";
        public string LickSignature { get; set; } = "";
    }

    private class InteractionEntity
    {
        public string InteractionId { get; set; } = "";
        public string ContactId { get; set; } = "";
        public string InteractionType { get; set; } = "NOTE";
        public string Subject { get; set; } = "";
        public string Description { get; set; } = "";
        public string Outcome { get; set; } = "";
        public string PerformedBy { get; set; } = "system";
        public string ReferenceId { get; set; } = "";
        public string ReferenceType { get; set; } = "";
        public string CreatedAt { get; set; } = "";
    }

    private class NoteEntity
    {
        public string NoteId { get; set; } = "";
        public string ContactId { get; set; } = "";
        public string Title { get; set; } = "";
        public string Body { get; set; } = "";
        public string Author { get; set; } = "system";
        public bool Pinned { get; set; }
        public string CreatedAt { get; set; } = "";
    }

    private class RelationshipEntity
    {
        public string RelationshipId { get; set; } = "";
        public string SourceContactId { get; set; } = "";
        public string TargetContactId { get; set; } = "";
        public string RelationshipType { get; set; } = "PARTNER";
        public string Description { get; set; } = "";
        public string EffectiveFrom { get; set; } = "";
        public string EffectiveTo { get; set; } = "";
        public string CreatedAt { get; set; } = "";
    }

    private class BeneficiaryLinkEntity
    {
        public string LinkId { get; set; } = "";
        public string ContactId { get; set; } = "";
        public string BeneficiaryId { get; set; } = "";
        public bool IsPrimary { get; set; }
        public string LinkedAt { get; set; } = "";
    }

    private record AuditEntry(string AuditId, string EntityType, string EntityId, string Action, string Actor, string TenantId, string Timestamp);
}
