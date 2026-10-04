using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace KoreCRM.Module.Services;

/// <summary>
/// Durable IKoreCRMService backed by FabricDbContext (korenet_fabric). Drop-in
/// replacement for the in-process KoreCRMService: contacts, interactions,
/// notes, relationships, beneficiary links and the CRM audit trail all survive
/// pod restart. Counter updates use atomic SQL UPDATE ... col = col + n to
/// preserve the old Interlocked semantics across replicas.
/// </summary>
public class EfKoreCRMService : IKoreCRMService
{
    private readonly FabricDbContext _db;
    private readonly ILogger<EfKoreCRMService> _logger;
    private readonly string _lickHmacKey;

    public EfKoreCRMService(FabricDbContext db, ILogger<EfKoreCRMService> logger, IConfiguration configuration)
    {
        _db = db;
        _logger = logger;
        _lickHmacKey = configuration["Lick:HmacKey"]
            ?? configuration["KORE_LICK_HMAC_KEY"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
            ?? "";
    }

    private static string GenerateId(string prefix) => $"{prefix}-{Guid.NewGuid().ToString("N")[..12]}";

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
        _db.CrmAuditEntries.Add(new CrmAuditEntryEntity
        {
            AuditId = GenerateId("CAUD"),
            EntityType = entityType,
            EntityId = entityId,
            Action = action,
            Actor = actor,
            TenantId = tenantId,
            OccurredAtUtc = DateTime.UtcNow
        });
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

    public async Task<ContactDto> CreateContactAsync(CreateContactDto dto, CancellationToken ct = default)
    {
        var resolvedName = !string.IsNullOrWhiteSpace(dto.FullName)
            ? dto.FullName
            : $"{dto.FirstName} {dto.LastName}".Trim();
        if (string.IsNullOrWhiteSpace(resolvedName) && string.IsNullOrWhiteSpace(dto.OrganizationName))
            throw new ArgumentException("Contact must have a name or organization_name");

        var now = DateTime.UtcNow;
        var entity = new CrmContactEntity
        {
            ContactId = GenerateId("CRM"),
            ContactType = dto.ContactType,
            Status = "ACTIVE",
            FullName = resolvedName ?? dto.OrganizationName ?? "",
            OrganizationName = dto.OrganizationName ?? "",
            Email = dto.Email ?? "",
            Phone = dto.Phone ?? "",
            Mobile = dto.Mobile ?? "",
            Country = dto.Country ?? "ZA",
            PrimaryBic = dto.PrimaryBic ?? "",
            PrimaryAccount = dto.PrimaryAccount ?? "",
            PrimaryBankName = dto.PrimaryBankName ?? "",
            PrimaryBranchCode = dto.PrimaryBranchCode ?? "",
            PrimaryCurrency = dto.PrimaryCurrency ?? "ZAR",
            KycStatus = "NOT_STARTED",
            RiskRating = "UNRATED",
            SanctionsStatus = "CLEAR",
            Segment = dto.Segment ?? "",
            Tier = dto.Tier ?? "",
            Tags = dto.Tags ?? new List<string>(),
            TenantId = dto.TenantId ?? "",
            AssignedTo = dto.AssignedTo ?? "",
            CreatedAtUtc = now,
            CreatedBy = dto.CreatedBy ?? "system"
        };
        entity.LickSignature = LickSign(JsonSerializer.Serialize(new { entity.ContactId, entity.FullName, CreatedAt = now.ToString("o") }));

        _db.CrmContacts.Add(entity);
        Audit("CONTACT", entity.ContactId, "CREATE", dto.CreatedBy ?? "system", dto.TenantId);
        await _db.SaveChangesAsync(ct);
        return MapToDto(entity);
    }

    public async Task<ContactDto?> GetContactAsync(string contactId, CancellationToken ct = default)
    {
        var entity = await _db.CrmContacts.AsNoTracking()
            .SingleOrDefaultAsync(c => c.ContactId == contactId, ct);
        return entity is null ? null : MapToDto(entity);
    }

    public async Task<ContactDto> UpdateContactAsync(string contactId, UpdateContactDto dto, CancellationToken ct = default)
    {
        var entity = await _db.CrmContacts.SingleOrDefaultAsync(c => c.ContactId == contactId, ct)
            ?? throw new KeyNotFoundException($"Contact {contactId} not found");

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
        entity.UpdatedAtUtc = DateTime.UtcNow;
        entity.LickSignature = LickSign(JsonSerializer.Serialize(new { entity.ContactId, entity.FullName, UpdatedAt = entity.UpdatedAtUtc.Value.ToString("o") }));

        Audit("CONTACT", contactId, "UPDATE", dto.UpdatedBy ?? "system", entity.TenantId);
        await _db.SaveChangesAsync(ct);
        return MapToDto(entity);
    }

    public async Task<ContactDto> DeleteContactAsync(string contactId, bool permanent = false, CancellationToken ct = default)
    {
        var entity = await _db.CrmContacts.SingleOrDefaultAsync(c => c.ContactId == contactId, ct)
            ?? throw new KeyNotFoundException($"Contact {contactId} not found");

        if (permanent)
        {
            await using var tx = await _db.Database.BeginTransactionAsync(ct);
            await _db.CrmInteractions.Where(i => i.ContactId == contactId).ExecuteDeleteAsync(ct);
            await _db.CrmNotes.Where(n => n.ContactId == contactId).ExecuteDeleteAsync(ct);
            await _db.CrmBeneficiaryLinks.Where(l => l.ContactId == contactId).ExecuteDeleteAsync(ct);
            await _db.CrmRelationships.Where(r => r.SourceContactId == contactId || r.TargetContactId == contactId).ExecuteDeleteAsync(ct);
            _db.CrmContacts.Remove(entity);
            Audit("CONTACT", contactId, "HARD_DELETE", "system", entity.TenantId);
            await _db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
        }
        else
        {
            entity.Status = "ARCHIVED";
            entity.UpdatedAtUtc = DateTime.UtcNow;
            Audit("CONTACT", contactId, "ARCHIVE", "system", entity.TenantId);
            await _db.SaveChangesAsync(ct);
        }
        return MapToDto(entity);
    }

    public async Task<List<ContactDto>> SearchContactsAsync(SearchContactsDto dto, CancellationToken ct = default)
    {
        var results = _db.CrmContacts.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(dto.Name))
            results = results.Where(c => EF.Functions.ILike(c.FullName, $"%{dto.Name}%")
                || EF.Functions.ILike(c.OrganizationName, $"%{dto.Name}%"));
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

        var page = await results
            .OrderByDescending(c => c.CreatedAtUtc)
            .Skip(dto.Offset)
            .Take(dto.Limit)
            .ToListAsync(ct);
        return page.Select(MapToDto).ToList();
    }

