namespace KoreNet.Ops.Domain.Interfaces;

using KoreNet.Ops.Domain.Models;

public interface IConnectorCertificationGate
{
    Task<CertificationResult> EvaluateAsync(string connectorId, CancellationToken ct = default);
}
