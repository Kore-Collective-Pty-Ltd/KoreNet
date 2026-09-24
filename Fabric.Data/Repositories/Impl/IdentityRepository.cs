using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Common.Fabric.Services;
namespace Fabric.Data.Repositories.Impl
{
    public class IdentityRepository : IIdentityRepository
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        public IdentityRepository(FabricDbContext db, IKoreIdService koreIdService)
        {
            _db = db;
            _koreIdService = koreIdService;
        }

        public async Task<IdentityRecord> GetAsync(Guid id) => await _db.Identities.FindAsync(id);

        public async Task CreateAsync(IdentityRecord user)
        {
            _db.Identities.Add(user);
            await _db.SaveChangesAsync();
        }

        public async Task<string> CreateUserAsync(string username, string email)
        {
            var userId = _koreIdService.GenerateEntityKoreId();
            var user = new IdentityRecord
            {
                Id = userId,
                Username = username,
                Email = email,
                DisplayNumber = await GetNextDisplayNumberAsync(),
                CreatedAt = DateTime.UtcNow
            };

            _db.Identities.Add(user);
            await _db.SaveChangesAsync();
            return userId;
        }

        public async Task<IdentityRecord?> GetUserAsync(string userId)
        {
            return await _db.Identities.FirstOrDefaultAsync(u => u.Id == userId);
        }

        public async Task<IdentityRecord?> GetUserByUsernameAsync(string username)
        {
            return await _db.Identities.FirstOrDefaultAsync(u => u.Username == username);
        }

        public async Task<bool> UpdateUserAsync(IdentityRecord user)
        {
            try
            {
                _db.Identities.Update(user);
                await _db.SaveChangesAsync();
                return true;
            }
            catch
            {
                return false;
            }
        }

        public async Task<bool> DeleteUserAsync(string userId)
        {
            var user = await _db.Identities.FirstOrDefaultAsync(u => u.Id == userId);
            if (user == null) return false;

            _db.Identities.Remove(user);
            await _db.SaveChangesAsync();
            return true;
        }

        private async Task<int> GetNextDisplayNumberAsync()
        {
            var maxDisplayNumber = await _db.Identities
                .AsQueryable()
                .Select(u => u.DisplayNumber)
                .DefaultIfEmpty(0)
                .MaxAsync();
            return maxDisplayNumber + 1;
        }
    }
}
