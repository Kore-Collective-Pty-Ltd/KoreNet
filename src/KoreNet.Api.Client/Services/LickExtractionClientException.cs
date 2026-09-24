namespace KoreNet.Api.Client.Services;

public class LickExtractionClientException : Exception
{
    public LickExtractionClientException(string message) : base(message) { }
    public LickExtractionClientException(string message, Exception inner) : base(message, inner) { }
}

public sealed class LickExtractionValidationException : LickExtractionClientException
{
    public LickExtractionValidationException(string message) : base(message) { }
}

public sealed class LickExtractionAuthorizationException : LickExtractionClientException
{
    public string? ErrorCode { get; init; }

    public LickExtractionAuthorizationException(string message, string? errorCode = null) : base(message)
    {
        ErrorCode = errorCode;
    }
}

public sealed class LickExtractionPolicyException : LickExtractionClientException
{
    public int StatusCode { get; init; }

    public LickExtractionPolicyException(string message, int statusCode) : base(message)
    {
        StatusCode = statusCode;
    }
}
