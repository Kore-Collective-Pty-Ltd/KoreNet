using System.Diagnostics;
using YamlDotNet.RepresentationModel;
using Xunit;

namespace KoreOps.Module.Tests;

public class KoreOpsReleasePreparationTests
{
    private static string RepositoryRoot()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null && !File.Exists(Path.Combine(directory.FullName, "KoreOps.Module", "KoreOps.Module.csproj")))
            directory = directory.Parent;
        return directory?.FullName ?? throw new InvalidOperationException("Repository root not found");
    }

    private static async Task<(int ExitCode, string Output)> Render(string phase, string image, string namespaceName = "korenet-copilot", bool credentials = true)
    {
        var start = new ProcessStartInfo("helm") { WorkingDirectory = RepositoryRoot(), RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
        foreach (var argument in new[] { "template", "koreops-preparation", "deploy/k8s/koreops-readonly", "--namespace", namespaceName, "--set-string", $"phase={phase}", "--set-string", $"{phase}.image={image}" })
            start.ArgumentList.Add(argument);
        if (credentials)
        {
            foreach (var value in new[] {
                "backend.serviceAccountName=fixture-existing-identity",
                "backend.secrets.postgres.name=fixture-postgres", "backend.secrets.postgres.key=connection",
                "backend.secrets.jwt.name=fixture-jwt", "backend.secrets.jwt.key=key",
                "backend.secrets.serviceBus.name=fixture-bus", "backend.secrets.serviceBus.key=connection",
                "backend.secrets.encryption.name=fixture-encryption", "backend.secrets.encryption.key=key",
                "mcp.bearerSecret.name=fixture-bearer", "mcp.bearerSecret.key=token" })
            {
                start.ArgumentList.Add("--set-string");
                start.ArgumentList.Add(value);
            }
        }
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Helm did not start");
        var stdout = process.StandardOutput.ReadToEndAsync();
        var stderr = process.StandardError.ReadToEndAsync();
        await process.WaitForExitAsync();
        return (process.ExitCode, await stdout + await stderr);
    }

    [Fact]
    public async Task BackendIsDedicatedInternalOnlyWithSecretReferences()
    {
        var result = await Render("backend", "korenetsacr.azurecr.io/koreops-module@sha256:" + new string('a', 64));
        Assert.Equal(0, result.ExitCode);
        var yaml = new YamlStream();
        yaml.Load(new StringReader(result.Output));
        Assert.Equal(3, yaml.Documents.Count);
        var kinds = new List<string>();
        foreach (var document in yaml.Documents)
        {
            var root = (YamlMappingNode)document.RootNode;
            kinds.Add(root["kind"].ToString());
            var metadata = (YamlMappingNode)root["metadata"];
            Assert.Equal("koreops-readonly", metadata["name"].ToString());
            Assert.Equal("korenet-copilot", metadata["namespace"].ToString());
        }
        Assert.Equal(new[] { "NetworkPolicy", "Service", "Deployment" }.Order(), kinds.Order());
        Assert.Contains("type: ClusterIP", result.Output);
        Assert.Contains("KORENET_PG_CONNECTION_STRING", result.Output);
        Assert.Contains("readOnlyRootFilesystem: true", result.Output);
        Assert.DoesNotContain("kind: Ingress", result.Output);
        Assert.DoesNotContain("kind: Secret", result.Output);
        Assert.DoesNotContain("kind: Role", result.Output);
        Assert.DoesNotContain("envFrom", result.Output);
        Assert.DoesNotContain("korenet-akskoreneet-koreops", result.Output);
    }

    [Fact]
    public async Task McpPatchChangesOnlyTheNamedMcpResources()
    {
        var result = await Render("mcp", "korenetsacr.azurecr.io/mcp/koreops@sha256:" + new string('b', 64));
        Assert.Equal(0, result.ExitCode);
        var yaml = new YamlStream();
        yaml.Load(new StringReader(result.Output));
        Assert.Equal(2, yaml.Documents.Count);
        foreach (var document in yaml.Documents)
        {
            var root = (YamlMappingNode)document.RootNode;
            Assert.Equal("mcp-koreops", ((YamlMappingNode)root["metadata"])["name"].ToString());
        }
        Assert.Contains("http://koreops-readonly.korenet-copilot.svc.cluster.local:8080", result.Output);
        Assert.Contains("API_TOKEN", result.Output);
        Assert.Contains("sessionAffinity: ClientIP", result.Output);
        Assert.DoesNotContain("replicas:", result.Output);
        Assert.DoesNotContain("serviceAccountName:", result.Output);
        Assert.DoesNotContain("kind: Ingress", result.Output);
    }

    [Theory]
    [InlineData("backend", "korenetsacr.azurecr.io/koreops-module:latest", "korenet-copilot", true)]
    [InlineData("mcp", "korenetsacr.azurecr.io/mcp/other@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "korenet-copilot", true)]
    [InlineData("backend", "korenetsacr.azurecr.io/koreops-module@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "default", true)]
    [InlineData("backend", "korenetsacr.azurecr.io/koreops-module@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "korenet-copilot", false)]
    [InlineData("mcp", "korenetsacr.azurecr.io/mcp/koreops@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "korenet-copilot", false)]
    public async Task RefusesIncompleteOrWrongScopeInputs(string phase, string image, string namespaceName, bool credentials)
    {
        var result = await Render(phase, image, namespaceName, credentials);
        Assert.NotEqual(0, result.ExitCode);
    }
}