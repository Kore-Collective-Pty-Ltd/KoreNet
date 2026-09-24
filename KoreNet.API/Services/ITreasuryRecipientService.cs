using Fabric.Data.Data.Models;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ITreasuryRecipientService
    {
        Task<TreasuryRecipient?> GetRecipientByExternalReferenceAsync(string externalReference);
        Task<TreasuryRecipient?> GetRecipientByCodeAsync(string recipientCode);
        Task<TreasuryRecipient> CreateRecipientAsync(TreasuryRecipient recipient);
        Task<TreasuryRecipient> UpdateRecipientAsync(TreasuryRecipient recipient);
    }
}
