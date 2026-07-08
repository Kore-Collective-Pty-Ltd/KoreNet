using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services.Interfaces;

namespace KoreNet.API.Services.Interfaces
{
    public record BankDocumentSite(
        string Key,
        string DisplayName,
        string BankName,
        string Swift,
        string Region,
        string Currency,
        string SpFolder,
        string SpUrl,
        IReadOnlyList<string> Subfolders
    );

    /// <summary>
    /// Routes documents to per-bank SharePoint folders at docs.korenet.cloud.
    /// </summary>
    public interface IBankDocumentManagementService
    {
        /// <summary>Upload a document to the bank's SharePoint folder.</summary>
        Task<SharePointUploadResult> UploadForBankAsync(
            byte[] content,
            string filename,
            string docType,
            string? bankKey = null,
            string? bankSwift = null,
            string? correlationId = null,
            CancellationToken ct = default);

        /// <summary>Get the SharePoint URL for a bank's document site.</summary>
        string? GetBankSpUrl(string? bankKey = null, string? bankSwift = null);

        /// <summary>List all registered bank document sites.</summary>
        IReadOnlyList<BankDocumentSite> ListBanks();
    }
}
