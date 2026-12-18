using System.Text.RegularExpressions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class GeneratedAdapterFailClosedTests
{
    private static readonly Regex ConstantHealthyResponse = new(
        "return new \\{ service = \"[^\"]+\", status = \"HEALTHY\", version = \"7\\.7\\.7\"",
        RegexOptions.CultureInvariant);

    [Fact]
    public void ProductionAdapters_DoNotReportSuccessWhenUpstreamEvidenceIsUnavailable()
    {
        var repositoryRoot = FindRepositoryRoot();
        var interfacesDirectory = Path.Combine(repositoryRoot, "KoreNet.API", "Services", "Interfaces");
        var violations = new List<string>();

        foreach (var path in Directory.EnumerateFiles(interfacesDirectory, "*.cs"))
        {
            var source = File.ReadAllText(path);
            if (source.Contains("return new { success = true, operation, timestamp", StringComparison.Ordinal) ||
                source.Contains("return new { id, status = \"ACTIVE\"", StringComparison.Ordinal) ||
                source.Contains("\n            return true;", StringComparison.Ordinal) ||
                ConstantHealthyResponse.IsMatch(source))
            {
                violations.Add(Path.GetFileName(path));
            }
        }

        Assert.Empty(violations);
    }

    private static string FindRepositoryRoot()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null && !Directory.Exists(Path.Combine(directory.FullName, "KoreNet.API")))
        {
            directory = directory.Parent;
        }

        return directory?.FullName ?? throw new DirectoryNotFoundException("Could not locate the repository root.");
    }
}