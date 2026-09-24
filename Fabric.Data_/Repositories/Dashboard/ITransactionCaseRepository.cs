using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Entities.Dashboard;

namespace Fabric.Data.Repositories.Dashboard
{
    public interface ITransactionCaseRepository
    {
        Task<TransactionCaseEntity?> GetByIdAsync(Guid id);
        Task<TransactionCaseEntity?> GetByKoreIdAsync(string koreId);
        Task<TransactionCaseEntity?> GetByCorrelationIdAsync(Guid correlationId);
        Task<TransactionCaseEntity?> GetByUetrAsync(Guid uetr);
        Task<TransactionCaseEntity> CreateAsync(TransactionCaseEntity entity);
        Task UpdateAsync(TransactionCaseEntity entity);
        Task DeleteAsync(Guid id);
        Task<bool> ExistsAsync(string koreId);
        Task<List<TransactionCaseEntity>> GetAllAsync();
        Task<List<TransactionCaseEntity>> GetByTierAsync(int tier);
        Task<List<TransactionCaseEntity>> GetByTierMinAsync(int minTier);
        Task<List<TransactionCaseEntity>> GetByMaterialityAsync(string materiality);
        Task<List<TransactionCaseEntity>> GetByAckStatusAsync(string ackStatus);
        Task<List<TransactionCaseEntity>> GetByBankAsync(string bank);
        Task<List<TransactionCaseEntity>> GetByOwnerAsync(string owner);
        Task<List<TransactionCaseEntity>> GetBySlaBreachedAsync();
        Task<(List<TransactionCaseEntity> Items, int TotalCount)> GetPagedAsync(
            TransactionCaseQueryParams queryParams);
        Task<List<BoardViewDto>> GetBoardViewAsync();
        Task<List<RegulatorViewDto>> GetRegulatorViewAsync();
        Task<List<OpsCockpitViewDto>> GetOpsCockpitViewAsync();
        Task<DashboardSummaryDto> GetSummaryAsync();
    }
}
