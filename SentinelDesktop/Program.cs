using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Extensions;
using SentinelDesktop.Forms;
using SentinelDesktop.Services;

namespace SentinelDesktop;

internal static class Program
{
    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);

        var services = new ServiceCollection();
        ConfigureServices(services);
        
        var serviceProvider = services.BuildServiceProvider();
        
        var mainForm = serviceProvider.GetRequiredService<AIPersonaManagementForm>();
        Application.Run(mainForm);
    }

    private static void ConfigureServices(IServiceCollection services)
    {
        services.AddLogging(builder =>
        {
            builder.SetMinimumLevel(LogLevel.Information);
        });

        services.AddSentinelCore(new Microsoft.Extensions.Configuration.ConfigurationBuilder().Build());
        services.AddScoped<PersonaTrainingService>();
        services.AddScoped<AIPersonaManagementForm>();
    }
}