    public async Task<BeneficiaryLinkDto> LinkBeneficiaryAsync(string contactId, string beneficiaryId, bool isPrimary = false, CancellationToken ct = default)
    {
        var tenant = await _db.CrmContacts.Where(c => c.ContactId == contactId)
            .Select(c => c.TenantId).SingleOrDefaultAsync(ct)
            ?? throw new KeyNotFoundException($"Contact {contactId} not found");

        var exists = await _db.CrmBeneficiaryLinks
            .AnyAsync(l => l.ContactId == contactId && l.BeneficiaryId == beneficiaryId, ct);
        if (exists)
            throw new InvalidOperationException($"Beneficiary {beneficiaryId} already linked to {contactId}");

        var link = new CrmBeneficiaryLinkEntity
        {
            LinkId = GenerateId("BLINK"),
            ContactId = contactId,
            BeneficiaryId = beneficiaryId,
            IsPrimary = isPrimary,
            LinkedAtUtc = DateTime.UtcNow
        };
        _db.CrmBeneficiaryLinks.Add(link);
        Audit("BENEFICIARY_LINK", link.LinkId, "LINK", "system", tenant);
        await _db.SaveChangesAsync(ct);
        return new BeneficiaryLinkDto(link.LinkId, link.ContactId, link.BeneficiaryId, link.IsPrimary, link.LinkedAtUtc.ToString("o"));
    }

