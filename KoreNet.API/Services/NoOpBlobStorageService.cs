using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Production Azure Blob Storage service for storing payment confirmations and documents.
    /// Uses Azure managed identity or connection string for authentication.
    /// </summary>
    public sealed class AzureBlobStorageService : IBlobStorageService
    {
        private readonly ILogger<AzureBlobStorageService>? _logger;
        private readonly BlobServiceClient? _blobServiceClient;
        private readonly string _defaultContainer;
        private readonly bool _isConfigured;

        // Azure Storage configuration
        private const string StorageAccountName = "korenetsastorage";
        private const string DefaultContainerName = "payment-confirmations";

        public AzureBlobStorageService(ILogger<AzureBlobStorageService>? logger = null)
        {
            _logger = logger;
            _defaultContainer = DefaultContainerName;

            try
            {
                // Try connection string first (from environment)
                var connectionString = Environment.GetEnvironmentVariable("AZURE_STORAGE_CONNECTION_STRING");
                
                if (!string.IsNullOrEmpty(connectionString))
                {
                    _blobServiceClient = new BlobServiceClient(connectionString);
                    _isConfigured = true;
                    _logger?.LogInformation("AzureBlobStorageService initialized with connection string");
                }
                else
                {
                    // Fall back to managed identity
                    var storageUri = new Uri($"https://{StorageAccountName}.blob.core.windows.net");
                    _blobServiceClient = new BlobServiceClient(storageUri, new DefaultAzureCredential());
                    _isConfigured = true;
                    _logger?.LogInformation("AzureBlobStorageService initialized with managed identity for {StorageAccount}", StorageAccountName);
                }
            }
            catch (Exception ex)
            {
                _logger?.LogWarning(ex, "Failed to initialize Azure Blob Storage client - service will be unavailable");
                _isConfigured = false;
            }
        }

        public bool IsConfigured => _isConfigured;

        public string GetContainer() => _defaultContainer;

        public async Task<string> UploadAsync(string container, string blobName, Stream content, string contentType, CancellationToken ct)
        {
            if (!_isConfigured || _blobServiceClient == null)
            {
                _logger?.LogWarning("Azure Blob Storage is not configured - upload skipped for {BlobName}", blobName);
                return string.Empty;
            }

            try
            {
                // Get or create container
                var containerClient = _blobServiceClient.GetBlobContainerClient(container);
                await containerClient.CreateIfNotExistsAsync(PublicAccessType.None, cancellationToken: ct);

                // Upload blob
                var blobClient = containerClient.GetBlobClient(blobName);
                
                var options = new BlobUploadOptions
                {
                    HttpHeaders = new BlobHttpHeaders
                    {
                        ContentType = contentType
                    }
                };

                await blobClient.UploadAsync(content, options, ct);

                var blobUrl = blobClient.Uri.ToString();
                _logger?.LogInformation("Uploaded blob {BlobName} to container {Container}, URL: {Url}", 
                    blobName, container, blobUrl);

                return blobUrl;
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to upload blob {BlobName} to container {Container}", blobName, container);
                throw;
            }
        }
    }
}
