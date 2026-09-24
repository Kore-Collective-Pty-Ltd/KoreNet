using KoreNet.Companion.Core;
using Microsoft.Extensions.Logging;

namespace KoreNet.Companion;

public static class MauiProgram
{
	public static MauiApp CreateMauiApp()
	{
		var builder = MauiApp.CreateBuilder();
		builder
			.UseMauiApp<App>()
			.ConfigureFonts(fonts =>
			{
				fonts.AddFont("OpenSans-Regular.ttf", "OpenSansRegular");
				fonts.AddFont("OpenSans-Semibold.ttf", "OpenSansSemibold");
			});

		// KoreNet Prime Agent OS base URL — override via MAUI config/secure storage
		// in production; must point at the internet-facing gateway that fronts the
		// internal korenet-prime ClusterIP.
		var apiBase = new Uri("https://api.korenet.cloud");
		builder.Services.AddSingleton(_ =>
			new HttpClient { BaseAddress = apiBase, Timeout = TimeSpan.FromSeconds(15) });
		builder.Services.AddSingleton<AgentOsClient>();
		builder.Services.AddSingleton<OfflineCache<OverviewDto>>();
		builder.Services.AddSingleton<CompanionService>();
		builder.Services.AddTransient<MainViewModel>();
		builder.Services.AddTransient<MainPage>();

#if DEBUG
		builder.Logging.AddDebug();
#endif

		return builder.Build();
	}
}
