using Microsoft.Extensions.Logging;

namespace KoreQuantum.Module.Services;

/// <summary>
/// Fail-closed containment for the unbound Quantum service. The previously
/// simulated crypto and telemetry were not authenticated provider results.
/// Do not re-enable individual capabilities until their provider, identity,
/// lifecycle, and evidence contracts have been reviewed and tested.
/// </summary>
public class QuantumService : IQuantumService
{
    private const string UnavailableReason =
        "Quantum capability unavailable: authenticated provider and evidence binding required.";
    private readonly ILogger<QuantumService> _logger;

    public QuantumService(ILogger<QuantumService> logger)
    {
        _logger = logger;
    }

    private Task<T> Unavailable<T>(string operation)
    {
        _logger.LogWarning("Quantum operation {Operation} blocked: provider binding unverified", operation);
        return Task.FromException<T>(new NotSupportedException(UnavailableReason));
    }

    public Task<QuantumHandshakeResult> InitiateHandshakeAsync(QuantumHandshakeRequest request)
        => Unavailable<QuantumHandshakeResult>(nameof(InitiateHandshakeAsync));

    public Task<QuantumKeyPair> GenerateQuantumKeyPairAsync(KeyGenerationRequest request)
        => Unavailable<QuantumKeyPair>(nameof(GenerateQuantumKeyPairAsync));

    public Task<QuantumEncryptionResult> EncryptWithQuantumKeyAsync(QuantumEncryptionRequest request)
        => Unavailable<QuantumEncryptionResult>(nameof(EncryptWithQuantumKeyAsync));

    public Task<QuantumDecryptionResult> DecryptWithQuantumKeyAsync(QuantumDecryptionRequest request)
        => Unavailable<QuantumDecryptionResult>(nameof(DecryptWithQuantumKeyAsync));

    public Task<QuantumSignature> SignWithQuantumKeyAsync(QuantumSigningRequest request)
        => Unavailable<QuantumSignature>(nameof(SignWithQuantumKeyAsync));

    public Task<bool> VerifyQuantumSignatureAsync(QuantumVerificationRequest request)
    {
        _logger.LogWarning("Quantum signature verification rejected: authenticated verifier unavailable");
        return Task.FromResult(false);
    }

    public Task<QuantumChannelStatus> GetChannelStatusAsync(string channelId)
        => Unavailable<QuantumChannelStatus>(nameof(GetChannelStatusAsync));

    public Task<IEnumerable<QuantumChannel>> GetActiveChannelsAsync()
        => Unavailable<IEnumerable<QuantumChannel>>(nameof(GetActiveChannelsAsync));

    public Task<bool> CloseChannelAsync(string channelId)
        => Unavailable<bool>(nameof(CloseChannelAsync));

    public Task<QuantumEntropyResult> GetQuantumEntropyAsync(int bytes)
        => Unavailable<QuantumEntropyResult>(nameof(GetQuantumEntropyAsync));

    public Task<QuantumKeyDistributionResult> DistributeKeyAsync(KeyDistributionRequest request)
        => Unavailable<QuantumKeyDistributionResult>(nameof(DistributeKeyAsync));

    public Task<QuantumSecurityReport> GetSecurityReportAsync()
        => Unavailable<QuantumSecurityReport>(nameof(GetSecurityReportAsync));

    public Task<IEnumerable<QuantumNode>> GetQuantumNodesAsync()
        => Unavailable<IEnumerable<QuantumNode>>(nameof(GetQuantumNodesAsync));

    public Task<bool> RegisterQuantumNodeAsync(QuantumNodeRegistration registration)
        => Unavailable<bool>(nameof(RegisterQuantumNodeAsync));
}
