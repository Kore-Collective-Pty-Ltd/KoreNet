using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Entities.Dashboard;

namespace Fabric.Data.Repositories.Dashboard
{
    public interface IEscalationEventRepository
    {
        Task<EscalationEventEntity?> GetByIdAsync(Guid id);
        Task<EscalationEventEntity?> GetByEventIdAsync(string eventId);
        Task<EscalationEventEntity> CreateAsync(EscalationEventEntity entity);
        Task UpdateAsync(EscalationEventEntity entity);
        Task DeleteAsync(Guid id);
        Task<bool> ExistsAsync(string eventId);
        Task<List<EscalationEventEntity>> GetAllAsync();
        Task<List<EscalationEventEntity>> GetByKoreIdAsync(string koreId);
        Task<List<EscalationEventEntity>> GetByTierAsync(int tier);
        Task<List<EscalationEventEntity>> GetByActionAsync(string action);
        Task<List<EscalationEventEntity>> GetByOutcomeAsync(string outcome);
        Task<List<EscalationEventEntity>> GetByDateRangeAsync(DateTime from, DateTime to);
        Task<(List<EscalationEventEntity> Items, int TotalCount)> GetPagedByKoreIdAsync(
            string koreId, int pageNumber, int pageSize);
    }
}
