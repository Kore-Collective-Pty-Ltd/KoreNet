using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IKoreIDClient
    {
        Task<KoreIDDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<KoreIdentity> GetIdentityAsync(string koreId, CancellationToken ct = default);
        Task<KoreIdentity> CreateIdentityAsync(CreateIdentityRequest request, CancellationToken ct = default);
        Task<KoreIdentity> UpdateIdentityAsync(string koreId, UpdateIdentityRequest request, CancellationToken ct = default);
        Task<IdentityVerificationResult> VerifyIdentityAsync(string koreId, CancellationToken ct = default);
        Task<List<KoreIdentity>> SearchIdentitiesAsync(IdentitySearchQuery query, CancellationToken ct = default);
        Task<KYCStatus> GetKYCStatusAsync(string koreId, CancellationToken ct = default);
        Task<KYCResult> SubmitKYCAsync(string koreId, KYCSubmission submission, CancellationToken ct = default);
        Task<List<IdentityDocument>> GetDocumentsAsync(string koreId, CancellationToken ct = default);
        Task<DocumentUploadResult> UploadDocumentAsync(string koreId, DocumentUploadRequest request, CancellationToken ct = default);
        Task<BiometricStatus> GetBiometricStatusAsync(string koreId, CancellationToken ct = default);
        Task<BiometricResult> VerifyBiometricAsync(string koreId, BiometricVerificationRequest request, CancellationToken ct = default);
        Task<string> GenerateKoreIdAsync(string entityType, CancellationToken ct = default);
    }

    public class KoreIDDashboard
    {
        public int TotalIdentities { get; set; }
        public int VerifiedIdentities { get; set; }
        public int PendingVerifications { get; set; }
        public int KYCPending { get; set; }
        public int KYCApproved { get; set; }
        public int KYCRejected { get; set; }
        public List<KoreIdentity> RecentIdentities { get; set; } = new();
        public IdentityMetrics Metrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class IdentityMetrics
    {
        public int IdentitiesCreatedToday { get; set; }
        public int VerificationsCompletedToday { get; set; }
        public double AverageVerificationTime { get; set; }
        public double VerificationSuccessRate { get; set; }
        public Dictionary<string, int> IdentitiesByType { get; set; } = new();
    }

    public class KoreIdentity
    {
        public string KoreId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? VerifiedAt { get; set; }
        public KYCStatus KYCStatus { get; set; } = new();
        public BiometricStatus BiometricStatus { get; set; } = new();
        public List<string> LinkedVaults { get; set; } = new();
        public List<string> LinkedWallets { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class CreateIdentityRequest
    {
        public string EntityType { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Phone { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class UpdateIdentityRequest
    {
        public string? DisplayName { get; set; }
        public string? Email { get; set; }
        public string? Phone { get; set; }
        public string? Jurisdiction { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class IdentityVerificationResult
    {
        public bool Success { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public double VerificationScore { get; set; }
        public List<VerificationCheck> Checks { get; set; } = new();
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class VerificationCheck
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Score { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class IdentitySearchQuery
    {
        public string? DisplayName { get; set; }
        public string? Email { get; set; }
        public string? EntityType { get; set; }
        public string? Status { get; set; }
        public string? Jurisdiction { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class KYCStatus
    {
        public string Status { get; set; } = string.Empty;
        public string Level { get; set; } = string.Empty;
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ApprovedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public List<string> RequiredDocuments { get; set; } = new();
        public List<string> SubmittedDocuments { get; set; } = new();
        public List<string> MissingDocuments { get; set; } = new();
        public string RejectionReason { get; set; } = string.Empty;
    }

    public class KYCSubmission
    {
        public string Level { get; set; } = string.Empty;
        public List<string> DocumentIds { get; set; } = new();
        public Dictionary<string, object> AdditionalInfo { get; set; } = new();
    }

    public class KYCResult
    {
        public bool Success { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SubmissionId { get; set; } = string.Empty;
        public DateTime SubmittedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class IdentityDocument
    {
        public string DocumentId { get; set; } = string.Empty;
        public string DocumentType { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime UploadedAt { get; set; }
        public DateTime? VerifiedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string Hash { get; set; } = string.Empty;
    }

    public class DocumentUploadRequest
    {
        public string DocumentType { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ContentType { get; set; } = string.Empty;
        public byte[] Content { get; set; } = Array.Empty<byte>();
        public DateTime? ExpiresAt { get; set; }
    }

    public class DocumentUploadResult
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public DateTime UploadedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class BiometricStatus
    {
        public bool IsEnrolled { get; set; }
        public bool IsVerified { get; set; }
        public List<string> EnrolledTypes { get; set; } = new();
        public DateTime? EnrolledAt { get; set; }
        public DateTime? LastVerifiedAt { get; set; }
        public double ConfidenceScore { get; set; }
    }

    public class BiometricVerificationRequest
    {
        public string BiometricType { get; set; } = string.Empty;
        public byte[] BiometricData { get; set; } = Array.Empty<byte>();
        public string DataFormat { get; set; } = string.Empty;
    }

    public class BiometricResult
    {
        public bool Success { get; set; }
        public bool IsMatch { get; set; }
        public double ConfidenceScore { get; set; }
        public string BiometricType { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
