using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories.Impl
{
    public class IdentityRepository : IIdentityRepository
    {
        private readonly FabricDbContext _db;
        public IdentityRepository(FabricDbContext db) => _db = db;
        public async Task<IdentityRecord> GetAsync(Guid id) => await _db.Identities.FindAsync(id);
        public async Task CreateAsync(IdentityRecord user)
        {
            _db.Identities.Add(user);
            await _db.SaveChangesAsync();
        }
    }
}
