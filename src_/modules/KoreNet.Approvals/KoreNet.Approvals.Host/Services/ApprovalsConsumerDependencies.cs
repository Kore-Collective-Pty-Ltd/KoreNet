using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.Security;
using KoreNet.Common.Eventing;

namespace KoreNet.Approvals.Host.Services;

public static class ApprovalsConsumerDependencies
{
    public static void Validate(IServiceProvider serviceProvider)
    {
        serviceProvider.GetRequiredService<IIdempotencyStore>();
        serviceProvider.GetRequiredService<IEventPublisher>();
        serviceProvider.GetRequiredService<ILickSigner>();
    }

    public static Task<bool> IsCompleteAsync(
        IServiceProvider serviceProvider,
        string key,
        CancellationToken cancellationToken) =>
        serviceProvider.GetRequiredService<IIdempotencyStore>()
            .IsCompleteAsync(key, cancellationToken);
}