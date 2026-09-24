using KorePraetor.Module.Models;

namespace KorePraetor.Module.Services;

public interface IPraetorService
{
    /// <summary>
    /// Validate an authority envelope via LICK + Sentinel evidence check.
    /// Returns the validated envelope or throws on failure.
    /// Emits ControlPlaneEvent and KorePulse signal.
    /// </summary>
    Task<AuthorityEnvelope> ValidateAuthorityEnvelopeAsync(AuthorityEnvelope envelope, CancellationToken ct = default);

    /// <summary>
    /// Signal a duress state transition. Requires a LICK-signed AuthorityEnvelope.
    /// Fail closed: any validation failure halts the transition and emits HALT_ISSUED.
    /// </summary>
    Task<PraetorStatus> SignalDuressAsync(DuressSignalRequest request, CancellationToken ct = default);

    /// <summary>Get current Praetor status including duress state and allowed transitions.</summary>
    Task<PraetorStatus> GetStatusAsync(CancellationToken ct = default);
}
