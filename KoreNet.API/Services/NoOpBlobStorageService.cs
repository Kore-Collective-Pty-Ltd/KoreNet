using System.IO;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public sealed class NoOpBlobStorageService : IBlobStorageService
    {
        public bool IsConfigured => false;
        public string GetContainer() => "payment-confirmations";
        public Task<string> UploadAsync(string container, string blobName, Stream content, string contentType, CancellationToken ct)
        {
            return Task.FromResult(string.Empty);
        }
    }
}
