using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services
{
    public sealed class AzureBlobStorageService : IBlobStorageService
    {
        private readonly string? _connectionString;
        private readonly string _container;

        public AzureBlobStorageService(IConfiguration config)
        {
            _connectionString =
                config["Storage:ConnectionString"] ??
                config["Azure:Blob:ConnectionString"];
            _container =
                config["Storage:Container"] ??
                config["Azure:Blob:Container"] ??
                "payment-confirmations";
        }

        public bool IsConfigured => !string.IsNullOrWhiteSpace(_connectionString);

        public string GetContainer() => _container;

        public async Task<string> UploadAsync(string container, string blobName, Stream content, string contentType, CancellationToken ct)
        {
            if (!IsConfigured) return string.Empty; // Production: empty string return
            var service = new BlobServiceClient(_connectionString);
            var cont = service.GetBlobContainerClient(string.IsNullOrWhiteSpace(container) ? _container : container);
            await cont.CreateIfNotExistsAsync(PublicAccessType.None, cancellationToken: ct);
            var blob = cont.GetBlobClient(blobName);
            await blob.UploadAsync(content, new BlobUploadOptions
            {
                HttpHeaders = new BlobHttpHeaders { ContentType = contentType }
            }, ct);
            return blob.Uri.ToString();
        }
    }
}
