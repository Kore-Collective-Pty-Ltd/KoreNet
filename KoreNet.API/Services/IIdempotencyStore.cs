using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IIdempotencyStore
    {
        Task<bool> TryRegisterAsync(string scope, string key, int ttlSeconds);
        Task<bool> ExistsAsync(string scope, string key);
    }
}
