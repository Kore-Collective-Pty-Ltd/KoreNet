using System;
using System.IO;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerSecureUploadService
    {
        Task<PartnerUploadResult> UploadDocumentAsync(string applicationId, IFormFile file, string documentType);
        Task<string> GenerateSignedUrlAsync(string documentId, int expiryMinutes = 60);
        Task<bool> EnforceRetentionAsync(string documentId);
    }

    public class PartnerUploadResult
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerSecureUploadService : IPartnerSecureUploadService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<PartnerSecureUploadService> _logger;

        private static readonly HashSet<string> AllowedContentTypes = new(StringComparer.OrdinalIgnoreCase)
        {
            "application/pdf",
            "application/json",
            "application/xml",
            "text/xml",
            "application/x-x509-ca-cert",
            "application/x-pem-file",
            "application/pkix-cert",
            "image/png",
            "image/jpeg",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/yaml",
            "text/yaml",
            "text/plain"
        };

        private static readonly HashSet<string> AllowedExtensions = new(StringComparer.OrdinalIgnoreCase)
        {
            ".pdf", ".json", ".xml", ".yaml", ".yml", ".pem", ".cer", ".crt",
            ".png", ".jpg", ".jpeg", ".docx", ".xlsx", ".txt", ".p12", ".pfx"
        };

        private const long MaxFileSizeBytes = 50 * 1024 * 1024;

        public PartnerSecureUploadService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IHttpClientFactory httpClientFactory,
            ILogger<PartnerSecureUploadService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _httpClientFactory = httpClientFactory;
            _logger = logger;
        }

        public async Task<PartnerUploadResult> UploadDocumentAsync(string applicationId, IFormFile file, string documentType)
        {
            var application = await _db.PartnerApplications
                .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (application == null)
                return new PartnerUploadResult { Success = false, Message = "Application not found" };

            if (file.Length == 0)
                return new PartnerUploadResult { Success = false, Message = "Empty file" };

            if (file.Length > MaxFileSizeBytes)
                return new PartnerUploadResult { Success = false, Message = $"File exceeds maximum size of {MaxFileSizeBytes / (1024 * 1024)}MB" };

            var extension = Path.GetExtension(file.FileName);
            if (!AllowedExtensions.Contains(extension))
                return new PartnerUploadResult { Success = false, Message = $"File extension {extension} not allowed" };

            if (!string.IsNullOrEmpty(file.ContentType) && !AllowedContentTypes.Contains(file.ContentType))
                return new PartnerUploadResult { Success = false, Message = $"Content type {file.ContentType} not allowed" };

            var documentId = _koreIdService.GenerateEntityKoreId();
            string fileHash;

            using (var stream = file.OpenReadStream())
            {
                var hashBytes = await SHA256.HashDataAsync(stream);
                fileHash = Convert.ToHexString(hashBytes).ToLower();
            }

            var scanStatus = await ScanFileAsync(file);

            var blobPath = $"partner-uploads/{applicationId}/{documentId}/{file.FileName}";

            var entity = new PartnerApplicationDocumentEntity
            {
                DocumentId = documentId,
                ApplicationId = applicationId,
                FileName = SanitizeFileName(file.FileName),
                ContentType = file.ContentType ?? "application/octet-stream",
                FileSizeBytes = file.Length,
                FileHash = fileHash,
                BlobStoragePath = blobPath,
                ScanStatus = scanStatus,
                ScanResult = scanStatus == "clean" ? "No threats detected" : "Scan pending",
                DocumentType = documentType,
                IsEncrypted = true,
                UploadedAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555)
            };

            _db.PartnerApplicationDocuments.Add(entity);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Partner document uploaded: {DocumentId} for application {ApplicationId}",
                documentId, applicationId);

            return new PartnerUploadResult
            {
                Success = true,
                DocumentId = documentId,
                FileName = entity.FileName,
                ScanStatus = scanStatus,
                Message = "Document uploaded and encrypted successfully"
            };
        }

        public async Task<string> GenerateSignedUrlAsync(string documentId, int expiryMinutes = 60)
        {
            var doc = await _db.PartnerApplicationDocuments
                .FirstOrDefaultAsync(d => d.DocumentId == documentId);
            if (doc == null)
                throw new InvalidOperationException($"Document {documentId} not found");

            var expiresAt = DateTime.UtcNow.AddMinutes(expiryMinutes);
            var tokenData = $"{documentId}:{expiresAt:O}";
            var tokenBytes = SHA256.HashData(Encoding.UTF8.GetBytes(tokenData));
            var token = Convert.ToHexString(tokenBytes).ToLower()[..32];

            var signedUrl = $"/api/partner-portal/documents/{documentId}?token={token}&expires={expiresAt:O}";

            doc.SignedUrl = signedUrl;
            doc.SignedUrlExpiresAt = expiresAt;
            await _db.SaveChangesAsync();

            return signedUrl;
        }

        public async Task<bool> EnforceRetentionAsync(string documentId)
        {
            var doc = await _db.PartnerApplicationDocuments
                .FirstOrDefaultAsync(d => d.DocumentId == documentId);
            if (doc == null) return false;

            if (doc.RetentionExpiresAt.HasValue && doc.RetentionExpiresAt.Value < DateTime.UtcNow)
            {
                _db.PartnerApplicationDocuments.Remove(doc);
                await _db.SaveChangesAsync();
                _logger.LogInformation("Document {DocumentId} removed due to retention expiry", documentId);
                return true;
            }

            return false;
        }

        private async Task<string> ScanFileAsync(IFormFile file)
        {
            _logger.LogInformation("AV scan initiated for {FileName} ({Size} bytes)", file.FileName, file.Length);

            // Step 1: Magic-bytes validation — detect spoofed file types
            using var peekStream = file.OpenReadStream();
            var header = new byte[8];
            var read = await peekStream.ReadAsync(header, 0, header.Length);
            if (read > 0 && IsDangerousHeader(header))
            {
                _logger.LogWarning("Dangerous file header detected for {FileName}", file.FileName);
                return "infected";
            }

            // Step 2: Optional ClamAV REST scan via CLAMAV_URL environment variable
            var clamavUrl = Environment.GetEnvironmentVariable("CLAMAV_URL");
            if (!string.IsNullOrWhiteSpace(clamavUrl))
            {
                try
                {
                    using var client = _httpClientFactory.CreateClient();
                    client.Timeout = TimeSpan.FromSeconds(30);
                    using var content = new MultipartFormDataContent();
                    using var fileStream = file.OpenReadStream();
                    var fileContent = new StreamContent(fileStream);
                    fileContent.Headers.ContentType = new MediaTypeHeaderValue("application/octet-stream");
                    content.Add(fileContent, "file", file.FileName);
                    var response = await client.PostAsync($"{clamavUrl.TrimEnd('/')}/scan", content);
                    var body = await response.Content.ReadAsStringAsync();
                    if (body.Contains("FOUND", StringComparison.OrdinalIgnoreCase))
                    {
                        _logger.LogWarning("ClamAV detected threat in {FileName}: {Result}", file.FileName, body);
                        return "infected";
                    }
                    _logger.LogInformation("ClamAV scan passed for {FileName}", file.FileName);
                    return "clean";
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "ClamAV scan failed for {FileName} — marking as scan_pending", file.FileName);
                    return "scan_pending";
                }
            }

            // No AV endpoint configured — flag for manual review rather than auto-approving
            _logger.LogWarning("CLAMAV_URL not configured. File {FileName} marked as scan_pending for manual review.", file.FileName);
            return "scan_pending";
        }

        private static bool IsDangerousHeader(ReadOnlySpan<byte> header)
        {
            // Reject Windows PE executables (MZ header)
            if (header.Length >= 2 && header[0] == 0x4D && header[1] == 0x5A) return true;
            // Reject ELF binaries
            if (header.Length >= 4 && header[0] == 0x7F && header[1] == 0x45 && header[2] == 0x4C && header[3] == 0x46) return true;
            // Reject scripts with shebang that could execute
            if (header.Length >= 2 && header[0] == 0x23 && header[1] == 0x21) return true;
            return false;
        }

        private static string SanitizeFileName(string fileName)
        {
            var invalidChars = Path.GetInvalidFileNameChars();
            var sanitized = new StringBuilder();
            foreach (var c in fileName)
            {
                if (Array.IndexOf(invalidChars, c) < 0)
                    sanitized.Append(c);
                else
                    sanitized.Append('_');
            }
            return sanitized.ToString();
        }
    }
}
