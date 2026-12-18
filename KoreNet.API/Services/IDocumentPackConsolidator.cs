using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IDocumentPackConsolidator
    {
        Task<(string uri, string filename)> BuildConsolidatedPdfAsync(
            OrchestrationResult result,
            string uetr,
            string pid,
            CancellationToken ct = default);
    }
}
