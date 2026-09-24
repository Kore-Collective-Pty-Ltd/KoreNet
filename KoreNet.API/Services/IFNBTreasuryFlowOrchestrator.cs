using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public sealed class FnbAccountBindingException : Exception
    {
        public FnbAccountBindingException(string message) : base(message) { }
    }

    /// <summary>
    /// FNB transport authentication material has not been provisioned yet. This is a
    /// dependency-readiness condition owned by the bank, not a caller error.
    /// </summary>
    public sealed class FnbTransportNotProvisionedException : Exception
    {
        public FnbTransportNotProvisionedException(string message) : base(message) { }
    }

    /// <summary>
    /// Sequences the two-leg FNB internal book transfer:
    ///   Leg 1 — KoreNet Vault  →  FNB Treasury Account (vault-to-account)
    ///   Leg 2 — FNB Treasury Account  →  FNB Corporate Account (account-to-account)
    ///
    /// Both legs are same-bank (FNB) internal transfers that settle T+0.
    /// On Leg 2 failure the orchestrator automatically reverses Leg 1.
    /// </summary>
    public interface IFNBTreasuryFlowOrchestrator
    {
        Task<FnbTreasuryFlowResult> ExecuteVaultToTreasuryToCorporateAsync(
            FnbTreasuryFlowRequest request,
            CancellationToken cancellationToken = default);

        Task<FnbTreasuryFlowResult> ExecuteBoundVaultToTreasuryToCorporateAsync(
            FnbBoundTreasuryFlowRequest request,
            CancellationToken cancellationToken = default);
    }
}
