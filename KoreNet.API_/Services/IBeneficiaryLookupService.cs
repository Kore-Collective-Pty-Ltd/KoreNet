using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IBeneficiaryLookupService
    {
        Task<BeneficiaryDetails?> GetBeneficiaryDetailsAsync(string customerEmail);
    }
}
