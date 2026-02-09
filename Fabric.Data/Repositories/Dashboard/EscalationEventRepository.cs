using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities.Dashboard;
using System.Security.Cryptography;

namespace Fabric.Data.Repositories.Dashboard
{
    public class EscalationEventRepository : IEscalationEventRepository
    {
        private readonly FabricDbContext _context;

        public EscalationEventRepository(FabricDbContext context)
        {
            _context = context;
        }

        public async Task<EscalationEventEntity?> GetByIdAsync(Guid id)
        {
            return await _context.EscalationEvents.FindAsync(id);
        }

        public async Task<EscalationEventEntity?> GetByEventIdAsync(string eventId)
        {
            return await _context.EscalationEvents
                .FirstOrDefaultAsync(e => e.EventId == eventId);
        }

        public async Task<EscalationEventEntity> CreateAsync(EscalationEventEntity entity)
        {
            entity.Id = new Guid(RandomNumberGenerator.GetBytes(16));
            entity.EventId = $"ESC-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper()}";
            entity.Timestamp = DateTime.UtcNow;
            entity.CreatedAt = DateTime.UtcNow;
            _context.EscalationEvents.Add(entity);
            await _context.SaveChangesAsync();
            return entity;
        }

        public async Task UpdateAsync(EscalationEventEntity entity)
        {
            entity.UpdatedAt = DateTime.UtcNow;
            _context.EscalationEvents.Update(entity);
            await _context.SaveChangesAsync();
        }

        public async Task DeleteAsync(Guid id)
        {
            var entity = await GetByIdAsync(id);
            if (entity != null)
            {
                _context.EscalationEvents.Remove(entity);
                await _context.SaveChangesAsync();
            }
        }

        public async Task<bool> ExistsAsync(string eventId)
        {
            return await _context.EscalationEvents.AnyAsync(e => e.EventId == eventId);
        }

        public async Task<List<EscalationEventEntity>> GetAllAsync()
        {
            return await _context.EscalationEvents
                .OrderByDescending(e => e.Timestamp)
                .ToListAsync();
        }

        public async Task<List<EscalationEventEntity>> GetByKoreIdAsync(string koreId)
        {
            return await _context.EscalationEvents
                .Where(e => e.KoreId == koreId)
                .OrderByDescending(e => e.Timestamp)
                .ToListAsync();
        }

        public async Task<List<EscalationEventEntity>> GetByTierAsync(int tier)
        {
            return await _context.EscalationEvents
                .Where(e => e.Tier == tier)
                .OrderByDescending(e => e.Timestamp)
                .ToListAsync();
        }

        public async Task<List<EscalationEventEntity>> GetByActionAsync(string action)
        {
            return await _context.EscalationEvents
                .Where(e => e.Action == action)
                .OrderByDescending(e => e.Timestamp)
                .ToListAsync();
        }

        public async Task<List<EscalationEventEntity>> GetByOutcomeAsync(string outcome)
        {
            return await _context.EscalationEvents
                .Where(e => e.Outcome == outcome)
                .OrderByDescending(e => e.Timestamp)
                .ToListAsync();
        }

        public async Task<List<EscalationEventEntity>> GetByDateRangeAsync(DateTime from, DateTime to)
        {
            return await _context.EscalationEvents
                .Where(e => e.Timestamp >= from && e.Timestamp <= to)
                .OrderByDescending(e => e.Timestamp)
                .ToListAsync();
        }

        public async Task<(List<EscalationEventEntity> Items, int TotalCount)> GetPagedByKoreIdAsync(
            string koreId, int pageNumber, int pageSize)
        {
            var query = _context.EscalationEvents
                .Where(e => e.KoreId == koreId)
                .OrderByDescending(e => e.Timestamp);

            var totalCount = await query.CountAsync();
            var items = await query
                .Skip((pageNumber - 1) * pageSize)
                .Take(pageSize)
                .ToListAsync();

            return (items, totalCount);
        }
    }
}
