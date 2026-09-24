namespace KoreNet.API.HealthProbe;

public static class Program
{
    public static async Task<int> Main(string[] args)
    {
        if (args.Length != 0)
            return 2;

        using var handler = new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false };
        using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(5) };
        return await CheckAsync(client, CancellationToken.None);
    }

    public static async Task<int> CheckAsync(HttpClient client, CancellationToken cancellationToken)
    {
        try
        {
            using var response = await client.GetAsync("http://127.0.0.1:8080/health/live",
                HttpCompletionOption.ResponseHeadersRead, cancellationToken);
            return response.IsSuccessStatusCode ? 0 : 1;
        }
        catch (Exception error) when (error is HttpRequestException or OperationCanceledException)
        {
            return 1;
        }
    }
}