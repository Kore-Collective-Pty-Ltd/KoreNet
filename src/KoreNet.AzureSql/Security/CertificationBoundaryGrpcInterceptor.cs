using Grpc.AspNetCore.Server;
using Grpc.Core;
using Grpc.Core.Interceptors;
using Microsoft.AspNetCore.Authentication;

namespace KoreNet.AzureSql.Security;

/// <summary>
/// Host-side enforcement for the certification/audit gRPC boundary. Service
/// implementations enforce the same policy when invoked directly; this
/// interceptor keeps unauthenticated mutations from reaching them in-process.
/// </summary>
public sealed class CertificationBoundaryGrpcInterceptor : Interceptor
{
    private readonly CertificationBoundarySecurity _security;
    private readonly IAuthenticationSchemeProvider? _authenticationSchemes;

    public CertificationBoundaryGrpcInterceptor(
        CertificationBoundarySecurity security,
        IEnumerable<IAuthenticationSchemeProvider> authenticationSchemes)
    {
        _security = security;
        _authenticationSchemes = authenticationSchemes.FirstOrDefault();
    }

    public override async Task<TResponse> UnaryServerHandler<TRequest, TResponse>(
        TRequest request,
        ServerCallContext context,
        UnaryServerMethod<TRequest, TResponse> continuation)
    {
        await RequireAspNetIdentityWhenConfigured(context);
        if (TryGetRequiredRole(context.Method, out var role))
        {
            _security.RequireRole(context, role);
        }
        return await continuation(request, context);
    }

    private async Task RequireAspNetIdentityWhenConfigured(ServerCallContext context)
    {
        if (_authenticationSchemes is null)
        {
            return;
        }

        var schemes = await _authenticationSchemes.GetAllSchemesAsync();
        if (!schemes.Any())
        {
            return;
        }

        var identity = context.GetHttpContext().User?.Identity;
        if (identity?.IsAuthenticated != true)
        {
            throw new RpcException(new Status(
                StatusCode.Unauthenticated,
                "ASP.NET authentication is configured but the request has no authenticated identity"));
        }
    }

    /// <summary>Maps mutating Omega/MQSGA RPC names to the operational role they require.</summary>
    internal static bool TryGetRequiredRole(string fullMethod, out CertificationBoundaryRole role)
    {
        role = default;
        var parts = fullMethod.Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length != 2)
        {
            return false;
        }

        var service = parts[0];
        var operation = parts[1];

        if (service.EndsWith(".OmegaCertificationService", StringComparison.Ordinal))
        {
            switch (operation)
            {
                case "SubmitOmegaEvidence":
                case "SubmitOmegaProbe":
                case "ReportOmegaDrift":
                    role = CertificationBoundaryRole.EvidenceProducer;
                    return true;
                case "RegisterOmegaCapability":
                case "RecordOmegaAssessment":
                case "EvaluateOmegaCapability":
                    role = CertificationBoundaryRole.Assessor;
                    return true;
                case "RecordOmegaDecision":
                    role = CertificationBoundaryRole.Certifier;
                    return true;
                default:
                    return false;
            }
        }

        if (service.EndsWith(".MqsgaAuditService", StringComparison.Ordinal))
        {
            switch (operation)
            {
                case "OpenMqsgaEngagement":
                case "SubmitMqsgaReview":
                case "RecordMqsgaFinding":
                case "ConcludeMqsgaEngagement":
                    role = CertificationBoundaryRole.Auditor;
                    return true;
                case "ResolveMqsgaFinding":
                    role = CertificationBoundaryRole.Assessor;
                    return true;
                default:
                    return false;
            }
        }

        return false;
    }
}
