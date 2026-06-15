using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories.Impl
{
    public class SequenceRepository : ISequenceRepository
    {
        private readonly FabricDbContext _db;
        public SequenceRepository(FabricDbContext db) => _db = db;
        public async Task<int> NextAsync(string type, string monthYear)
        {
            var seq = await _db.Sequences.FindAsync(type, monthYear);
            if (seq == null)
            {
                seq = new SequenceRecord { Type = type, MonthYear = monthYear, CurrentId = 1 };
                _db.Sequences.Add(seq);
            }
            else
            {
                seq.CurrentId++;
                _db.Sequences.Update(seq);
            }
            await _db.SaveChangesAsync();
            return seq.CurrentId;
        }
    }
}
