using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories.Impl
{
    public class ValueRepository : IValueRepository
    {
        private readonly FabricDbContext _db;
        public ValueRepository(FabricDbContext db) => _db = db;
        public async Task<ValueRecord> GetAsync(string key, string owner) =>
            await _db.Values.SingleOrDefaultAsync(v => v.Key == key && v.Owner == owner);
        public async Task SetAsync(ValueRecord record)
        {
            _db.Values.Update(record);
            await _db.SaveChangesAsync();
        }
    }
}
