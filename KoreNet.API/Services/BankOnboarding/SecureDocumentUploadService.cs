using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.BankOnboarding
{
    public interface ISecureDocumentUploadService
    {
        Task<DocumentUploadResult> UploadDocumentAsync(
            string applicationId, string fileName, string contentType,
            Stream fileStream, long fileSize);
        Task<string> GenerateSignedUrlAsync(string documentId, int expiryMinutes = 15);
        Task<DocumentScanResult> ScanDocumentAsync(string documentId, Stream fileStream);
    }

    public class DocumentUploadResult
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string BlobStoragePath { get; set; } = string.Empty;
        public string FileHash { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = "pending";
        public string Message { get; set; } = string.Empty;
    }

    public class DocumentScanResult
    {
        public string Status { get; set; } = "clean";
        public string Details { get; set; } = string.Empty;
    }

    public class SecureDocumentUploadService : ISecureDocumentUploadService
    {
        private readonly ILogger<SecureDocumentUploadService> _logger;
        private readonly IConfiguration _configuration;

        private static readonly HashSet<string> AllowedMimeTypes = new(StringComparer.OrdinalIgnoreCase)
        {
            "application/pdf",
            "application/x-x509-ca-cert",
            "application/x-x509-user-cert",
            "application/x-pem-file",
            "application/pkix-cert",
            "application/pkcs8",
            "application/pkcs10",
            "image/png",
            "image/jpeg",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        };

        private static readonly HashSet<string> AllowedExtensions = new(StringComparer.OrdinalIgnoreCase)
        {
            ".pdf", ".pem", ".crt", ".cer", ".der", ".p12", ".pfx",
            ".png", ".jpg", ".jpeg", ".doc", ".docx"
        };

        private const long MaxFileSizeBytes = 52_428_800;
        private const int RetentionDays = 2555;

        private static readonly byte[] PdfMagic = { 0x25, 0x50, 0x44, 0x46 };
        private static readonly byte[] PngMagic = { 0x89, 0x50, 0x4E, 0x47 };
        private static readonly byte[] JpegMagic = { 0xFF, 0xD8, 0xFF };

        public SecureDocumentUploadService(
            ILogger<SecureDocumentUploadService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;
        }

        public async Task<DocumentUploadResult> UploadDocumentAsync(
            string applicationId, string fileName, string contentType,
            Stream fileStream, long fileSize)
        {
            var result = new DocumentUploadResult();

            try
            {
                if (fileSize > MaxFileSizeBytes)
                {
                    result.Message = $"File exceeds maximum size of {MaxFileSizeBytes / 1_048_576}MB";
                    return result;
                }

                var extension = Path.GetExtension(fileName)?.ToLower() ?? "";
                if (!AllowedExtensions.Contains(extension))
                {
                    result.Message = $"File extension '{extension}' is not allowed";
                    return result;
                }

                if (!AllowedMimeTypes.Contains(contentType))
                {
                    result.Message = $"Content type '{contentType}' is not allowed";
                    return result;
                }

                var magicValid = await ValidateMagicBytesAsync(fileStream, contentType);
                if (!magicValid)
                {
                    result.Message = "File content does not match declared content type";
                    return result;
                }

                fileStream.Position = 0;
                var fileHash = await ComputeFileHashAsync(fileStream);
                fileStream.Position = 0;

                var documentId = $"DOC-{Guid.NewGuid():N}".Substring(0, 32);
                var blobPath = $"bank-documents/{applicationId}/{documentId}/{fileName}";

                var scanResult = await ScanDocumentAsync(documentId, fileStream);

                result.Success = true;
                result.DocumentId = documentId;
                result.BlobStoragePath = blobPath;
                result.FileHash = fileHash;
                result.ScanStatus = scanResult.Status;
                result.Message = "Document uploaded successfully";

                _logger.LogInformation(
                    "Document uploaded: {DocumentId} for application {ApplicationId}, size={Size}, hash={Hash}",
                    documentId, applicationId, fileSize, fileHash);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Document upload failed for application {ApplicationId}", applicationId);
                result.Message = $"Upload failed: {ex.Message}";
            }

            return result;
        }

        public async Task<string> GenerateSignedUrlAsync(string documentId, int expiryMinutes = 15)
        {
            var expiry = DateTime.UtcNow.AddMinutes(expiryMinutes);
            var token = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32));
            var signedUrl = $"https://bank.korenet.cloud/api/onboard/documents/{documentId}/download?token={token}&expires={expiry:o}";

            await Task.CompletedTask;
            return signedUrl;
        }

        public async Task<DocumentScanResult> ScanDocumentAsync(string documentId, Stream fileStream)
        {
            var result = new DocumentScanResult();

            try
            {
                fileStream.Position = 0;
                var buffer = new byte[Math.Min(fileStream.Length, 8192)];
                var bytesRead = await fileStream.ReadAsync(buffer, 0, buffer.Length);

                var hasExecutable = ContainsExecutableSignatures(buffer, bytesRead);
                if (hasExecutable)
                {
                    result.Status = "threat_detected";
                    result.Details = "Executable content detected in file";
                    return result;
                }

                var hasScript = ContainsScriptContent(buffer, bytesRead);
                if (hasScript)
                {
                    result.Status = "suspicious";
                    result.Details = "Potential script content detected";
                    return result;
                }

                result.Status = "clean";
                result.Details = "No threats detected";
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Document scan failed for {DocumentId}", documentId);
                result.Status = "scan_failed";
                result.Details = ex.Message;
            }

            return result;
        }

        private async Task<bool> ValidateMagicBytesAsync(Stream fileStream, string contentType)
        {
            var buffer = new byte[8];
            fileStream.Position = 0;
            var bytesRead = await fileStream.ReadAsync(buffer, 0, buffer.Length);

            if (bytesRead < 3) return false;

            return contentType switch
            {
                "application/pdf" => StartsWithBytes(buffer, PdfMagic),
                "image/png" => StartsWithBytes(buffer, PngMagic),
                "image/jpeg" => StartsWithBytes(buffer, JpegMagic),
                _ => true
            };
        }

        private static bool StartsWithBytes(byte[] buffer, byte[] signature)
        {
            if (buffer.Length < signature.Length) return false;
            for (int i = 0; i < signature.Length; i++)
            {
                if (buffer[i] != signature[i]) return false;
            }
            return true;
        }

        private static async Task<string> ComputeFileHashAsync(Stream fileStream)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = await sha256.ComputeHashAsync(fileStream);
            return Convert.ToHexString(hashBytes).ToLower();
        }

        private static bool ContainsExecutableSignatures(byte[] buffer, int length)
        {
            if (length >= 2 && buffer[0] == 0x4D && buffer[1] == 0x5A) return true;
            if (length >= 4 && buffer[0] == 0x7F && buffer[1] == 0x45 &&
                buffer[2] == 0x4C && buffer[3] == 0x46) return true;
            return false;
        }

        private static bool ContainsScriptContent(byte[] buffer, int length)
        {
            var text = System.Text.Encoding.UTF8.GetString(buffer, 0, length).ToLower();
            return text.Contains("<script") || text.Contains("javascript:") ||
                   text.Contains("vbscript:") || text.Contains("powershell");
        }
    }
}
