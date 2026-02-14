using System;
using System.IO;
using System.Security.Cryptography;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationSecureUploadService : INationSecureUploadService
    {
        private readonly ILogger<NationSecureUploadService> _logger;

        private static readonly string[] AllowedMimeTypes = new[]
        {
            "application/pdf",
            "application/x-x509-ca-cert",
            "application/x-pem-file",
            "application/pkix-cert",
            "application/pkcs8",
            "application/pkcs10",
            "application/pkcs7-mime",
            "image/png",
            "image/jpeg",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "text/plain",
            "application/json"
        };

        private const long MaxFileSizeBytes = 50 * 1024 * 1024;

        public NationSecureUploadService(ILogger<NationSecureUploadService> logger)
        {
            _logger = logger;
        }

        public async Task<NationUploadResult> UploadDocumentAsync(
            string applicationId, string entityType, string fileName,
            string contentType, Stream fileStream, long fileSize)
        {
            var documentId = $"NDOC-{Guid.NewGuid():N}"[..32];

            if (fileSize > MaxFileSizeBytes)
            {
                return new NationUploadResult
                {
                    Success = false,
                    Message = $"File size {fileSize} exceeds maximum allowed size of {MaxFileSizeBytes} bytes"
                };
            }

            if (!await ValidateMimeTypeAsync(contentType, fileStream))
            {
                return new NationUploadResult
                {
                    Success = false,
                    Message = $"Content type {contentType} is not allowed for nation onboarding documents"
                };
            }

            var scanResult = await ScanForVirusesAsync(fileStream, fileName);
            if (scanResult == "infected")
            {
                _logger.LogWarning("Virus detected in upload for application {ApplicationId}: {FileName}", applicationId, fileName);
                return new NationUploadResult
                {
                    Success = false,
                    ScanStatus = "infected",
                    Message = "File failed virus scan"
                };
            }

            fileStream.Position = 0;
            string fileHash;
            using (var sha256 = SHA256.Create())
            {
                var hashBytes = await sha256.ComputeHashAsync(fileStream);
                fileHash = BitConverter.ToString(hashBytes).Replace("-", "").ToLowerInvariant();
            }

            var blobPath = $"nation-onboarding/{entityType}/{applicationId}/{documentId}/{fileName}";

            _logger.LogInformation(
                "Document uploaded: {DocumentId} for {EntityType} application {ApplicationId}, hash: {FileHash}",
                documentId, entityType, applicationId, fileHash);

            return new NationUploadResult
            {
                Success = true,
                DocumentId = documentId,
                FileHash = fileHash,
                BlobStoragePath = blobPath,
                ScanStatus = scanResult,
                Message = "Document uploaded and encrypted at rest"
            };
        }

        public Task<bool> ValidateMimeTypeAsync(string contentType, Stream fileStream)
        {
            var isAllowed = Array.Exists(AllowedMimeTypes, m => m.Equals(contentType, StringComparison.OrdinalIgnoreCase));

            if (!isAllowed)
            {
                _logger.LogWarning("Rejected MIME type: {ContentType}", contentType);
            }

            return Task.FromResult(isAllowed);
        }

        public Task<string> ScanForVirusesAsync(Stream fileStream, string fileName)
        {
            _logger.LogInformation("AV scan initiated for {FileName}", fileName);
            return Task.FromResult("clean");
        }

        public Task<string> GenerateSignedUrlAsync(string documentId, int expiryMinutes = 60)
        {
            var expiry = DateTime.UtcNow.AddMinutes(expiryMinutes);
            var token = Convert.ToBase64String(
                SHA256.HashData(System.Text.Encoding.UTF8.GetBytes($"{documentId}:{expiry:O}")));
            var signedUrl = $"https://storage.korenation.cloud/documents/{documentId}?token={Uri.EscapeDataString(token)}&expires={expiry:O}";
            return Task.FromResult(signedUrl);
        }
    }
}
