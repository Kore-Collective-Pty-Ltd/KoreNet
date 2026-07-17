using System.Threading.Tasks;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories
{
    public interface IValueRepository
    {
        Task<ValueRecord> GetAsync(string key, string owner);
        Task SetAsync(ValueRecord record);
    }
}
