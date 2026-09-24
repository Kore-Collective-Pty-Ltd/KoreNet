using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public class DocumentPackConsolidator : IDocumentPackConsolidator
    {
        private readonly IBlobStorageService _blob;

        public DocumentPackConsolidator(IBlobStorageService blob)
        {
            _blob = blob;
        }

        public Task<(string uri, string filename)> BuildConsolidatedPdfAsync(OrchestrationResult result, string uetr, string pid, CancellationToken ct = default)
        {
            var preferred = result.Artifacts.FirstOrDefault(a => a.Type == ArtifactType.FullReportPackPdf.ToString());
            if (preferred != null)
            {
                var name = Path.GetFileName(preferred.StorageUri ?? string.Empty);
                return Task.FromResult((preferred.StorageUri, string.IsNullOrWhiteSpace(name) ? $"postpaymentreport-{uetr}-{pid}.pdf" : name));
            }

            var fallback = result.Artifacts.FirstOrDefault(a => a.Type == ArtifactType.PaymentConfirmationPdf.ToString())
                           ?? result.Artifacts.FirstOrDefault(a => a.Type == ArtifactType.DepositSlipPdf.ToString());
            if (fallback != null)
            {
                var name = Path.GetFileName(fallback.StorageUri ?? string.Empty);
                return Task.FromResult((fallback.StorageUri, string.IsNullOrWhiteSpace(name) ? $"postpaymentreport-{uetr}-{pid}.pdf" : name));
            }

            var filename = $"postpaymentreport-{uetr}-{pid}.pdf";
            var container = _blob.GetContainer();
            var uri = $"blob://{container}/{filename}";
            return Task.FromResult((uri, filename));
        }
    }
}
