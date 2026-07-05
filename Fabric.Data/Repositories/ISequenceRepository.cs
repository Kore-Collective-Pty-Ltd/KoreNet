using System.Threading.Tasks;
namespace Fabric.Data.Repositories
{
    public interface ISequenceRepository
    {
        Task<int> NextAsync(string type, string monthYear);
    }
}
