namespace KoreNet.Common.Infrastructure;

/// <summary>Infrastructure service registration for KoreNet.Common.</summary>
public static class CommonInfrastructureRegistration
{
    public static IServiceProvider? ServiceProvider { get; private set; }

    public static void Initialize(IServiceProvider serviceProvider)
    {
        ServiceProvider = serviceProvider;
    }
}

public interface IServiceProvider
{
    T? GetService<T>() where T : class;
}
