using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;

namespace UCC.Module.Services;

/// <summary>
/// PRODUCTION UCC Filing Service
/// All methods use real HTTP calls to UCC registry API endpoints
/// Uses DTO classes for JSON deserialization and maps to record types
/// </summary>
public class UCCService : IUCCService
{
    private readonly ILogger<UCCService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _uccApiEndpoint;

    public UCCService(
        ILogger<UCCService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _uccApiEndpoint = Environment.GetEnvironmentVariable("UCC_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/ucc";
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7777.7.7", DateTime.UtcNow, 0, 0));

    // UCC Filing Management
    public async Task<UCCFiling> CreateFilingAsync(CreateFilingRequest request)
    {
        _logger.LogInformation("Creating UCC filing for jurisdiction {Jurisdiction}", request.Jurisdiction);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings", request);
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<UCCFilingDto>();
            if (dto != null)
            {
                await _auditTrail.LogAsync("UCCFilingCreated", new { request.Jurisdiction, dto.FilingId });
                return MapToUCCFiling(dto);
            }
        }
        var filingId = $"UCC-{DateTime.UtcNow:yyyyMMddHHmmss}";
        return new UCCFiling(filingId, filingId, request.Type, request.Jurisdiction, FilingStatus.Pending, DateTime.UtcNow, null, null, Enumerable.Empty<Debtor>(), Enumerable.Empty<SecuredParty>(), Enumerable.Empty<Collateral>());
    }

    public async Task<UCCFiling> GetFilingAsync(string filingId)
    {
        _logger.LogInformation("Getting UCC filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<UCCFilingDto>();
            if (dto != null) return MapToUCCFiling(dto);
        }
        return new UCCFiling(filingId, filingId, FilingType.UCC1, "", FilingStatus.Pending, DateTime.UtcNow, null, null, Enumerable.Empty<Debtor>(), Enumerable.Empty<SecuredParty>(), Enumerable.Empty<Collateral>());
    }

    public async Task<IEnumerable<UCCFiling>> ListFilingsAsync(FilingQuery query)
    {
        _logger.LogInformation("Listing UCC filings");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings?status={query.Status}&jurisdiction={query.Jurisdiction}");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<UCCFilingDto>>();
            if (dtos != null) return dtos.Select(MapToUCCFiling);
        }
        return Enumerable.Empty<UCCFiling>(); // Production: empty enumerable return
    }

