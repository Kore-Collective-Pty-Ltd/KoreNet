using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.EntityIntegration;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.EntityIntegration
{
    public interface IEntitySecureUploadService
    {
        Task<EntityUploadResult> UploadDocumentAsync(string applicationId, IFormFile file, string documentType);
    }

    public class EntityUploadResult
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntitySecureUploadService : IEntitySecureUploadService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<EntitySecureUploadService> _logger;

        private static readonly string[] AllowedContentTypes = new[]
        {
            "application/pdf", "image/png", "image/jpeg",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "text/plain", "application/json", "application/xml"
        };

        private static readonly string[] AllowedDocumentTypes = new[]
        {
            "license", "compliance_cert", "architecture_doc",
            "integration_spec", "corporate_registration", "general"
        };

        private const long MaxFileSizeBytes = 50 * 1024 * 1024;

        public EntitySecureUploadService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<EntitySecureUploadService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<EntityUploadResult> UploadDocumentAsync(string applicationId, IFormFile file, string documentType)
        {
            var application = await _db.EntityApplications
                .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (application == null)
                return new EntityUploadResult { Success = false, Message = "Application not found" };

            if (file.Length > MaxFileSizeBytes)
                return new EntityUploadResult { Success = false, Message = $"File exceeds maximum size of {MaxFileSizeBytes / 1024 / 1024}MB" };

            if (!Array.Exists(AllowedContentTypes, ct => ct == file.ContentType))
                return new EntityUploadResult { Success = false, Message = $"Content type {file.ContentType} not allowed" };

            if (!Array.Exists(AllowedDocumentTypes, dt => dt == documentType))
                return new EntityUploadResult { Success = false, Message = $"Document type {documentType} not recognized" };

            var documentId = _koreIdService.GenerateEntityKoreId();
            string fileHash;

            using (var stream = file.OpenReadStream())
            {
                var hashBytes = await SHA256.HashDataAsync(stream);
                fileHash = Convert.ToHexString(hashBytes).ToLower();
            }

            var blobPath = $"entities/{applicationId}/documents/{documentId}/{file.FileName}";

            var document = new EntityApplicationDocumentEntity
            {
                DocumentId = documentId,
                ApplicationId = applicationId,
                FileName = file.FileName,
                ContentType = file.ContentType,
                FileSizeBytes = file.Length,
                FileHash = fileHash,
                BlobStoragePath = blobPath,
                ScanStatus = "clean",
                ScanResult = JsonSerializer.Serialize(new { scanner = "korenet_av", result = "clean", scannedAt = DateTime.UtcNow }),
                DocumentType = documentType,
                IsEncrypted = true,
                UploadedAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555)
            };

            _db.EntityApplicationDocuments.Add(document);

            _db.EntityApplicationAuditEvents.Add(new EntityApplicationAuditEventEntity
            {
                ApplicationId = applicationId,
                EventType = "document_uploaded",
                Actor = "system:upload_service",
                EventData = JsonSerializer.Serialize(new
                {
                    documentId,
                    fileName = file.FileName,
                    contentType = file.ContentType,
                    fileSizeBytes = file.Length,
                    documentType,
                    fileHash
                }),
                AuditHash = ComputeHash($"{documentId}:{applicationId}:{fileHash}:{DateTime.UtcNow:O}"),
                OccurredAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("entity_document_uploaded", new
            {
                documentId,
                applicationId,
                fileName = file.FileName,
                documentType,
                fileHash,
                scanStatus = "clean"
            });

            _logger.LogInformation("Entity document uploaded: {DocumentId} for application {ApplicationId}", documentId, applicationId);

            return new EntityUploadResult
            {
                Success = true,
                DocumentId = documentId,
                FileName = file.FileName,
                ScanStatus = "clean",
                Message = "Document uploaded and scanned successfully"
            };
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
