using KoreOps.Module.Controllers;
using Microsoft.AspNetCore.Authorization;
using System.Reflection;
using Xunit;
using System.Diagnostics;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Sockets;
using System.IdentityModel.Tokens.Jwt;
using Microsoft.IdentityModel.Tokens;
using System.Security.Cryptography;
using System.Text;
using System.Runtime.InteropServices;

namespace KoreOps.Module.Tests;

public class KoreOpsAuthenticationTests
{
    [Fact]
    public void AllLookupActionsRequireAuthentication()
    {
        var controller = typeof(KoreOpsUetrSearchController);
        Assert.NotNull(controller.GetCustomAttribute<AuthorizeAttribute>());
        Assert.Null(controller.GetCustomAttribute<AllowAnonymousAttribute>());
        foreach (var action in controller.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly))
            Assert.Null(action.GetCustomAttribute<AllowAnonymousAttribute>());
    }

    [Fact]
    public async Task PackagedHostRejectsInvalidCredentialsBeforeAccessingDependencies()
    {
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        var key = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
        var host = Path.GetFullPath(Path.Combine(RuntimeEnvironment.GetRuntimeDirectory(), "../../..", OperatingSystem.IsWindows() ? "dotnet.exe" : "dotnet"));
        var start = new ProcessStartInfo(host)
        {
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            WorkingDirectory = AppContext.BaseDirectory
        };
        start.ArgumentList.Add(typeof(KoreOpsUetrSearchController).Assembly.Location);
        var systemRoot = Environment.GetEnvironmentVariable("SystemRoot");
        var path = Environment.GetEnvironmentVariable("PATH");
        start.Environment.Clear();
        if (systemRoot is not null) start.Environment["SystemRoot"] = systemRoot;
        if (path is not null) start.Environment["PATH"] = path;
        start.Environment["ASPNETCORE_ENVIRONMENT"] = "Production";
        start.Environment["ASPNETCORE_URLS"] = $"http://127.0.0.1:{port}";
        start.Environment["KORENET_JWT_SECRET"] = key;
        start.Environment["Encryption__Key"] = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32));
        start.Environment["KORENET_SQL_CONNECTION_STRING"] = "Server=offline-test.database.windows.net;Database=offline_test;Encrypt=True";
        using var process = new Process { StartInfo = start };
        var diagnostics = new StringBuilder();
        var started = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        process.OutputDataReceived += (_, args) =>
        {
            if (args.Data?.Contains("Now listening on:", StringComparison.Ordinal) == true)
                started.TrySetResult();
        };
        process.ErrorDataReceived += (_, args) => { lock (diagnostics) diagnostics.AppendLine(args.Data); };
        process.EnableRaisingEvents = true;
        process.Exited += (_, _) =>
        {
            lock (diagnostics) started.TrySetException(new InvalidOperationException($"Test host exited before listening: {diagnostics}"));
        };
        Assert.True(process.Start());
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
        try
        {
            await started.Task.WaitAsync(TimeSpan.FromSeconds(30));
            using var client = new HttpClient { BaseAddress = new Uri($"http://127.0.0.1:{port}"), Timeout = TimeSpan.FromSeconds(10) };
            Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/health/live")).StatusCode);
            var signer = new SigningCredentials(new SymmetricSecurityKey(Encoding.UTF8.GetBytes(key)), SecurityAlgorithms.HmacSha256);
            string Token(string audience, string issuer, bool expired = false) => new JwtSecurityTokenHandler().WriteToken(new JwtSecurityToken(
                issuer: issuer, audience: audience,
                notBefore: DateTime.UtcNow.AddHours(-2),
                expires: expired ? DateTime.UtcNow.AddHours(-1) : DateTime.UtcNow.AddMinutes(5),
                signingCredentials: signer));
            foreach (var token in new string?[] { null, "malformed", Token("wrong-audience", "korenet.cloud"), Token("api.korenet.cloud", "wrong-issuer"), Token("api.korenet.cloud", "korenet.cloud", true) })
            {
                using var request = new HttpRequestMessage(HttpMethod.Get, "/api/v1/koreops/uetr/search-by-kore-id?koreId=TEST%2FREFERENCE");
                if (token is not null) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
                using var response = await client.SendAsync(request);
                Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
                Assert.True(response.Headers.Contains("x-correlation-id"));
            }
        }
        finally
        {
            if (!process.HasExited) process.Kill(entireProcessTree: true);
            await process.WaitForExitAsync();
        }
    }
}
