using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface ISovereignBiometricService
{
    Task<BiometricEnrollmentResult> EnrollBiometricTemplateAsync(BiometricEnrollmentRequest request);
    
    Task<BiometricVerificationResult> VerifyBiometricAsync(BiometricVerificationRequest request);
    
    Task<BiometricEnrollmentRecord?> GetBiometricRecordAsync(string sovereignId);
    
    Task<List<BiometricEnrollmentRecord>> GetUserBiometricRecordsAsync(string userId);
    
    Task<VaultOperationResult> RevokeBiometricEnrollmentAsync(string sovereignId, string reason);
}
