using System;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories
{
    public interface IIdentityRepository
    {
        Task<string> CreateUserAsync(string username, string email);
        Task<IdentityRecord?> GetUserAsync(string userId);
        Task<IdentityRecord?> GetUserByUsernameAsync(string username);
        Task<bool> UpdateUserAsync(IdentityRecord user);
        Task<bool> DeleteUserAsync(string userId);
        Task<IdentityRecord> GetAsync(Guid id);
        Task CreateAsync(IdentityRecord user);
    }
}
