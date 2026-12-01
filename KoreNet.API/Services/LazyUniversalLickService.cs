using Common.Fabric.Models;
using Common.Fabric.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Services;

public sealed class LazyUniversalLickService : IUniversalLickService
{
    private readonly IServiceProvider _serviceProvider;

    public LazyUniversalLickService(IServiceProvider serviceProvider)
    {
        _serviceProvider = serviceProvider;
    }

    private UniversalLickService Inner =>
        _serviceProvider.GetRequiredService<UniversalLickService>();

    public Task<LickSignatureResult> GenerateLickSignatureAsync(
        string payload,
        string signerId,
        CancellationToken ct = default) =>
        Inner.GenerateLickSignatureAsync(payload, signerId, ct);

    public Task<LickValidationResult> ValidateLickSignatureAsync(
        string payload,
        string signature,
        string signerId,
        CancellationToken ct = default) =>
        Inner.ValidateLickSignatureAsync(payload, signature, signerId, ct);

    public Task<LickKeyRotationResult> RotateLickKeysAsync(string keyDomain, CancellationToken ct = default) =>
        Inner.RotateLickKeysAsync(keyDomain, ct);

    public Task<MultiSigValidationResult> ValidateMultiSignatureAsync(
        List<LickSignature> signatures,
        int threshold,
        CancellationToken ct = default) =>
        Inner.ValidateMultiSignatureAsync(signatures, threshold, ct);

    public Task<MultiSigValidationResult> ValidateEscrowReleaseSignaturesAsync(
        string escrowId,
        List<LickSignature> signatures,
        int threshold,
        CancellationToken ct = default) =>
        Inner.ValidateEscrowReleaseSignaturesAsync(escrowId, signatures, threshold, ct);

    public Task<EscrowSignatureResult> GenerateEscrowSignatureAsync(
        string escrowId,
        string operation,
        string signerId,
        CancellationToken ct = default) =>
        Inner.GenerateEscrowSignatureAsync(escrowId, operation, signerId, ct);

    public Task<bool> ValidateEscrowAuthenticationAsync(
        string escrowId,
        List<string> signerIds,
        CancellationToken ct = default) =>
        Inner.ValidateEscrowAuthenticationAsync(escrowId, signerIds, ct);
}