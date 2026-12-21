"""KoreBridge relayer (PR-8).

Watches the source-chain ``EscrowVault.Locked`` events and submits
federation-attested ``LockMintBridge.mintFromLock`` transactions on the
destination chain (and the reverse burn -> release path). This is the
real on-chain submission component referenced by
``KoreBridge.Module/Services/CrossChainOrchestrationService.cs``.

Fail-closed by design: the relayer refuses to start without complete
configuration and runs in DRY_RUN mode unless explicitly disabled.
"""

__version__ = "0.1.0"
