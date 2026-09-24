namespace KoreNet.WCF.Infrastructure;

public interface ILickAuthenticationService
{
    Task<bool> ValidateSignatureAsync(string signature, string timestamp, string payload);
    
    Task<(string signature, string timestamp)> GenerateSignatureAsync(string payload);
    
    Task<bool> ValidateWithTimestampCheckAsync(string signature, string timestamp, string payload, int maxAgeSeconds = 300);
}
