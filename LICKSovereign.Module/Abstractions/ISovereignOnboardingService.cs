using LICKSovereign.Module.Models;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Abstractions
{
    public interface ISovereignOnboardingService
    {
        Task<SovereignRegistrationResponse> RegisterSovereignAsync(SovereignRegistrationRequest request);
        Task<CertificateHealthResponse> GetCertificateHealthAsync(string sovereignId);
        Task<HeartbeatResponse> GetHeartbeatAsync(string sovereignId);
        Task<SettlementTestResponse> ProcessSettlementTestAsync(SettlementTestRequest request);
        Task<JwtRevocationCheckResponse> CheckJwtRevocationAsync(JwtRevocationCheckRequest request);
        Task<SLAMetrics> GetSLAMetricsAsync(string sovereignId, DateTime? startDate, DateTime? endDate);
        Task<bool> ValidateDocumentsAsync(string sovereignId, List<SovereignDocument> documents);
        Task<bool> RenewCertificateAsync(string sovereignId);
    }

    public interface ICertificateAutomationService
    {
        Task<CertificateInfo> IssueCertificateAsync(string sovereignId, CertificateConfiguration config);
        Task<CertificateHealthResponse> CheckCertificateHealthAsync(string certificateId);
        Task<bool> RenewCertificateAsync(string certificateId);
        Task<bool> RevokeCertificateAsync(string certificateId, string reason);
        Task<bool> ValidateOcspAsync(string certificateId);
        Task PushCertificateToNodesAsync(string certificateId, List<string> nodeUrls);
    }

    public interface ISLATrackingService
    {
        Task RecordRequestAsync(string sovereignId, string endpoint, long responseTimeMs, bool success);
        Task<SLAMetrics> GetMetricsAsync(string sovereignId, DateTime startDate, DateTime endDate);
        Task<List<SLAViolation>> GetViolationsAsync(string sovereignId, DateTime startDate, DateTime endDate);
        Task CreateTicketForViolationAsync(SLAViolation violation);
        Task<bool> CheckSLAComplianceAsync(string sovereignId, long responseTimeMs);
    }

    public interface IPostmanGeneratorService
    {
        Task<PostmanCollection> GenerateCollectionAsync(string sovereignDomain);
        Task<PostmanEnvironment> GenerateEnvironmentAsync(string sovereignDomain, string jwtToken, string jwksUrl);
        Task<string> ExportCollectionAsync(PostmanCollection collection);
        Task<string> ExportEnvironmentAsync(PostmanEnvironment environment);
    }

    public interface IJwtRevocationService
    {
        Task<bool> CheckCRLAsync(string token);
        Task<bool> CheckOCSPAsync(string token);
        Task<bool> CheckBlacklistAsync(string token);
        Task AddToBlacklistAsync(string token, string reason);
        Task RemoveFromBlacklistAsync(string token);
    }

    public interface IDocumentValidationService
    {
        Task<bool> ValidateDocumentAsync(SovereignDocument document, string documentType);
        Task<List<string>> GetRequiredDocumentsAsync();
        Task<bool> VerifyDocumentHashAsync(string documentId, string expectedHash);
        Task<string> CalculateDocumentHashAsync(byte[] documentData);
    }
}
