using Grpc.Core;
using AlieErrorCodes = Common.Fabric.ALIE.Models.AlieErrorCodes;

namespace Common.Fabric.ALIE.Services;

/// <summary>Shared request validation and paging, so every ALIE service refuses identically.</summary>
internal static class AlieGuard
{
    private const int DefaultPageSize = 100;
    private const int MaxPageSize = 500;

    public static RpcException Rpc(StatusCode code, string alieCode, string message) =>
        new(new Status(code, $"{alieCode}: {message}"));

    public static void IdempotencyKey(string key)
    {
        if (string.IsNullOrWhiteSpace(key))
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.MissingIdempotencyKey, "IdempotencyKey is required.");
        if (key.Length is < 16 or > 128)
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.InvalidIdempotencyKeyFormat, "IdempotencyKey must be 16-128 characters.");
    }

    public static void Required(string value, string field)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.ForbiddenByPolicy, $"{field} is required.");
    }

    /// <summary>Offset paging. Returns the page and the next token, or null when the page is the last.</summary>
    public static (List<T> Page, string? NextToken) Page<T>(IReadOnlyList<T> ordered, string? pageToken, int pageSize)
    {
        var size = pageSize > 0 ? Math.Min(pageSize, MaxPageSize) : DefaultPageSize;
        var offset = ParseToken(pageToken);
        var page = ordered.Skip(offset).Take(size).ToList();
        var next = offset + page.Count < ordered.Count ? (offset + page.Count).ToString() : null;
        return (page, next);
    }

    private static int ParseToken(string? token) =>
        string.IsNullOrWhiteSpace(token) ? 0
        : int.TryParse(token, out var offset) && offset >= 0 ? offset
        : throw Rpc(StatusCode.InvalidArgument, "ALIE-4005", "Invalid page token.");
}
