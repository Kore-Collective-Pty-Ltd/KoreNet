using System.Net;

namespace KoreNetMobileApp.Services.Api;

public enum ApiErrorKind
{
    None = 0,
    Network,
    Timeout,
    Unauthorized,
    Forbidden,
    NotFound,
    Validation,
    Conflict,
    Indeterminate,
    Server,
    Unknown
}

/// <summary>
/// A classified API failure with an operator-facing message. Every error carries
/// the correlation/reference id so support can trace it — replacing generic
/// "something went wrong" handling.
/// </summary>
public sealed record KoreNetError(
    ApiErrorKind Kind,
    string Message,
    string UserMessage,
    HttpStatusCode? StatusCode = null,
    string? ReferenceId = null)
{
    public static KoreNetError Network(string detail, string? referenceId = null) =>
        new(ApiErrorKind.Network, detail,
            "Could not reach KoreNet services. Check connectivity and retry.", null, referenceId);

    public static KoreNetError Timeout(string detail, string? referenceId = null) =>
        new(ApiErrorKind.Timeout, detail,
            "The request timed out. The operation may still be processing — refresh status before retrying.", null, referenceId);

    /// <summary>
    /// A mutating request whose outcome could not be determined (e.g. connection
    /// dropped after submission). The user must NOT resubmit — check status first.
    /// </summary>
    public static KoreNetError Indeterminate(string detail, string? referenceId = null) =>
        new(ApiErrorKind.Indeterminate, detail,
            "The instruction was sent but its final status could not be confirmed. " +
            "Do not resubmit — refresh status or contact operations.", null, referenceId);
}

public sealed class ApiResult<T>
{
    public bool Success { get; }
    public T? Data { get; }
    public KoreNetError? Error { get; }

    private ApiResult(bool success, T? data, KoreNetError? error)
    {
        Success = success;
        Data = data;
        Error = error;
    }

    public static ApiResult<T> Ok(T data) => new(true, data, null);
    public static ApiResult<T> Fail(KoreNetError error) => new(false, default, error);

    public ApiResult<TOut> Map<TOut>(Func<T, TOut> map) =>
        Success && Data is not null ? ApiResult<TOut>.Ok(map(Data)) : ApiResult<TOut>.Fail(Error!);
}

public static class ApiResult
{
    /// <summary>Classify an HTTP failure status into an error kind.</summary>
    public static ApiErrorKind ClassifyStatus(HttpStatusCode status) => status switch
    {
        HttpStatusCode.Unauthorized => ApiErrorKind.Unauthorized,
        HttpStatusCode.Forbidden => ApiErrorKind.Forbidden,
        HttpStatusCode.NotFound => ApiErrorKind.NotFound,
        HttpStatusCode.BadRequest or HttpStatusCode.UnprocessableEntity => ApiErrorKind.Validation,
        HttpStatusCode.Conflict => ApiErrorKind.Conflict,
        >= HttpStatusCode.InternalServerError => ApiErrorKind.Server,
        _ => ApiErrorKind.Unknown
    };

    public static string DefaultUserMessage(ApiErrorKind kind) => kind switch
    {
        ApiErrorKind.Unauthorized => "Your session has expired. Please sign in again.",
        ApiErrorKind.Forbidden => "You are not authorised to perform this action for the active entity.",
        ApiErrorKind.NotFound => "The requested record was not found.",
        ApiErrorKind.Validation => "The request was rejected. Review the highlighted fields.",
        ApiErrorKind.Conflict => "This operation conflicts with the current state — it may already have been processed.",
        ApiErrorKind.Server => "KoreNet services returned an error. Retry or contact operations.",
        ApiErrorKind.Indeterminate => "The instruction was sent but its final status could not be confirmed. Do not resubmit — refresh status or contact operations.",
        _ => "An unexpected error occurred. Retry or contact operations."
    };
}
