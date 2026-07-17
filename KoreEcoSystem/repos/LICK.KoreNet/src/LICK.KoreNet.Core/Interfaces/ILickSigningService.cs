using LICK.KoreNet.Core.Models;

namespace LICK.KoreNet.Core.Interfaces;

public interface ILickSigningService
{
    Task<SignResponse> SignAsync(SignRequest request, CancellationToken cancellationToken = default);
    Task<VerifyResponse> VerifyAsync(VerifyRequest request, CancellationToken cancellationToken = default);
    Task<KeyRotateResponse> RotateKeyAsync(KeyRotateRequest request, CancellationToken cancellationToken = default);
}
