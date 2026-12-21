using System.Diagnostics;
using System.Security.Cryptography;
using Xunit;

namespace KoreNet.Ksscp.Tests;

public sealed class FunctionsHostConfigurationFactAttribute : FactAttribute
{
    public FunctionsHostConfigurationFactAttribute()
    {
        if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("KSSCP_TEST_FUNCTIONS_HOST_DLL")))
            Skip = "Requires an explicitly built local Functions host; no Azure host is launched.";
    }
}

public sealed class FunctionsHostConfigurationTests
{
    private static async Task<string> StartupAsync(string environment, string? provider, bool eventBus)
    {
        var assembly = Environment.GetEnvironmentVariable("KSSCP_TEST_FUNCTIONS_HOST_DLL")!;
        if (!Path.IsPathFullyQualified(assembly) || !File.Exists(assembly)
            || Path.GetFileName(assembly) != "KoreNet.Ksscp.Functions.dll")
            throw new InvalidOperationException("Functions startup test requires the explicitly built local host assembly.");
        var executable = Environment.GetEnvironmentVariable("KSSCP_TEST_DOTNET_EXECUTABLE")
            ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "dotnet", "dotnet.exe");
        var start = new ProcessStartInfo(executable)
        {
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            WorkingDirectory = Path.GetDirectoryName(assembly)!
        };
        start.ArgumentList.Add(assembly);
        foreach (var key in start.Environment.Keys.ToArray())
            if (key.StartsWith("KSSCP_", StringComparison.OrdinalIgnoreCase)
                || key.StartsWith("AzureWebJobs", StringComparison.OrdinalIgnoreCase)
                || key.StartsWith("Functions__", StringComparison.OrdinalIgnoreCase))
                start.Environment.Remove(key);
        start.Environment["AZURE_FUNCTIONS_ENVIRONMENT"] = environment;
        start.Environment["DOTNET_ENVIRONMENT"] = environment;
        start.Environment["ASPNETCORE_ENVIRONMENT"] = environment;
        if (provider is not null) start.Environment["KSSCP_REGISTRY_STORE"] = provider;
        if (eventBus)
            start.Environment["KSSCP_EVENTS_BUS_CONNECTION"] =
                "Endpoint=sb://configuration-test.servicebus.windows.net/;SharedAccessKeyName=fixture;SharedAccessKey="
                + Convert.ToBase64String(RandomNumberGenerator.GetBytes(32));
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Unable to start the local configuration test.");
        var output = process.StandardOutput.ReadToEndAsync();
        var error = process.StandardError.ReadToEndAsync();
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(20));
        try { await process.WaitForExitAsync(timeout.Token); }
        catch
        {
            if (!process.HasExited) process.Kill(entireProcessTree: true);
            throw;
        }
        Assert.NotEqual(0, process.ExitCode);
        return await output + await error;
    }

    [FunctionsHostConfigurationFact]
    public async Task Production_requires_event_delivery_before_starting_worker()
    {
        var output = await StartupAsync("Production", null, eventBus: false);
        Assert.Contains("KSSCP production requires Service Bus event delivery", output);
    }

    [FunctionsHostConfigurationFact]
    public async Task Production_rejects_an_explicit_memory_registry()
    {
        var output = await StartupAsync("Production", "memory", eventBus: true);
        Assert.Contains("memory registry is restricted", output);
    }

    [FunctionsHostConfigurationFact]
    public async Task Production_defaults_to_sql_and_requires_its_writer_configuration()
    {
        var output = await StartupAsync("Production", null, eventBus: true);
        Assert.Contains("KSSCP_SQL_WRITER_CONNECTION_STRING", output);
    }

    [FunctionsHostConfigurationFact]
    public async Task Development_explicit_memory_passes_configuration_without_a_service_bus_connection()
    {
        var output = await StartupAsync("Development", "memory", eventBus: false);
        Assert.DoesNotContain("KSSCP production requires Service Bus", output);
        Assert.DoesNotContain("memory registry is restricted", output);
        Assert.DoesNotContain("KSSCP_SQL_WRITER_CONNECTION_STRING", output);
        Assert.Contains("HostEndpoint", output);
    }

    [FunctionsHostConfigurationFact]
    public async Task Unknown_provider_cannot_silently_select_memory()
    {
        var output = await StartupAsync("Development", "unsupported", eventBus: false);
        Assert.Contains("storage provider is unsupported", output);
    }
}