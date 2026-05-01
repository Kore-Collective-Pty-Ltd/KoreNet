using System.Text.Json;
using Grpc.Core;
using KoreCRM.Module.Protos;

namespace KoreCRM.Module.Services;

public class KoreCRMGrpcService : Protos.KoreCRMService.KoreCRMServiceBase
{
    private readonly IKoreCRMService _crm;
    private readonly ILogger<KoreCRMGrpcService> _logger;

    public KoreCRMGrpcService(IKoreCRMService crm, ILogger<KoreCRMGrpcService> logger)
    {
        _crm = crm;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _crm.GetHealthAsync();
        return new HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("o")
        };
    }

    public override async Task<ContactResponse> CreateContact(Protos.CreateContactRequest request, ServerCallContext context)
    {
        var dto = new CreateContactDto(
            request.ContactType, request.Title, request.FirstName, request.LastName,
            request.FullName, request.OrganizationName, request.RegistrationNumber,
            request.TaxId, request.Email, request.Phone, request.Mobile, request.Website,
            request.AddressLine1, request.AddressLine2, request.City, request.StateProvince,
            request.PostalCode, request.Country, request.PrimaryBic, request.PrimaryAccount,
            request.PrimaryBankName, request.PrimaryBranchCode, request.PrimaryCurrency,
            request.Segment, request.Tier, request.Tags.ToList(), request.TenantId,
            request.AssignedTo, request.SourceOfFunds, request.SourceOfWealth, request.CreatedBy
        );
        var result = await _crm.CreateContactAsync(dto, context.CancellationToken);
        return MapContactResponse(result);
    }

    public override async Task<ContactResponse> GetContact(Protos.GetContactRequest request, ServerCallContext context)
    {
        var result = await _crm.GetContactAsync(request.ContactId, context.CancellationToken);
        if (result == null)
            throw new RpcException(new Status(StatusCode.NotFound, $"Contact {request.ContactId} not found"));
        return MapContactResponse(result);
    }

    public override async Task<ContactResponse> UpdateContact(Protos.UpdateContactRequest request, ServerCallContext context)
    {
        var dto = new UpdateContactDto(
            NullIfEmpty(request.FirstName), NullIfEmpty(request.LastName),
            NullIfEmpty(request.FullName), NullIfEmpty(request.Email),
            NullIfEmpty(request.Phone), NullIfEmpty(request.Mobile),
            NullIfEmpty(request.Country), NullIfEmpty(request.PrimaryBic),
            NullIfEmpty(request.PrimaryAccount), NullIfEmpty(request.Status),
            NullIfEmpty(request.Segment), NullIfEmpty(request.Tier),
            NullIfEmpty(request.AssignedTo), NullIfEmpty(request.UpdatedBy)
        );
        var result = await _crm.UpdateContactAsync(request.ContactId, dto, context.CancellationToken);
        return MapContactResponse(result);
    }

    public override async Task<ContactResponse> DeleteContact(Protos.DeleteContactRequest request, ServerCallContext context)
    {
        var result = await _crm.DeleteContactAsync(request.ContactId, request.Permanent, context.CancellationToken);
        return MapContactResponse(result);
    }

    public override async Task<SearchContactsResponse> SearchContacts(Protos.SearchContactsRequest request, ServerCallContext context)
    {
        var dto = new SearchContactsDto(
            NullIfEmpty(request.Name), NullIfEmpty(request.Email),
            NullIfEmpty(request.Country), NullIfEmpty(request.ContactType),
            NullIfEmpty(request.Status), NullIfEmpty(request.KycStatus),
            NullIfEmpty(request.RiskRating), NullIfEmpty(request.TenantId),
            NullIfEmpty(request.Bic), NullIfEmpty(request.Segment),
            NullIfEmpty(request.Tag),
            request.Limit > 0 ? request.Limit : 100,
            request.Offset
        );
        var results = await _crm.SearchContactsAsync(dto, context.CancellationToken);
        var response = new SearchContactsResponse { Total = results.Count };
        response.Contacts.AddRange(results.Select(MapContactResponse));
        return response;
    }

    public override async Task<BeneficiaryLinkResponse> LinkBeneficiary(Protos.LinkBeneficiaryRequest request, ServerCallContext context)
    {
        var result = await _crm.LinkBeneficiaryAsync(request.ContactId, request.BeneficiaryId, request.IsPrimary, context.CancellationToken);
        return new BeneficiaryLinkResponse
        {
            LinkId = result.LinkId,
            ContactId = result.ContactId,
            BeneficiaryId = result.BeneficiaryId,
            IsPrimary = result.IsPrimary,
            LinkedAt = result.LinkedAt
        };
    }

    public override async Task<OperationResponse> UnlinkBeneficiary(Protos.UnlinkBeneficiaryRequest request, ServerCallContext context)
    {
        await _crm.UnlinkBeneficiaryAsync(request.ContactId, request.BeneficiaryId, context.CancellationToken);
        return new OperationResponse { Success = true, Message = "Beneficiary unlinked" };
    }

    public override async Task<BeneficiaryListResponse> GetContactBeneficiaries(Protos.GetContactRequest request, ServerCallContext context)
    {
        var results = await _crm.GetContactBeneficiariesAsync(request.ContactId, context.CancellationToken);
        var response = new BeneficiaryListResponse();
        response.Beneficiaries.AddRange(results.Select(l => new BeneficiaryLinkResponse
        {
            LinkId = l.LinkId,
            ContactId = l.ContactId,
            BeneficiaryId = l.BeneficiaryId,
            IsPrimary = l.IsPrimary,
            LinkedAt = l.LinkedAt
        }));
        return response;
    }

    public override async Task<ContactResponse> UpdateKYCStatus(Protos.UpdateKYCRequest request, ServerCallContext context)
    {
        var dto = new KYCUpdateDto(request.KycStatus, request.Reviewer, request.ExpiryAt,
            NullIfEmpty(request.RiskRating), NullIfEmpty(request.PepStatus), NullIfEmpty(request.SanctionsStatus));
        var result = await _crm.UpdateKYCStatusAsync(request.ContactId, dto, context.CancellationToken);
        return MapContactResponse(result);
    }

    public override async Task<ScreeningResponse> RunSanctionsScreening(Protos.GetContactRequest request, ServerCallContext context)
    {
        var result = await _crm.RunSanctionsScreeningAsync(request.ContactId, context.CancellationToken);
        return new ScreeningResponse
        {
            ContactId = result.ContactId,
            FullName = result.FullName,
            Country = result.Country,
            OverallStatus = result.OverallStatus,
            RiskScore = result.RiskScore,
            ScreenedAt = result.ScreenedAt,
            PepHit = result.PepHit,
            SanctionsHit = result.SanctionsHit,
            JsonData = result.JsonData
        };
    }

    public override async Task<InteractionResponse> AddInteraction(Protos.AddInteractionRequest request, ServerCallContext context)
    {
        var dto = new AddInteractionDto(request.InteractionType, request.Subject, request.Description,
            request.Outcome, request.PerformedBy, request.ReferenceId, request.ReferenceType);
        var result = await _crm.AddInteractionAsync(request.ContactId, dto, context.CancellationToken);
        return new InteractionResponse
        {
            InteractionId = result.InteractionId,
            ContactId = result.ContactId,
            InteractionType = result.InteractionType,
            Subject = result.Subject,
            Description = result.Description,
            PerformedBy = result.PerformedBy,
            CreatedAt = result.CreatedAt
        };
    }

    public override async Task<InteractionListResponse> GetInteractions(Protos.GetInteractionsRequest request, ServerCallContext context)
    {
        var results = await _crm.GetInteractionsAsync(request.ContactId, NullIfEmpty(request.InteractionType), request.Limit > 0 ? request.Limit : 50, context.CancellationToken);
        var response = new InteractionListResponse();
        response.Interactions.AddRange(results.Select(i => new InteractionResponse
        {
            InteractionId = i.InteractionId, ContactId = i.ContactId, InteractionType = i.InteractionType,
            Subject = i.Subject, Description = i.Description, PerformedBy = i.PerformedBy, CreatedAt = i.CreatedAt
        }));
        return response;
    }

    public override async Task<NoteResponse> AddNote(Protos.AddNoteRequest request, ServerCallContext context)
    {
        var dto = new AddNoteDto(request.Title, request.Body, request.Author, request.Pinned);
        var result = await _crm.AddNoteAsync(request.ContactId, dto, context.CancellationToken);
        return new NoteResponse
        {
            NoteId = result.NoteId, ContactId = result.ContactId, Title = result.Title,
            Body = result.Body, Author = result.Author, Pinned = result.Pinned, CreatedAt = result.CreatedAt
        };
    }

    public override async Task<NoteListResponse> GetNotes(Protos.GetContactRequest request, ServerCallContext context)
    {
        var results = await _crm.GetNotesAsync(request.ContactId, context.CancellationToken);
        var response = new NoteListResponse();
        response.Notes.AddRange(results.Select(n => new NoteResponse
        {
            NoteId = n.NoteId, ContactId = n.ContactId, Title = n.Title,
            Body = n.Body, Author = n.Author, Pinned = n.Pinned, CreatedAt = n.CreatedAt
        }));
        return response;
    }

    public override async Task<RelationshipResponse> AddRelationship(Protos.AddRelationshipRequest request, ServerCallContext context)
    {
        var dto = new AddRelationshipDto(request.SourceContactId, request.TargetContactId, request.RelationshipType, request.Description, request.EffectiveFrom, request.EffectiveTo);
        var result = await _crm.AddRelationshipAsync(dto, context.CancellationToken);
        return new RelationshipResponse
        {
            RelationshipId = result.RelationshipId, SourceContactId = result.SourceContactId,
            TargetContactId = result.TargetContactId, RelationshipType = result.RelationshipType,
            Description = result.Description, CreatedAt = result.CreatedAt
        };
    }

    public override async Task<RelationshipListResponse> GetRelationships(Protos.GetRelationshipsRequest request, ServerCallContext context)
    {
        var results = await _crm.GetRelationshipsAsync(request.ContactId, string.IsNullOrEmpty(request.Direction) ? "all" : request.Direction, context.CancellationToken);
        var response = new RelationshipListResponse();
        response.Relationships.AddRange(results.Select(r => new RelationshipResponse
        {
            RelationshipId = r.RelationshipId, SourceContactId = r.SourceContactId,
            TargetContactId = r.TargetContactId, RelationshipType = r.RelationshipType,
            Description = r.Description, CreatedAt = r.CreatedAt
        }));
        return response;
    }

    public override async Task<PaymentRecordResponse> RecordPayment(Protos.RecordPaymentRequest request, ServerCallContext context)
    {
        var dto = new RecordPaymentDto(request.AmountZar, request.KoreId, request.Uetr, request.PaymentType, request.BeneficiaryId);
        var result = await _crm.RecordPaymentAsync(request.ContactId, dto, context.CancellationToken);
        return new PaymentRecordResponse { ContactId = result.ContactId, TotalPayments = result.TotalPayments, TotalPaymentValueZar = result.TotalPaymentValueZar };
    }

    public override async Task<SettlementRecordResponse> RecordSettlement(Protos.RecordSettlementRequest request, ServerCallContext context)
    {
        var dto = new RecordSettlementDto(request.SettlementId, request.AmountZar, request.SettlementType);
        var result = await _crm.RecordSettlementAsync(request.ContactId, dto, context.CancellationToken);
        return new SettlementRecordResponse { ContactId = result.ContactId, TotalSettlements = result.TotalSettlements };
    }

    public override async Task<Contact360Response> GetContact360(Protos.GetContactRequest request, ServerCallContext context)
    {
        var result = await _crm.GetContact360Async(request.ContactId, context.CancellationToken);
        var response = new Contact360Response
        {
            Contact = MapContactResponse(result.Contact),
            JsonData = result.JsonData
        };
        response.Beneficiaries.AddRange(result.Beneficiaries.Select(l => new BeneficiaryLinkResponse
        {
            LinkId = l.LinkId, ContactId = l.ContactId, BeneficiaryId = l.BeneficiaryId, IsPrimary = l.IsPrimary, LinkedAt = l.LinkedAt
        }));
        response.Interactions.AddRange(result.Interactions.Select(i => new InteractionResponse
        {
            InteractionId = i.InteractionId, ContactId = i.ContactId, InteractionType = i.InteractionType,
            Subject = i.Subject, Description = i.Description, PerformedBy = i.PerformedBy, CreatedAt = i.CreatedAt
        }));
        response.Notes.AddRange(result.Notes.Select(n => new NoteResponse
        {
            NoteId = n.NoteId, ContactId = n.ContactId, Title = n.Title,
            Body = n.Body, Author = n.Author, Pinned = n.Pinned, CreatedAt = n.CreatedAt
        }));
        response.Relationships.AddRange(result.Relationships.Select(r => new RelationshipResponse
        {
            RelationshipId = r.RelationshipId, SourceContactId = r.SourceContactId,
            TargetContactId = r.TargetContactId, RelationshipType = r.RelationshipType,
            Description = r.Description, CreatedAt = r.CreatedAt
        }));
        return response;
    }

    public override async Task<DashboardResponse> GetDashboard(HealthRequest request, ServerCallContext context)
    {
        var result = await _crm.GetDashboardAsync(context.CancellationToken);
        return new DashboardResponse
        {
            TotalContacts = result.TotalContacts,
            ActiveContacts = result.ActiveContacts,
            TotalBeneficiaryLinks = result.TotalBeneficiaryLinks,
            TotalInteractions = result.TotalInteractions,
            TotalNotes = result.TotalNotes,
            TotalRelationships = result.TotalRelationships,
            AuditEntries = result.AuditEntries,
            JsonData = result.JsonData
        };
    }

    private static ContactResponse MapContactResponse(ContactDto dto) => new()
    {
        ContactId = dto.ContactId,
        ContactType = dto.ContactType,
        Status = dto.Status,
        FullName = dto.FullName,
        OrganizationName = dto.OrganizationName,
        Email = dto.Email,
        Phone = dto.Phone,
        Country = dto.Country,
        PrimaryBic = dto.PrimaryBic,
        PrimaryAccount = dto.PrimaryAccount,
        KycStatus = dto.KycStatus,
        RiskRating = dto.RiskRating,
        SanctionsStatus = dto.SanctionsStatus,
        TenantId = dto.TenantId,
        TotalPayments = dto.TotalPayments,
        TotalPaymentValueZar = dto.TotalPaymentValueZar,
        TotalSettlements = dto.TotalSettlements,
        CreatedAt = dto.CreatedAt,
        LickSignature = dto.LickSignature,
        JsonData = dto.JsonData
    };

    private static string? NullIfEmpty(string? s) => string.IsNullOrWhiteSpace(s) ? null : s;
}
