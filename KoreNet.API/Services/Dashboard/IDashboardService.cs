using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Entities.Dashboard;

namespace KoreNet.API.Services.Dashboard
{
    public interface IDashboardService
    {
        Task<TransactionCaseDto> CreateTransactionCaseAsync(CreateTransactionCaseRequest request);
        Task<TransactionCaseDto?> GetTransactionCaseAsync(string koreId);
        Task<TransactionCaseDto?> GetTransactionCaseByIdAsync(Guid id);
        Task<TransactionCaseDto> UpdateTransactionCaseAsync(string koreId, UpdateTransactionCaseRequest request);
        Task DeleteTransactionCaseAsync(string koreId);
        Task<bool> TransactionCaseExistsAsync(string koreId);
        Task<PaginatedResponse<TransactionCaseDto>> GetTransactionCasesAsync(TransactionCaseQueryParams queryParams);
        Task<List<BoardViewDto>> GetBoardViewAsync();
        Task<List<RegulatorViewDto>> GetRegulatorViewAsync();
        Task<List<OpsCockpitViewDto>> GetOpsCockpitViewAsync();
        Task<DashboardSummaryDto> GetDashboardSummaryAsync();
        Task<EscalationEventDto> CreateEscalationEventAsync(CreateEscalationEventRequest request);
        Task<List<EscalationEventDto>> GetEscalationEventsForCaseAsync(string koreId);
        Task<EscalationEventDto?> GetEscalationEventAsync(string eventId);
        Task<TransactionCaseDto> EscalateTierAsync(string koreId, string action, string outcome);
        Task<TransactionCaseDto> UpdateAckStatusAsync(string koreId, string ackStatus, string[]? ackTypesSeen = null);
        Task<TransactionCaseDto> UpdateLastContactAsync(string koreId, DateTime contactAt, string? responseClassification);
        Task<TransactionCaseDto> AddEvidencePackAsync(string koreId, string evidencePackUri);
        Task<TransactionCaseDto> SetAuditHashManifestAsync(string koreId, string auditHashManifestUri);
    }
}
