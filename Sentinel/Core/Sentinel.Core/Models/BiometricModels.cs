using System.Text.Json;

namespace Sentinel.Core.Models;

public class BiometricEnrollmentRequest
{
    public required string UserId { get; set; }
    public required string BiometricType { get; set; }
    public required Dictionary<string, object> BiometricData { get; set; }
    public string? DeviceId { get; set; }
}

public class BiometricEnrollmentResult
{
    public bool Success { get; set; }
    public string? SovereignId { get; set; }
    public string? KoreId { get; set; }
    public BiometricEnrollmentRecord? EnrollmentRecord { get; set; }
    public required string Message { get; set; }
}

public class BiometricEnrollmentRecord
{
    public required string SovereignId { get; set; }
    public required string KoreId { get; set; }
    public required string UserId { get; set; }
    public required string BiometricType { get; set; }
    public required string TemplateHash { get; set; }
    public required EncryptedBiometricData EncryptedTemplate { get; set; }
    public DateTime EnrollmentTimestamp { get; set; }
    public string? EnrollmentDevice { get; set; }
    public required string PublicKey { get; set; }
    public required string Status { get; set; }
    public required BiometricMetadata Metadata { get; set; }
    public DateTime? RevocationTimestamp { get; set; }
    public string? RevocationReason { get; set; }
}

public class EncryptedBiometricData
{
    public required string Ciphertext { get; set; }
    public required string IV { get; set; }
    public required string Tag { get; set; }
    public required string Algorithm { get; set; }
    public required string KeyOwner { get; set; }
}

public class BiometricMetadata
{
    public required string TemplateVersion { get; set; }
    public double EnrollmentQuality { get; set; }
    public required string EncryptionAlgorithm { get; set; }
    public required string KeyDerivationFunction { get; set; }
    public int Iterations { get; set; }
}

public class BiometricVerificationRequest
{
    public required string UserId { get; set; }
    public required Dictionary<string, object> LiveBiometricData { get; set; }
    public double Threshold { get; set; } = 0.85;
}

public class BiometricVerificationResult
{
    public bool Verified { get; set; }
    public double Confidence { get; set; }
    public string? SovereignId { get; set; }
    public string? KoreId { get; set; }
    public required string Reason { get; set; }
    public BiometricEnrollmentRecord? MatchedTemplate { get; set; }
}

public class BiometricAuthenticationRequest
{
    public required string UserId { get; set; }
    public required Dictionary<string, object> LiveBiometricData { get; set; }
    public double Threshold { get; set; } = 0.85;
    public required string RequestedAction { get; set; }
    public Dictionary<string, object>? ActionMetadata { get; set; }
}

public class BiometricAuthenticationResult
{
    public bool Authenticated { get; set; }
    public double Confidence { get; set; }
    public string? SovereignId { get; set; }
    public string? KoreId { get; set; }
    public string? AuthToken { get; set; }
    public DateTime? TokenExpiry { get; set; }
    public required string Message { get; set; }
}

public enum BiometricType
{
    Facial,
    Iris,
    Voice,
    PalmVein,
    Fingerprint,
    Behavioral
}

public class LivenessDetectionResult
{
    public bool IsLive { get; set; }
    public double ConfidenceScore { get; set; }
    public string DetectionMethod { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
}

public class AntiSpoofingResult
{
    public bool IsDeepfake { get; set; }
    public double ConfidenceScore { get; set; }
    public string DetectionMethod { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
}

public class ContinuousAuthResult
{
    public string SessionId { get; set; } = string.Empty;
    public bool AuthenticationMaintained { get; set; }
    public double ConfidenceScore { get; set; }
    public DateTime Timestamp { get; set; }
    public bool RequiresStepUp { get; set; }
}

public class BehavioralBiometricData
{
    public string DeviceId { get; set; } = string.Empty;
    public string TypingPattern { get; set; } = string.Empty;
    public string MouseMovement { get; set; } = string.Empty;
    public double TypingSpeed { get; set; }
    public double MouseVelocity { get; set; }
    public List<KeystrokeDynamics> KeystrokeDynamics { get; set; } = new();
}

public class KeystrokeDynamics
{
    public string Key { get; set; } = string.Empty;
    public long DwellTime { get; set; }
    public long FlightTime { get; set; }
}

public class MultiModalBiometricData
{
    public byte[]? FacialData { get; set; }
    public byte[]? IrisData { get; set; }
    public byte[]? VoiceData { get; set; }
    public byte[]? PalmVeinData { get; set; }
    public BehavioralBiometricData? BehavioralData { get; set; }
}

public class BiometricData
{
    public string UserId { get; set; } = string.Empty;
    public string BiometricType { get; set; } = string.Empty;
    public byte[] Data { get; set; } = Array.Empty<byte>();
    public string DeviceId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
}
