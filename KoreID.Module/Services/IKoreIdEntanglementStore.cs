namespace KoreID.Module.Services;

public interface IKoreIdEntanglementStore
{
    Task CheckReadyAsync(CancellationToken ct = default);
    Task CreateAsync(KoreIdEntanglementRecord record, CancellationToken ct = default);
    Task<KoreIdEntanglementRecord?> GetAsync(string pairingId, CancellationToken ct = default);
    Task<(KoreIdEntanglementRecord? Record, bool Changed)> RevokeAsync(
        string pairingId, string reason, CancellationToken ct = default);
}