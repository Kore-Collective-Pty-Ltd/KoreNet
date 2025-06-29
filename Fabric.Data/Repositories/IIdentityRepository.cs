using System;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
namespace Fabric.Data.Repositories
{
    public interface IIdentityRepository
    {
        Task<IdentityRecord> GetAsync(Guid id);
        Task CreateAsync(IdentityRecord user);
    }
}
