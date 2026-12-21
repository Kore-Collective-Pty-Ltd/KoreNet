using KoreNet.OmegaEngine.Omega777;

namespace KoreNet.API.Services.Omega777;

/// <summary>Ambient context of the caller submitting an outbound instruction.</summary>
public interface IOutboundInstructionContext
{
    /// <summary>Authenticated caller identity, when available.</summary>
    string? CallerId { get; }
}

/// <summary>Resolves the outbound instruction context from the current HTTP request.</summary>
public sealed class HttpOutboundInstructionContext : IOutboundInstructionContext
{
    private readonly IHttpContextAccessor _accessor;

    public HttpOutboundInstructionContext(IHttpContextAccessor accessor) => _accessor = accessor;

    public string? CallerId =>
        _accessor.HttpContext?.User?.Identity?.Name
        ?? _accessor.HttpContext?.User?.FindFirst("preferred_username")?.Value
        ?? _accessor.HttpContext?.User?.FindFirst("sub")?.Value;
}