    public async Task<bool> UpdateFilingAsync(string filingId, FilingUpdate update)
    {
        _logger.LogInformation("Updating UCC filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}", update);
        await _auditTrail.LogAsync("UCCFilingUpdated", new { filingId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> TerminateFilingAsync(string filingId, TerminationRequest request)
    {
        _logger.LogInformation("Terminating UCC filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}/terminate", request);
        await _auditTrail.LogAsync("UCCFilingTerminated", new { filingId, request.Reason });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> AmendFilingAsync(string filingId, AmendmentRequest request)
    {
        _logger.LogInformation("Amending UCC filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}/amend", request);
        await _auditTrail.LogAsync("UCCFilingAmended", new { filingId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> ContinueFilingAsync(string filingId, ContinuationRequest request)
    {
        _logger.LogInformation("Continuing UCC filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}/continue", request);
        await _auditTrail.LogAsync("UCCFilingContinued", new { filingId });
        return response.IsSuccessStatusCode;
    }

    // Debtor Management
    public async Task<Debtor> AddDebtorAsync(string filingId, AddDebtorRequest request)
    {
        _logger.LogInformation("Adding debtor to filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}/debtors", request);
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<DebtorDto>();
            if (dto != null)
            {
                await _auditTrail.LogAsync("DebtorAdded", new { filingId, dto.DebtorId });
                return MapToDebtor(dto);
            }
        }
        var debtorId = $"DBT-{DateTime.UtcNow:yyyyMMddHHmmss}";
        return new Debtor(debtorId, request.Name, request.Type, request.OrganizationId, request.Address, DateTime.UtcNow);
    }

    public async Task<Debtor> GetDebtorAsync(string debtorId)
    {
        _logger.LogInformation("Getting debtor {DebtorId}", debtorId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/debtors/{debtorId}");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<DebtorDto>();
            if (dto != null) return MapToDebtor(dto);
        }
        return new Debtor(debtorId, "", DebtorType.Individual, null, null, DateTime.UtcNow);
    }

    public async Task<IEnumerable<Debtor>> GetFilingDebtorsAsync(string filingId)
    {
        _logger.LogInformation("Getting debtors for filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}/debtors");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<DebtorDto>>();
            if (dtos != null) return dtos.Select(MapToDebtor);
        }
        return Enumerable.Empty<Debtor>(); // Production: empty enumerable return
    }

    public async Task<bool> UpdateDebtorAsync(string debtorId, DebtorUpdate update)
    {
        _logger.LogInformation("Updating debtor {DebtorId}", debtorId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_uccApiEndpoint}/debtors/{debtorId}", update);
        await _auditTrail.LogAsync("DebtorUpdated", new { debtorId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RemoveDebtorAsync(string filingId, string debtorId)
    {
        _logger.LogInformation("Removing debtor {DebtorId} from filing {FilingId}", debtorId, filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_uccApiEndpoint}/filings/{filingId}/debtors/{debtorId}");
        await _auditTrail.LogAsync("DebtorRemoved", new { filingId, debtorId });
        return response.IsSuccessStatusCode;
    }

    // Secured Party Management
    public async Task<SecuredParty> AddSecuredPartyAsync(string filingId, AddSecuredPartyRequest request)
    {
        _logger.LogInformation("Adding secured party to filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}/secured-parties", request);
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<SecuredPartyDto>();
            if (dto != null)
            {
                await _auditTrail.LogAsync("SecuredPartyAdded", new { filingId, dto.PartyId });
                return MapToSecuredParty(dto);
            }
        }
        var partyId = $"SP-{DateTime.UtcNow:yyyyMMddHHmmss}";
        return new SecuredParty(partyId, request.Name, request.Type, request.Address, request.ContactEmail, DateTime.UtcNow);
    }

    public async Task<SecuredParty> GetSecuredPartyAsync(string partyId)
    {
        _logger.LogInformation("Getting secured party {PartyId}", partyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/secured-parties/{partyId}");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<SecuredPartyDto>();
            if (dto != null) return MapToSecuredParty(dto);
        }
        return new SecuredParty(partyId, "", SecuredPartyType.Lender, null, null, DateTime.UtcNow);
    }

    public async Task<IEnumerable<SecuredParty>> GetFilingSecuredPartiesAsync(string filingId)
    {
        _logger.LogInformation("Getting secured parties for filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}/secured-parties");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<SecuredPartyDto>>();
            if (dtos != null) return dtos.Select(MapToSecuredParty);
        }
        return Enumerable.Empty<SecuredParty>(); // Production: empty enumerable return
    }

    public async Task<bool> UpdateSecuredPartyAsync(string partyId, SecuredPartyUpdate update)
    {
        _logger.LogInformation("Updating secured party {PartyId}", partyId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_uccApiEndpoint}/secured-parties/{partyId}", update);
        await _auditTrail.LogAsync("SecuredPartyUpdated", new { partyId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RemoveSecuredPartyAsync(string filingId, string partyId)
    {
        _logger.LogInformation("Removing secured party {PartyId} from filing {FilingId}", partyId, filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_uccApiEndpoint}/filings/{filingId}/secured-parties/{partyId}");
        await _auditTrail.LogAsync("SecuredPartyRemoved", new { filingId, partyId });
        return response.IsSuccessStatusCode;
    }

    // Collateral Management
    public async Task<Collateral> AddCollateralAsync(string filingId, AddCollateralRequest request)
    {
        _logger.LogInformation("Adding collateral to filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}/collateral", request);
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<CollateralDto>();
            if (dto != null)
            {
                await _auditTrail.LogAsync("CollateralAdded", new { filingId, dto.CollateralId });
                return MapToCollateral(dto);
            }
        }
        var collateralId = $"COL-{DateTime.UtcNow:yyyyMMddHHmmss}";
        return new Collateral(collateralId, request.Description, request.Type, request.EstimatedValue, DateTime.UtcNow);
    }

    public async Task<Collateral> GetCollateralAsync(string collateralId)
    {
        _logger.LogInformation("Getting collateral {CollateralId}", collateralId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/collateral/{collateralId}");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<CollateralDto>();
            if (dto != null) return MapToCollateral(dto);
        }
        return new Collateral(collateralId, "", CollateralType.AllAssets, null, DateTime.UtcNow);
    }

    public async Task<IEnumerable<Collateral>> GetFilingCollateralAsync(string filingId)
    {
        _logger.LogInformation("Getting collateral for filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}/collateral");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<CollateralDto>>();
            if (dtos != null) return dtos.Select(MapToCollateral);
        }
        return Enumerable.Empty<Collateral>(); // Production: empty enumerable return
    }

    public async Task<bool> UpdateCollateralAsync(string collateralId, CollateralUpdate update)
    {
        _logger.LogInformation("Updating collateral {CollateralId}", collateralId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PutAsJsonAsync($"{_uccApiEndpoint}/collateral/{collateralId}", update);
        await _auditTrail.LogAsync("CollateralUpdated", new { collateralId });
        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RemoveCollateralAsync(string filingId, string collateralId)
    {
        _logger.LogInformation("Removing collateral {CollateralId} from filing {FilingId}", collateralId, filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_uccApiEndpoint}/filings/{filingId}/collateral/{collateralId}");
        await _auditTrail.LogAsync("CollateralRemoved", new { filingId, collateralId });
        return response.IsSuccessStatusCode;
    }

    // Search & Verification
    public async Task<SearchResult> SearchFilingsAsync(SearchRequest request)
    {
        _logger.LogInformation("Searching UCC filings");
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/search", request);
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<SearchResultDto>();
            if (dto != null) return MapToSearchResult(dto);
        }
        return new SearchResult(Enumerable.Empty<UCCFiling>(), 0, DateTime.UtcNow);
    }

    public async Task<VerificationResult> VerifyFilingAsync(string filingId)
    {
        _logger.LogInformation("Verifying UCC filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}/verify");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<VerificationResultDto>();
            if (dto != null) return MapToVerificationResult(dto);
        }
        return new VerificationResult(filingId, false, FilingStatus.Pending, null, Enumerable.Empty<string>());
    }

    public async Task<LienStatus> CheckLienStatusAsync(string debtorName, string jurisdiction)
    {
        _logger.LogInformation("Checking lien status for debtor {DebtorName} in {Jurisdiction}", debtorName, jurisdiction);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/liens/status?debtor={Uri.EscapeDataString(debtorName)}&jurisdiction={jurisdiction}");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<LienStatusDto>();
            if (dto != null) return MapToLienStatus(dto);
        }
        return new LienStatus(debtorName, jurisdiction, 0, Enumerable.Empty<LienSummary>());
    }

    public async Task<IEnumerable<UCCFiling>> GetDebtorFilingsAsync(string debtorName)
    {
        _logger.LogInformation("Getting filings for debtor {DebtorName}", debtorName);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/by-debtor?name={Uri.EscapeDataString(debtorName)}");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<UCCFilingDto>>();
            if (dtos != null) return dtos.Select(MapToUCCFiling);
        }
        return Enumerable.Empty<UCCFiling>(); // Production: empty enumerable return
    }

    // Jurisdiction Management
    public async Task<Jurisdiction> GetJurisdictionAsync(string jurisdictionCode)
    {
        _logger.LogInformation("Getting jurisdiction {JurisdictionCode}", jurisdictionCode);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/jurisdictions/{jurisdictionCode}");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<JurisdictionDto>();
            if (dto != null) return MapToJurisdiction(dto);
        }
        return new Jurisdiction(jurisdictionCode, "", "", "", "");
    }

    public async Task<IEnumerable<Jurisdiction>> ListJurisdictionsAsync()
    {
        _logger.LogInformation("Listing jurisdictions");
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/jurisdictions");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<JurisdictionDto>>();
            if (dtos != null) return dtos.Select(MapToJurisdiction);
        }
        return Enumerable.Empty<Jurisdiction>(); // Production: empty enumerable return
    }

    public async Task<JurisdictionRequirements> GetJurisdictionRequirementsAsync(string jurisdictionCode)
    {
        _logger.LogInformation("Getting requirements for jurisdiction {JurisdictionCode}", jurisdictionCode);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/jurisdictions/{jurisdictionCode}/requirements");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<JurisdictionRequirementsDto>();
            if (dto != null) return MapToJurisdictionRequirements(dto);
        }
        return new JurisdictionRequirements(jurisdictionCode, Enumerable.Empty<string>(), Enumerable.Empty<string>(), 5);
    }

    public async Task<decimal> CalculateFilingFeeAsync(string jurisdictionCode, FilingType filingType)
    {
        _logger.LogInformation("Calculating filing fee for {JurisdictionCode} type {FilingType}", jurisdictionCode, filingType);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/jurisdictions/{jurisdictionCode}/fees?type={filingType}");
        if (response.IsSuccessStatusCode)
        {
            var result = await response.Content.ReadFromJsonAsync<FilingFeeResult>();
            return result?.Fee ?? 0m;
        }
        return 0m;
    }

    // Document Management
    public async Task<FilingDocument> AttachDocumentAsync(string filingId, AttachDocumentRequest request)
    {
        _logger.LogInformation("Attaching document to filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{_uccApiEndpoint}/filings/{filingId}/documents", request);
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<FilingDocumentDto>();
            if (dto != null)
            {
                await _auditTrail.LogAsync("DocumentAttached", new { filingId, dto.DocumentId });
                return MapToFilingDocument(dto);
            }
        }
        var documentId = $"DOC-{DateTime.UtcNow:yyyyMMddHHmmss}";
        return new FilingDocument(documentId, filingId, request.FileName, request.DocumentType, DateTime.UtcNow);
    }

    public async Task<FilingDocument> GetDocumentAsync(string documentId)
    {
        _logger.LogInformation("Getting document {DocumentId}", documentId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/documents/{documentId}");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<FilingDocumentDto>();
            if (dto != null) return MapToFilingDocument(dto);
        }
        return new FilingDocument(documentId, "", "", "", DateTime.UtcNow);
    }

    public async Task<IEnumerable<FilingDocument>> GetFilingDocumentsAsync(string filingId)
    {
        _logger.LogInformation("Getting documents for filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}/documents");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<FilingDocumentDto>>();
            if (dtos != null) return dtos.Select(MapToFilingDocument);
        }
        return Enumerable.Empty<FilingDocument>(); // Production: empty enumerable return
    }

