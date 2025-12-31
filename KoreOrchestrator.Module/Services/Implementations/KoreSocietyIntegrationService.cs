using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreSocietyIntegrationService : FabricIntegrationBase, IKoreSocietyIntegrationService
{
    public KoreSocietyIntegrationService(
        IConfiguration configuration,
        ILogger<KoreSocietyIntegrationService> logger)
        : base(
            "KoreSociety",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<KoreSocietyResponse> ValidateMembershipAsync(KoreSocietyRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreSociety: Validating membership for KoreId={KoreId}, Type={MembershipType}", 
            request.KoreId, request.MembershipType);

        await PublishEventAsync("KORESOCIETY_MEMBERSHIP_VALIDATION_REQUESTED", request, ct);

        var response = new KoreSocietyResponse
        {
            MembershipId = $"KORESOCIETY-{Guid.NewGuid():N}",
            Status = "VALIDATED",
            IsValid = true,
            MembershipLevel = "PREMIUM"
        };

        await PublishEventAsync("KORESOCIETY_MEMBERSHIP_VALIDATED", response, ct);

        return response;
    }

    public async Task<KoreSocietyResponse> RegisterMemberAsync(KoreSocietyRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreSociety: Registering member for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("KORESOCIETY_REGISTRATION_REQUESTED", request, ct);

        var response = new KoreSocietyResponse
        {
            MembershipId = $"KORESOCIETY-REG-{Guid.NewGuid():N}",
            Status = "REGISTERED",
            IsValid = true,
            MembershipLevel = "STANDARD"
        };

        await PublishEventAsync("KORESOCIETY_MEMBER_REGISTERED", response, ct);

        return response;
    }
}
