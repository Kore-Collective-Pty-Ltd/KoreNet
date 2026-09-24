using System.Diagnostics;
using System.Text.Json;

namespace KoreNet.API.Services;

public interface IFabricDbMigrationOrchestrator
{
    Task<FabricDbMigrationResult> RunAsync(FabricDbMigrationOptions? options = null, CancellationToken ct = default);
}

public sealed class FabricDbMigrationOptions
{
    public bool VerifyOnly { get; set; }
    public bool SkipVerify { get; set; }
    public bool ProbeOrchestrate { get; set; }
    public string Swift { get; set; } = "SBZAZAJJ";
    public string? CorrelationId { get; set; }
}

public sealed class FabricDbMigrationResult
{
    public bool Success { get; set; }
    public int ExitCode { get; set; }
    public string? EvidencePath { get; set; }
    public string? StdOut { get; set; }
    public string? StdErr { get; set; }
    public JsonDocument? Report { get; set; }
}

public sealed class FabricDbMigrationOrchestrator : IFabricDbMigrationOrchestrator
{
    private readonly IWebHostEnvironment _environment;
    private readonly ILogger<FabricDbMigrationOrchestrator> _logger;

    public FabricDbMigrationOrchestrator(
        IWebHostEnvironment environment,
        ILogger<FabricDbMigrationOrchestrator> logger)
    {
        _environment = environment;
        _logger = logger;
    }

    public async Task<FabricDbMigrationResult> RunAsync(
        FabricDbMigrationOptions? options = null,
        CancellationToken ct = default)
    {
        options ??= new FabricDbMigrationOptions();
        var repoRoot = Path.GetFullPath(Path.Combine(_environment.ContentRootPath, ".."));
        var scriptPath = Path.Combine(repoRoot, "Scripts", "run_migration_orchestration.py");

        if (!File.Exists(scriptPath))
        {
            return new FabricDbMigrationResult
            {
                Success = false,
                ExitCode = -1,
                StdErr = $"Migration script not found: {scriptPath}"
            };
        }

        var args = new List<string> { scriptPath };
        if (options.VerifyOnly)
            args.Add("--verify-only");
        if (options.SkipVerify)
            args.Add("--skip-verify");
        if (options.ProbeOrchestrate)
            args.Add("--probe-orchestrate");
        if (!string.IsNullOrWhiteSpace(options.Swift))
            args.AddRange(["--swift", options.Swift]);
        if (!string.IsNullOrWhiteSpace(options.CorrelationId))
            args.AddRange(["--correlation-id", options.CorrelationId!]);

        var python = Environment.GetEnvironmentVariable("KORENET_PYTHON")
                     ?? (OperatingSystem.IsWindows() ? "python" : "python3");

        _logger.LogInformation(
            "Starting FabricDb migration orchestration via {Python} {Args}",
            python,
            string.Join(' ', args.Skip(1)));

        using var process = new Process
        {
            StartInfo = new ProcessStartInfo
            {
                FileName = python,
                WorkingDirectory = repoRoot,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true
            }
        };

        foreach (var arg in args)
            process.StartInfo.ArgumentList.Add(arg);

        process.Start();
        var stdout = await process.StandardOutput.ReadToEndAsync(ct);
        var stderr = await process.StandardError.ReadToEndAsync(ct);
        await process.WaitForExitAsync(ct);

        string? evidencePath = null;
        JsonDocument? report = null;
        foreach (var line in stdout.Split('\n', StringSplitOptions.RemoveEmptyEntries))
        {
            const string prefix = "Evidence: ";
            if (line.Contains(prefix, StringComparison.Ordinal))
            {
                evidencePath = line[(line.IndexOf(prefix, StringComparison.Ordinal) + prefix.Length)..].Trim();
                if (File.Exists(evidencePath))
                {
                    try
                    {
                        report = JsonDocument.Parse(await File.ReadAllTextAsync(evidencePath, ct));
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to parse migration evidence at {Path}", evidencePath);
                    }
                }
                break;
            }
        }

        return new FabricDbMigrationResult
        {
            Success = process.ExitCode == 0,
            ExitCode = process.ExitCode,
            EvidencePath = evidencePath,
            StdOut = stdout.Length > 8000 ? stdout[^8000..] : stdout,
            StdErr = stderr.Length > 4000 ? stderr[^4000..] : stderr,
            Report = report
        };
    }
}