    public async Task UnlinkBeneficiaryAsync(string contactId, string beneficiaryId, CancellationToken ct = default)
    {
        var link = await _db.CrmBeneficiaryLinks
            .SingleOrDefaultAsync(l => l.ContactId == contactId && l.BeneficiaryId == beneficiaryId, ct)
            ?? throw new KeyNotFoundException($"No link between {contactId} and {beneficiaryId}");
        _db.CrmBeneficiaryLinks.Remove(link);
        Audit("BENEFICIARY_LINK", link.LinkId, "UNLINK", "system");
        await _db.SaveChangesAsync(ct);
    }

    public async Task<List<BeneficiaryLinkDto>> GetContactBeneficiariesAsync(string contactId, CancellationToken ct = default)
    {
        if (!await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct))
            throw new KeyNotFoundException($"Contact {contactId} not found");
        var links = await _db.CrmBeneficiaryLinks.AsNoTracking()
            .Where(l => l.ContactId == contactId)
            .ToListAsync(ct);
        return links.Select(l => new BeneficiaryLinkDto(l.LinkId, l.ContactId, l.BeneficiaryId, l.IsPrimary, l.LinkedAtUtc.ToString("o"))).ToList();
    }

    public async Task<ContactDto> UpdateKYCStatusAsync(string contactId, KYCUpdateDto dto, CancellationToken ct = default)
    {
        var entity = await _db.CrmContacts.SingleOrDefaultAsync(c => c.ContactId == contactId, ct)
            ?? throw new KeyNotFoundException($"Contact {contactId} not found");

        entity.KycStatus = dto.KycStatus;
        if (dto.KycStatus == "VERIFIED") entity.KycVerifiedAtUtc = DateTime.UtcNow;
        if (dto.RiskRating != null) entity.RiskRating = dto.RiskRating;
        if (dto.PepStatus != null) entity.PepStatus = dto.PepStatus;
        if (dto.SanctionsStatus != null) entity.SanctionsStatus = dto.SanctionsStatus;
        entity.UpdatedAtUtc = DateTime.UtcNow;
        entity.LickSignature = LickSign(JsonSerializer.Serialize(new { entity.ContactId, entity.KycStatus, UpdatedAt = entity.UpdatedAtUtc.Value.ToString("o") }));

        Audit("CONTACT", contactId, "KYC_UPDATE", dto.Reviewer, entity.TenantId);
        await _db.SaveChangesAsync(ct);
        return MapToDto(entity);
    }

    public async Task<ScreeningResultDto> RunSanctionsScreeningAsync(string contactId, CancellationToken ct = default)
    {
        var entity = await _db.CrmContacts.SingleOrDefaultAsync(c => c.ContactId == contactId, ct)
            ?? throw new KeyNotFoundException($"Contact {contactId} not found");

        var highRiskCountries = new HashSet<string> { "IR", "KP", "SY", "CU", "VE", "MM", "AF", "IQ", "LY", "SO", "SS", "YE" };
        var riskScore = highRiskCountries.Contains(entity.Country.ToUpperInvariant()) ? 75.0 : 0.0;
        var status = riskScore >= 75 ? "ELEVATED_RISK" : "CLEAR";

        entity.SanctionsStatus = status;
        entity.RiskRating = riskScore >= 75 ? "HIGH" : riskScore >= 50 ? "MEDIUM" : "LOW";
        entity.UpdatedAtUtc = DateTime.UtcNow;

        Audit("CONTACT", contactId, "SANCTIONS_SCREENING", "system", entity.TenantId);
        await _db.SaveChangesAsync(ct);
        return new ScreeningResultDto(contactId, entity.FullName, entity.Country, status, riskScore, DateTime.UtcNow.ToString("o"), false, false, "");
    }

    public async Task<InteractionDto> AddInteractionAsync(string contactId, AddInteractionDto dto, CancellationToken ct = default)
    {
        var exists = await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct);
        if (!exists)
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var now = DateTime.UtcNow;
        var entity = new CrmInteractionEntity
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
            CreatedAtUtc = now
        };

        await using var tx = await _db.Database.BeginTransactionAsync(ct);
        _db.CrmInteractions.Add(entity);
        await _db.Database.ExecuteSqlInterpolatedAsync(
            $"UPDATE \"CrmContacts\" SET \"InteractionCount\" = \"InteractionCount\" + 1, \"LastInteractionAtUtc\" = {now} WHERE \"ContactId\" = {contactId}", ct);
        await _db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        return new InteractionDto(entity.InteractionId, entity.ContactId, entity.InteractionType, entity.Subject, entity.Description, entity.PerformedBy, now.ToString("o"));
    }

    public async Task<List<InteractionDto>> GetInteractionsAsync(string contactId, string? interactionType = null, int limit = 50, CancellationToken ct = default)
    {
        if (!await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var interactions = _db.CrmInteractions.AsNoTracking().Where(i => i.ContactId == contactId);
        if (!string.IsNullOrWhiteSpace(interactionType))
            interactions = interactions.Where(i => i.InteractionType == interactionType);

        var page = await interactions
            .OrderByDescending(i => i.CreatedAtUtc)
            .Take(limit)
            .ToListAsync(ct);
        return page.Select(i => new InteractionDto(i.InteractionId, i.ContactId, i.InteractionType, i.Subject, i.Description, i.PerformedBy, i.CreatedAtUtc.ToString("o"))).ToList();
    }

    public async Task<NoteDto> AddNoteAsync(string contactId, AddNoteDto dto, CancellationToken ct = default)
    {
        if (!await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var now = DateTime.UtcNow;
        var entity = new CrmNoteEntity
        {
            NoteId = GenerateId("NOTE"),
            ContactId = contactId,
            Title = dto.Title,
            Body = dto.Body,
            Author = dto.Author,
            Pinned = dto.Pinned,
            CreatedAtUtc = now
        };
        _db.CrmNotes.Add(entity);
        await _db.SaveChangesAsync(ct);
        return new NoteDto(entity.NoteId, entity.ContactId, entity.Title, entity.Body, entity.Author, entity.Pinned, now.ToString("o"));
    }

    public async Task<List<NoteDto>> GetNotesAsync(string contactId, CancellationToken ct = default)
    {
        if (!await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var notes = await _db.CrmNotes.AsNoTracking()
            .Where(n => n.ContactId == contactId)
            .OrderByDescending(n => n.Pinned)
            .ThenByDescending(n => n.CreatedAtUtc)
            .ToListAsync(ct);
        return notes.Select(n => new NoteDto(n.NoteId, n.ContactId, n.Title, n.Body, n.Author, n.Pinned, n.CreatedAtUtc.ToString("o"))).ToList();
    }

    public async Task<RelationshipDto> AddRelationshipAsync(AddRelationshipDto dto, CancellationToken ct = default)
    {
        var tenants = await _db.CrmContacts.AsNoTracking()
            .Where(c => c.ContactId == dto.SourceContactId || c.ContactId == dto.TargetContactId)
            .Select(c => new { c.ContactId, c.TenantId })
            .ToListAsync(ct);
        var sourceTenant = tenants.FirstOrDefault(t => t.ContactId == dto.SourceContactId)?.TenantId
            ?? throw new KeyNotFoundException($"Contact {dto.SourceContactId} not found");
        if (!tenants.Any(t => t.ContactId == dto.TargetContactId))
            throw new KeyNotFoundException($"Contact {dto.TargetContactId} not found");

        var entity = new CrmRelationshipEntity
        {
            RelationshipId = GenerateId("REL"),
            SourceContactId = dto.SourceContactId,
            TargetContactId = dto.TargetContactId,
            RelationshipType = dto.RelationshipType,
            Description = dto.Description,
            EffectiveFrom = dto.EffectiveFrom,
            EffectiveTo = dto.EffectiveTo,
            CreatedAtUtc = DateTime.UtcNow
        };
        _db.CrmRelationships.Add(entity);
        Audit("RELATIONSHIP", entity.RelationshipId, "CREATE", "system", sourceTenant);
        await _db.SaveChangesAsync(ct);
        return new RelationshipDto(entity.RelationshipId, entity.SourceContactId, entity.TargetContactId, entity.RelationshipType, entity.Description, entity.CreatedAtUtc.ToString("o"));
    }

    public async Task<List<RelationshipDto>> GetRelationshipsAsync(string contactId, string direction = "all", CancellationToken ct = default)
    {
        if (!await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var rels = await _db.CrmRelationships.AsNoTracking()
            .Where(r =>
                ((direction == "all" || direction == "outgoing") && r.SourceContactId == contactId) ||
                ((direction == "all" || direction == "incoming") && r.TargetContactId == contactId))
            .ToListAsync(ct);
        return rels.Select(r => new RelationshipDto(r.RelationshipId, r.SourceContactId, r.TargetContactId, r.RelationshipType, r.Description, r.CreatedAtUtc.ToString("o"))).ToList();
    }

    public async Task<PaymentRecordDto> RecordPaymentAsync(string contactId, RecordPaymentDto dto, CancellationToken ct = default)
    {
        if (!await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var now = DateTime.UtcNow;
        var amount = (decimal)dto.AmountZar;

        await using var tx = await _db.Database.BeginTransactionAsync(ct);
        _db.CrmInteractions.Add(new CrmInteractionEntity
        {
            InteractionId = GenerateId("INT"),
            ContactId = contactId,
            InteractionType = "PAYMENT",
            Subject = $"Payment: {dto.AmountZar:F2} ZAR ({dto.PaymentType})",
            Description = $"Kore ID: {dto.KoreId}, UETR: {dto.Uetr}",
            PerformedBy = "system",
            ReferenceId = dto.KoreId,
            ReferenceType = "PAYMENT",
            CreatedAtUtc = now
        });
        // Atomic cross-replica counter update — the DB-level equivalent of the
        // old in-process Interlocked.Increment.
        await _db.Database.ExecuteSqlInterpolatedAsync(
            $"UPDATE \"CrmContacts\" SET \"TotalPayments\" = \"TotalPayments\" + 1, \"TotalPaymentValueZar\" = \"TotalPaymentValueZar\" + {amount}, \"InteractionCount\" = \"InteractionCount\" + 1, \"LastInteractionAtUtc\" = {now}, \"UpdatedAtUtc\" = {now} WHERE \"ContactId\" = {contactId}", ct);
        await _db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        var totals = await _db.CrmContacts.AsNoTracking()
            .Where(c => c.ContactId == contactId)
            .Select(c => new { c.TotalPayments, c.TotalPaymentValueZar })
            .SingleAsync(ct);
        return new PaymentRecordDto(contactId, totals.TotalPayments, Math.Round((double)totals.TotalPaymentValueZar, 2));
    }

    public async Task<SettlementRecordDto> RecordSettlementAsync(string contactId, RecordSettlementDto dto, CancellationToken ct = default)
    {
        if (!await _db.CrmContacts.AnyAsync(c => c.ContactId == contactId, ct))
            throw new KeyNotFoundException($"Contact {contactId} not found");

        var now = DateTime.UtcNow;
        await using var tx = await _db.Database.BeginTransactionAsync(ct);
        _db.CrmInteractions.Add(new CrmInteractionEntity
        {
            InteractionId = GenerateId("INT"),
            ContactId = contactId,
            InteractionType = "SETTLEMENT",
            Subject = $"Settlement: {dto.AmountZar:F2} ZAR ({dto.SettlementType})",
            Description = $"Settlement ID: {dto.SettlementId}",
            PerformedBy = "system",
            ReferenceId = dto.SettlementId,
            ReferenceType = "SETTLEMENT",
            CreatedAtUtc = now
        });
        await _db.Database.ExecuteSqlInterpolatedAsync(
            $"UPDATE \"CrmContacts\" SET \"TotalSettlements\" = \"TotalSettlements\" + 1, \"InteractionCount\" = \"InteractionCount\" + 1, \"LastInteractionAtUtc\" = {now}, \"UpdatedAtUtc\" = {now} WHERE \"ContactId\" = {contactId}", ct);
        await _db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        var total = await _db.CrmContacts.AsNoTracking()
            .Where(c => c.ContactId == contactId)
            .Select(c => c.TotalSettlements)
            .SingleAsync(ct);
        return new SettlementRecordDto(contactId, total);
    }

    public async Task<Contact360Dto> GetContact360Async(string contactId, CancellationToken ct = default)
    {
        var entity = await _db.CrmContacts.AsNoTracking()
            .SingleOrDefaultAsync(c => c.ContactId == contactId, ct)
            ?? throw new KeyNotFoundException($"Contact {contactId} not found");

        var linkRows = await _db.CrmBeneficiaryLinks.AsNoTracking()
            .Where(l => l.ContactId == contactId).ToListAsync(ct);
        var beneficiaries = linkRows
            .Select(l => new BeneficiaryLinkDto(l.LinkId, l.ContactId, l.BeneficiaryId, l.IsPrimary, l.LinkedAtUtc.ToString("o")))
            .ToList();
        var intRows = await _db.CrmInteractions.AsNoTracking()
            .Where(i => i.ContactId == contactId)
            .OrderByDescending(i => i.CreatedAtUtc)
            .Take(100).ToListAsync(ct);
        var interactions = intRows
            .Select(i => new InteractionDto(i.InteractionId, i.ContactId, i.InteractionType, i.Subject, i.Description, i.PerformedBy, i.CreatedAtUtc.ToString("o")))
            .ToList();
        var noteRows = await _db.CrmNotes.AsNoTracking()
            .Where(n => n.ContactId == contactId).ToListAsync(ct);
        var notes = noteRows
            .Select(n => new NoteDto(n.NoteId, n.ContactId, n.Title, n.Body, n.Author, n.Pinned, n.CreatedAtUtc.ToString("o")))
            .ToList();
        var relRows = await _db.CrmRelationships.AsNoTracking()
            .Where(r => r.SourceContactId == contactId || r.TargetContactId == contactId).ToListAsync(ct);
        var relationships = relRows
            .Select(r => new RelationshipDto(r.RelationshipId, r.SourceContactId, r.TargetContactId, r.RelationshipType, r.Description, r.CreatedAtUtc.ToString("o")))
            .ToList();

        return new Contact360Dto(MapToDto(entity), beneficiaries, interactions, notes, relationships, "");
    }

    public async Task<DashboardDto> GetDashboardAsync(CancellationToken ct = default)
    {
        var totalContacts = await _db.CrmContacts.CountAsync(ct);
        var activeContacts = await _db.CrmContacts.CountAsync(c => c.Status == "ACTIVE", ct);
        var beneficiaryLinks = await _db.CrmBeneficiaryLinks.CountAsync(ct);
        var interactions = await _db.CrmInteractions.CountAsync(ct);
        var notes = await _db.CrmNotes.CountAsync(ct);
        var relationships = await _db.CrmRelationships.CountAsync(ct);
        var auditEntries = await _db.CrmAuditEntries.CountAsync(ct);

        var byType = await _db.CrmContacts.GroupBy(c => c.ContactType)
            .Select(g => new { g.Key, Count = g.Count() }).ToListAsync(ct);
        var byKyc = await _db.CrmContacts.GroupBy(c => c.KycStatus)
            .Select(g => new { g.Key, Count = g.Count() }).ToListAsync(ct);
        var byRisk = await _db.CrmContacts.GroupBy(c => c.RiskRating)
            .Select(g => new { g.Key, Count = g.Count() }).ToListAsync(ct);
        var totalPaymentValue = await _db.CrmContacts
            .SumAsync(c => c.TotalPaymentValueZar, ct);

        return new DashboardDto(
            totalContacts,
            activeContacts,
            beneficiaryLinks,
            interactions,
            notes,
            relationships,
            auditEntries,
            JsonSerializer.Serialize(new
            {
                by_type = byType.ToDictionary(g => g.Key, g => g.Count),
                by_kyc = byKyc.ToDictionary(g => g.Key, g => g.Count),
                by_risk = byRisk.ToDictionary(g => g.Key, g => g.Count),
                total_payment_value_zar = Math.Round((double)totalPaymentValue, 2)
            })
        );
    }

    public async Task<CrmDlqEntryDto> DeadLetterAsync(CreateCrmDlqEntryDto dto, CancellationToken ct = default)
    {
        var entity = new CrmDlqEntryEntity
        {
            DlqId = GenerateId("DLQ"),
            Source = dto.Source,
            EventType = dto.EventType,
            ErrorMessage = dto.ErrorMessage,
            PayloadJson = dto.PayloadJson,
            ContactId = dto.ContactId,
            RelatedEntityId = dto.RelatedEntityId,
            Status = "ACTIVE",
            CreatedAtUtc = DateTime.UtcNow
        };
        _db.CrmDlqEntries.Add(entity);
        Audit("DLQ", entity.DlqId, "DEAD_LETTER", dto.Source, "");
        await _db.SaveChangesAsync(ct);
        return MapDlq(entity);
    }

    public async Task<List<CrmDlqEntryDto>> GetDlqEntriesAsync(string? status = null, int limit = 100, CancellationToken ct = default)
    {
        var q = _db.CrmDlqEntries.AsNoTracking().AsQueryable();
        if (!string.IsNullOrWhiteSpace(status))
            q = q.Where(e => e.Status == status);
        var rows = await q.OrderByDescending(e => e.CreatedAtUtc).Take(limit).ToListAsync(ct);
        return rows.Select(MapDlq).ToList();
    }

    public async Task<CrmDlqStatsDto> GetDlqStatsAsync(CancellationToken ct = default)
    {
        var total = await _db.CrmDlqEntries.CountAsync(ct);
        var active = await _db.CrmDlqEntries.CountAsync(e => e.Status == "ACTIVE", ct);
        var replayed = await _db.CrmDlqEntries.CountAsync(e => e.Status == "REPLAYED", ct);
        var purged = await _db.CrmDlqEntries.CountAsync(e => e.Status == "PURGED", ct);
        return new CrmDlqStatsDto(total, active, replayed, purged);
    }

    public async Task<CrmApprovalDto> RequestApprovalAsync(string contactId, CreateCrmApprovalDto dto, CancellationToken ct = default)
    {
        var tenant = await _db.CrmContacts.Where(c => c.ContactId == contactId)
            .Select(c => c.TenantId).SingleOrDefaultAsync(ct)
            ?? throw new KeyNotFoundException($"Contact {contactId} not found");

        var entity = new CrmApprovalEntity
        {
            ApprovalId = GenerateId("APPR"),
            ContactId = contactId,
            ApprovalType = dto.ApprovalType,
            Title = dto.Title,
            Description = dto.Description,
            Status = "PENDING",
            Amount = (decimal)dto.Amount,
            Currency = dto.Currency ?? "ZAR",
            RequestedBy = dto.RequestedBy ?? "system",
            RequiredApprovals = dto.RequiredApprovals > 0 ? dto.RequiredApprovals : 1,
            EligibleApprovers = dto.EligibleApprovers ?? new List<string>(),
            RelatedEntityId = dto.RelatedEntityId,
            RelatedEntityType = dto.RelatedEntityType,
            CreatedAtUtc = DateTime.UtcNow,
            ExpiresAt = dto.ExpiresAt ?? ""
        };
        _db.CrmApprovals.Add(entity);
        Audit("APPROVAL", entity.ApprovalId, "REQUEST", dto.RequestedBy ?? "system", tenant);
        await _db.SaveChangesAsync(ct);
        return MapApproval(entity);
    }

    public async Task<CrmApprovalDto?> GetApprovalAsync(string approvalId, CancellationToken ct = default)
    {
        var entity = await _db.CrmApprovals.AsNoTracking()
            .SingleOrDefaultAsync(a => a.ApprovalId == approvalId, ct);
        return entity is null ? null : MapApproval(entity);
    }

    public async Task<List<CrmApprovalDto>> GetApprovalQueueAsync(string? status = null, string? contactId = null, int limit = 100, CancellationToken ct = default)
    {
        var q = _db.CrmApprovals.AsNoTracking().AsQueryable();
        if (!string.IsNullOrWhiteSpace(status))
            q = q.Where(a => a.Status == status);
        if (!string.IsNullOrWhiteSpace(contactId))
            q = q.Where(a => a.ContactId == contactId);
        var rows = await q.OrderByDescending(a => a.CreatedAtUtc).Take(limit).ToListAsync(ct);
        return rows.Select(MapApproval).ToList();
    }

    public async Task<CrmApprovalDto> DecideApprovalAsync(string approvalId, string approver, string decision, string? note = null, CancellationToken ct = default)
    {
        var entity = await _db.CrmApprovals.SingleOrDefaultAsync(a => a.ApprovalId == approvalId, ct)
            ?? throw new KeyNotFoundException($"Approval {approvalId} not found");
        if (entity.Status != "PENDING")
            throw new InvalidOperationException($"Approval {approvalId} is already {entity.Status}");
        if (entity.EligibleApprovers.Count > 0
            && !entity.EligibleApprovers.Contains(approver, StringComparer.OrdinalIgnoreCase))
            throw new InvalidOperationException($"Approver {approver} is not eligible for {approvalId}");
        if (entity.Approvers.Contains(approver, StringComparer.OrdinalIgnoreCase))
            throw new InvalidOperationException($"Approver {approver} has already decided on {approvalId}");

        var now = DateTime.UtcNow;
        if (string.Equals(decision, "REJECT", StringComparison.OrdinalIgnoreCase))
        {
            entity.Approvers.Add(approver);
            entity.Status = "REJECTED";
            entity.ResolvedAtUtc = now;
            entity.ResolutionNote = note ?? "";
        }
        else if (string.Equals(decision, "APPROVE", StringComparison.OrdinalIgnoreCase))
        {
            entity.Approvers.Add(approver);
            if (entity.Approvers.Count >= entity.RequiredApprovals)
            {
                entity.Status = "APPROVED";
                entity.ResolvedAtUtc = now;
                entity.ResolutionNote = note ?? "";
            }
        }
        else
        {
            throw new ArgumentException($"Decision must be APPROVE or REJECT, got {decision}");
        }

        Audit("APPROVAL", approvalId, $"DECIDE:{entity.Status}", approver, "");
        await _db.SaveChangesAsync(ct);
        return MapApproval(entity);
    }

    private static CrmDlqEntryDto MapDlq(CrmDlqEntryEntity e) => new(
        e.DlqId, e.Source, e.EventType, e.ErrorMessage, e.PayloadJson,
        e.ContactId, e.RelatedEntityId, e.Status,
        e.CreatedAtUtc.ToString("o"), e.ResolvedAtUtc?.ToString("o"), e.ReplayNote);

    private static CrmApprovalDto MapApproval(CrmApprovalEntity e) => new(
        e.ApprovalId, e.ContactId, e.ApprovalType, e.Title, e.Description,
        e.Status, (double)e.Amount, e.Currency, e.RequestedBy, e.RequiredApprovals,
        e.Approvers.Count, e.Approvers.ToList(), e.RelatedEntityId, e.RelatedEntityType,
        e.CreatedAtUtc.ToString("o"),
        string.IsNullOrEmpty(e.ExpiresAt) ? null : e.ExpiresAt,
        e.ResolvedAtUtc?.ToString("o"), e.ResolutionNote);

    private static ContactDto MapToDto(CrmContactEntity e) => new(
        e.ContactId, e.ContactType, e.Status, e.FullName, e.OrganizationName,
        e.Email, e.Phone, e.Country, e.PrimaryBic, e.PrimaryAccount,
        e.KycStatus, e.RiskRating, e.SanctionsStatus, e.TenantId,
        e.TotalPayments, Math.Round((double)e.TotalPaymentValueZar, 2), e.TotalSettlements,
        e.CreatedAtUtc.ToString("o"), e.LickSignature, ""
    );
}
