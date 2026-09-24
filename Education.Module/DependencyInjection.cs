using Education.Module.Services;

namespace Education.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddEducationServices(this IServiceCollection services)
    {
        services.AddSingleton<IEducationCredentialService, EducationCredentialService>();
        services.AddSingleton<ILearningRecordService, LearningRecordService>();
        services.AddSingleton<IInstitutionService, InstitutionService>();
        return services;
    }
}
