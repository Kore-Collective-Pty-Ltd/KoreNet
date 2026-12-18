using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IPdfGenerationService
    {
        Task<PdfGenerationResult> GenerateNostroDocumentAsync(
            string nostroAccountId,
            string documentType,
            CancellationToken cancellationToken = default);
    }

    public class PdfGenerationResult
    {
        public bool Success { get; set; }
        public string FilePath { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
