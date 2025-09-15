using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public class DocumentPackConsolidator : IDocumentPackConsolidator
    {
        public Task&lt;(string uri, string filename)&gt; BuildConsolidatedPdfAsync(OrchestrationResult result, string uetr, string pid, CancellationToken ct = default)
        {
            var preferred = result.Artifacts.FirstOrDefault(a =&gt; a.Type == ArtifactType.FullReportPackPdf.ToString());
            if (preferred != null)
            {
                var name = Path.GetFileName(preferred.StorageUri ?? string.Empty);
                return Task.FromResult((preferred.StorageUri, string.IsNullOrWhiteSpace(name) ? $"postpaymentreport-{uetr}-{pid}.pdf" : name));
            }
            var fallback = result.Artifacts.FirstOrDefault(a =&gt; a.Type == ArtifactType.PaymentConfirmationPdf.ToString())
                           ?? result.Artifacts.FirstOrDefault(a =&gt; a.Type == ArtifactType.DepositSlipPdf.ToString());
            if (fallback != null)
            {
                var name = Path.GetFileName(fallback.StorageUri ?? string.Empty);
                return Task.FromResult((fallback.StorageUri, string.IsNullOrWhiteSpace(name) ? $"postpaymentreport-{uetr}-{pid}.pdf" : name));
            }
            var uri = $"blob://postpaymentreport/postpaymentreport-{uetr}-{pid}.pdf";
            var filename = $"postpaymentreport-{uetr}-{pid}.pdf";
            return Task.FromResult((uri, filename));
        }
    }
}
