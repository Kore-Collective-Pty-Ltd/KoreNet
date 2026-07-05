using System;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Services;

namespace Fabric.Data.Services
{
    public interface IKoreGuidRegistryService
    {
        Task<KoreGuidRegistry> CreateMappingAsync(string displayId, Guid fullGuid);
        Task<KoreGuidRegistry> GetByDisplayIdAsync(string displayId);
        Task<KoreGuidRegistry> GetByGuidAsync(Guid fullGuid);
        Task<bool> ExistsAsync(string displayId);
    }

    public class KoreGuidRegistryService : IKoreGuidRegistryService
    {
        private readonly FabricDbContext _context;

        public KoreGuidRegistryService(FabricDbContext context)
        {
            _context = context;
        }

        public async Task<KoreGuidRegistry> CreateMappingAsync(string displayId, Guid fullGuid)
        {
            var mapping = new KoreGuidRegistry
            {
                DisplayId = displayId,
                FullGuid = fullGuid,
                CreatedAt = DateTime.UtcNow
            };

            _context.KoreGuidRegistry.Add(mapping);
            await _context.SaveChangesAsync();
            return mapping;
        }

        public async Task<KoreGuidRegistry> GetByDisplayIdAsync(string displayId)
        {
            return await _context.KoreGuidRegistry
                .FirstOrDefaultAsync(k => k.DisplayId == displayId);
        }

        public async Task<KoreGuidRegistry> GetByGuidAsync(Guid fullGuid)
        {
            return await _context.KoreGuidRegistry
                .FirstOrDefaultAsync(k => k.FullGuid == fullGuid);
        }

        public async Task<bool> ExistsAsync(string displayId)
        {
            return await _context.KoreGuidRegistry
                .AnyAsync(k => k.DisplayId == displayId);
        }
    }
}