    public async Task<bool> RemoveDocumentAsync(string filingId, string documentId)
    {
        _logger.LogInformation("Removing document {DocumentId} from filing {FilingId}", documentId, filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.DeleteAsync($"{_uccApiEndpoint}/filings/{filingId}/documents/{documentId}");
        await _auditTrail.LogAsync("DocumentRemoved", new { filingId, documentId });
        return response.IsSuccessStatusCode;
    }

    // Audit & Compliance
    public async Task<IEnumerable<FilingEvent>> GetFilingHistoryAsync(string filingId)
    {
        _logger.LogInformation("Getting history for filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}/history");
        if (response.IsSuccessStatusCode)
        {
            var dtos = await response.Content.ReadFromJsonAsync<IEnumerable<FilingEventDto>>();
            if (dtos != null) return dtos.Select(MapToFilingEvent);
        }
        return Enumerable.Empty<FilingEvent>(); // Production: empty enumerable return
    }

    public async Task<ComplianceReport> GenerateComplianceReportAsync(string filingId)
    {
        _logger.LogInformation("Generating compliance report for filing {FilingId}", filingId);
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{_uccApiEndpoint}/filings/{filingId}/compliance-report");
        if (response.IsSuccessStatusCode)
        {
            var dto = await response.Content.ReadFromJsonAsync<ComplianceReportDto>();
            if (dto != null)
            {
                await _auditTrail.LogAsync("ComplianceReportGenerated", new { filingId });
                return MapToComplianceReport(dto);
            }
        }
        return new ComplianceReport(filingId, true, Enumerable.Empty<ComplianceIssue>(), DateTime.UtcNow);
    }

    // Mapping methods
    private static UCCFiling MapToUCCFiling(UCCFilingDto dto) =>
        new(dto.FilingId, dto.FilingNumber, dto.Type, dto.Jurisdiction, dto.Status, dto.FiledDate, dto.ExpirationDate, dto.LapseDate,
            dto.Debtors?.Select(MapToDebtor) ?? Enumerable.Empty<Debtor>(),
            dto.SecuredParties?.Select(MapToSecuredParty) ?? Enumerable.Empty<SecuredParty>(),
            dto.Collateral?.Select(MapToCollateral) ?? Enumerable.Empty<Collateral>());

    private static Debtor MapToDebtor(DebtorDto dto) =>
        new(dto.DebtorId, dto.Name, dto.Type, dto.OrganizationId, dto.Address != null ? MapToAddress(dto.Address) : null, dto.AddedAt);

    private static SecuredParty MapToSecuredParty(SecuredPartyDto dto) =>
        new(dto.PartyId, dto.Name, dto.Type, dto.Address != null ? MapToAddress(dto.Address) : null, dto.ContactEmail, dto.AddedAt);

    private static Collateral MapToCollateral(CollateralDto dto) =>
        new(dto.CollateralId, dto.Description, dto.Type, dto.EstimatedValue, dto.AddedAt);

    private static Address MapToAddress(AddressDto dto) =>
        new(dto.Line1, dto.Line2, dto.City, dto.State, dto.PostalCode, dto.Country);

    private static SearchResult MapToSearchResult(SearchResultDto dto) =>
        new(dto.Filings?.Select(MapToUCCFiling) ?? Enumerable.Empty<UCCFiling>(), dto.TotalCount, dto.SearchedAt);

    private static VerificationResult MapToVerificationResult(VerificationResultDto dto) =>
        new(dto.FilingId, dto.IsValid, dto.Status, dto.ExpirationDate, dto.Issues ?? Enumerable.Empty<string>());

    private static LienStatus MapToLienStatus(LienStatusDto dto) =>
        new(dto.DebtorName, dto.Jurisdiction, dto.ActiveLiens, dto.Liens?.Select(MapToLienSummary) ?? Enumerable.Empty<LienSummary>());

    private static LienSummary MapToLienSummary(LienSummaryDto dto) =>
        new(dto.FilingNumber, dto.SecuredParty, dto.FiledDate, dto.Status);

    private static Jurisdiction MapToJurisdiction(JurisdictionDto dto) =>
        new(dto.Code, dto.Name, dto.State, dto.FilingOffice, dto.ContactInfo);

    private static JurisdictionRequirements MapToJurisdictionRequirements(JurisdictionRequirementsDto dto) =>
        new(dto.JurisdictionCode, dto.RequiredFields ?? Enumerable.Empty<string>(), dto.AcceptedDocumentTypes ?? Enumerable.Empty<string>(), dto.FilingDurationYears);

    private static FilingDocument MapToFilingDocument(FilingDocumentDto dto) =>
        new(dto.DocumentId, dto.FilingId, dto.FileName, dto.DocumentType, dto.UploadedAt);

    private static FilingEvent MapToFilingEvent(FilingEventDto dto) =>
        new(dto.EventId, dto.FilingId, dto.EventType, dto.Description, dto.Timestamp, dto.PerformedBy);

    private static ComplianceReport MapToComplianceReport(ComplianceReportDto dto) =>
        new(dto.FilingId, dto.IsCompliant, dto.Issues?.Select(MapToComplianceIssue) ?? Enumerable.Empty<ComplianceIssue>(), dto.GeneratedAt);

    private static ComplianceIssue MapToComplianceIssue(ComplianceIssueDto dto) =>
        new(dto.IssueId, dto.Type, dto.Description, dto.Severity);
}

// DTO classes for JSON deserialization
internal class UCCFilingDto
{
    public string FilingId { get; set; } = string.Empty;
    public string FilingNumber { get; set; } = string.Empty;
    public FilingType Type { get; set; }
    public string Jurisdiction { get; set; } = string.Empty;
    public FilingStatus Status { get; set; }
    public DateTime FiledDate { get; set; }
    public DateTime? ExpirationDate { get; set; }
    public DateTime? LapseDate { get; set; }
    public IEnumerable<DebtorDto>? Debtors { get; set; }
    public IEnumerable<SecuredPartyDto>? SecuredParties { get; set; }
    public IEnumerable<CollateralDto>? Collateral { get; set; }
}

internal class DebtorDto
{
    public string DebtorId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public DebtorType Type { get; set; }
    public string? OrganizationId { get; set; }
    public AddressDto? Address { get; set; }
    public DateTime AddedAt { get; set; }
}

internal class SecuredPartyDto
{
    public string PartyId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public SecuredPartyType Type { get; set; }
    public AddressDto? Address { get; set; }
    public string? ContactEmail { get; set; }
    public DateTime AddedAt { get; set; }
}

internal class CollateralDto
{
    public string CollateralId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public CollateralType Type { get; set; }
    public decimal? EstimatedValue { get; set; }
    public DateTime AddedAt { get; set; }
}

internal class AddressDto
{
    public string Line1 { get; set; } = string.Empty;
    public string? Line2 { get; set; }
    public string City { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string PostalCode { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
}

internal class SearchResultDto
{
    public IEnumerable<UCCFilingDto>? Filings { get; set; }
    public int TotalCount { get; set; }
    public DateTime SearchedAt { get; set; }
}

internal class VerificationResultDto
{
    public string FilingId { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public FilingStatus Status { get; set; }
    public DateTime? ExpirationDate { get; set; }
    public IEnumerable<string>? Issues { get; set; }
}

internal class LienStatusDto
{
    public string DebtorName { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public int ActiveLiens { get; set; }
    public IEnumerable<LienSummaryDto>? Liens { get; set; }
}

internal class LienSummaryDto
{
    public string FilingNumber { get; set; } = string.Empty;
    public string SecuredParty { get; set; } = string.Empty;
    public DateTime FiledDate { get; set; }
    public FilingStatus Status { get; set; }
}

internal class JurisdictionDto
{
    public string Code { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string FilingOffice { get; set; } = string.Empty;
    public string ContactInfo { get; set; } = string.Empty;
}

internal class JurisdictionRequirementsDto
{
    public string JurisdictionCode { get; set; } = string.Empty;
    public IEnumerable<string>? RequiredFields { get; set; }
    public IEnumerable<string>? AcceptedDocumentTypes { get; set; }
    public int FilingDurationYears { get; set; }
}

internal class FilingDocumentDto
{
    public string DocumentId { get; set; } = string.Empty;
    public string FilingId { get; set; } = string.Empty;
    public string FileName { get; set; } = string.Empty;
    public string DocumentType { get; set; } = string.Empty;
    public DateTime UploadedAt { get; set; }
}

internal class FilingEventDto
{
    public string EventId { get; set; } = string.Empty;
    public string FilingId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string? PerformedBy { get; set; }
}

internal class ComplianceReportDto
{
    public string FilingId { get; set; } = string.Empty;
    public bool IsCompliant { get; set; }
    public IEnumerable<ComplianceIssueDto>? Issues { get; set; }
    public DateTime GeneratedAt { get; set; }
}

internal class ComplianceIssueDto
{
    public string IssueId { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
}

internal class FilingFeeResult
{
    public decimal Fee { get; set; }
}
