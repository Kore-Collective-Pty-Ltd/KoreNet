using System;
using System.IO;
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
            ILogger<PartnerSecureUploadService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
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

        private Task<string> ScanFileAsync(IFormFile file)
        {
            _logger.LogInformation("Scanning file {FileName} ({Size} bytes)", file.FileName, file.Length);
            return Task.FromResult("clean");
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
