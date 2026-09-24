using System.Threading.Tasks;

namespace Common.Fabric.Configuration
{
    public interface IConfigurationManager
    {
        Task<T> GetAsync<T>(string key);
        Task SetAsync<T>(string key, T value);
        Task<string> GetConnectionStringAsync(string name);
        Task<bool> ValidateConfigurationAsync();
        Task<string> GetVersionAsync();
    }
}
