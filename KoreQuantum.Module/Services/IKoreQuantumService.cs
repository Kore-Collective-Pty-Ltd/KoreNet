namespace KoreQuantum.Module.Services;

public interface IKoreQuantumService
{
    Task<LiquidityTokenResult> ConvertValuationToLiquidityAsync(string valuationId, string requestedBy);
}

public record LiquidityTokenResult(string LiquidityToken, string Status, string Signed);
