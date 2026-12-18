namespace KoreNet.Common.Infrastructure;

/// <summary>Infrastructure service registration for KoreNet.Common.</summary>
public static class CommonInfrastructureRegistration
{
    public static System.IServiceProvider? ServiceProvider { get; private set; }

    public static void Initialize(System.IServiceProvider serviceProvider)
    {
        ServiceProvider = serviceProvider;
    }
}
