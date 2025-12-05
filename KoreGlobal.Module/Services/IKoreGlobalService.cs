namespace KoreGlobal.Module.Services;

public interface IKoreGlobalService
{
    Task<RouteResult> RouteAndBroadcastAsync(string token, string auditId, string[] flows);
    Task<BroadcastResult> BroadcastAsync(string token, string auditSignature, string[] flows, string priority, int mirrorRetry);
    Task<IEnumerable<RouteInfo>> GetRoutesAsync();
}

public record RouteResult(string PostId, string Status);
public record BroadcastResult(string PostId, string Status);
public record RouteInfo(string RouteId, string Type, string Destination, bool Enabled);
