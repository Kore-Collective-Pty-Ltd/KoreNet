using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class KoreIDClient : BaseKoreNetClient, IKoreIDClient
    {
        public KoreIDClient(
            HttpClient httpClient,
            ILogger<KoreIDClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<KoreIDDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting KoreID dashboard");
            var result = await GetAsync<KoreIDDashboard>("/koreid/dashboard", ct);
            return result ?? new KoreIDDashboard { LastUpdated = DateTime.UtcNow };
        }

        public async Task<KoreIdentity> GetIdentityAsync(string koreId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting identity {KoreId}", koreId);
            var result = await GetAsync<KoreIdentity>($"/koreid/identities/{koreId}", ct);
            return result ?? new KoreIdentity { KoreId = koreId, Status = "UNKNOWN" };
        }

        public async Task<KoreIdentity> CreateIdentityAsync(CreateIdentityRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Creating identity for {DisplayName}", request.DisplayName);
            var result = await PostAsync<CreateIdentityRequest, KoreIdentity>("/koreid/identities", request, ct);
            return result ?? new KoreIdentity { DisplayName = request.DisplayName, Status = "FAILED" };
        }

        public async Task<KoreIdentity> UpdateIdentityAsync(string koreId, UpdateIdentityRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Updating identity {KoreId}", koreId);
            var result = await PutAsync<UpdateIdentityRequest, KoreIdentity>($"/koreid/identities/{koreId}", request, ct);
            return result ?? new KoreIdentity { KoreId = koreId, Status = "FAILED" };
        }

        public async Task<IdentityVerificationResult> VerifyIdentityAsync(string koreId, CancellationToken ct = default)
        {
            Logger.LogInformation("Verifying identity {KoreId}", koreId);
            var result = await PostAsync<object, IdentityVerificationResult>($"/koreid/identities/{koreId}/verify", new { }, ct);
            return result ?? new IdentityVerificationResult { Success = false, KoreId = koreId, ErrorMessage = "Verification failed" };
        }

        public async Task<List<KoreIdentity>> SearchIdentitiesAsync(IdentitySearchQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Searching identities");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.DisplayName)) queryParams.Add($"displayName={query.DisplayName}");
            if (!string.IsNullOrEmpty(query.Email)) queryParams.Add($"email={query.Email}");
            if (!string.IsNullOrEmpty(query.EntityType)) queryParams.Add($"entityType={query.EntityType}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            if (!string.IsNullOrEmpty(query.Jurisdiction)) queryParams.Add($"jurisdiction={query.Jurisdiction}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<KoreIdentity>>($"/koreid/identities{queryString}", ct);
            return result ?? new List<KoreIdentity>();
        }

        public async Task<KYCStatus> GetKYCStatusAsync(string koreId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting KYC status for {KoreId}", koreId);
            var result = await GetAsync<KYCStatus>($"/koreid/identities/{koreId}/kyc", ct);
            return result ?? new KYCStatus { Status = "UNKNOWN" };
        }

        public async Task<KYCResult> SubmitKYCAsync(string koreId, KYCSubmission submission, CancellationToken ct = default)
        {
            Logger.LogInformation("Submitting KYC for {KoreId}", koreId);
            var result = await PostAsync<KYCSubmission, KYCResult>($"/koreid/identities/{koreId}/kyc", submission, ct);
            return result ?? new KYCResult { Success = false, KoreId = koreId, ErrorMessage = "KYC submission failed" };
        }

        public async Task<List<IdentityDocument>> GetDocumentsAsync(string koreId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting documents for {KoreId}", koreId);
            var result = await GetAsync<List<IdentityDocument>>($"/koreid/identities/{koreId}/documents", ct);
            return result ?? new List<IdentityDocument>();
        }

        public async Task<DocumentUploadResult> UploadDocumentAsync(string koreId, DocumentUploadRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Uploading document for {KoreId}", koreId);
            var result = await PostAsync<DocumentUploadRequest, DocumentUploadResult>($"/koreid/identities/{koreId}/documents", request, ct);
            return result ?? new DocumentUploadResult { Success = false, ErrorMessage = "Document upload failed" };
        }

        public async Task<BiometricStatus> GetBiometricStatusAsync(string koreId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting biometric status for {KoreId}", koreId);
            var result = await GetAsync<BiometricStatus>($"/koreid/identities/{koreId}/biometrics", ct);
            return result ?? new BiometricStatus { IsEnrolled = false, IsVerified = false };
        }

        public async Task<BiometricResult> VerifyBiometricAsync(string koreId, BiometricVerificationRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Verifying biometric for {KoreId}", koreId);
            var result = await PostAsync<BiometricVerificationRequest, BiometricResult>($"/koreid/identities/{koreId}/biometrics/verify", request, ct);
            return result ?? new BiometricResult { Success = false, ErrorMessage = "Biometric verification failed" };
        }

        public async Task<string> GenerateKoreIdAsync(string entityType, CancellationToken ct = default)
        {
            Logger.LogInformation("Generating KoreID for entity type {EntityType}", entityType);
            var result = await PostAsync<object, GenerateKoreIdResponse>("/koreid/generate", new { entityType }, ct);
            return result?.KoreId ?? string.Empty;
        }

        private class GenerateKoreIdResponse
        {
            public string KoreId { get; set; } = string.Empty;
        }
    }
}
