using System.Text.RegularExpressions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// A policy that names an unregistered authentication scheme throws
/// "No authentication handler is registered for the scheme" at request time,
/// so every scheme Program.cs references must also be registered with AddScheme.
/// </summary>
public sealed class AuthenticationSchemeRegistrationTests
{
    // BondPortalOrUser guards bond money actions, so registering this scheme would newly
    // enable them for shared portal credentials. Pending an owner decision.
    private static readonly HashSet<string> PendingOwnerDecision =
        ["BondPortalSessionAuthenticationHandler"];

    [Fact]
    public void EveryReferencedSchemeHandlerIsRegistered()
    {
        var program = File.ReadAllText(ProgramPath());

        var referenced = Regex.Matches(program, @"KoreNet\.API\.Auth\.(\w+AuthenticationHandler)\.SchemeName")
            .Select(m => m.Groups[1].Value)
            .Distinct()
            .ToList();
        var registered = Regex.Matches(program, @"AddScheme<[^>]*KoreNet\.API\.Auth\.(\w+AuthenticationHandler)>")
            .Select(m => m.Groups[1].Value)
            .ToHashSet();

        Assert.Contains("WebhookSignatureAuthenticationHandler", registered);
        Assert.DoesNotContain(
            referenced,
            handler => !registered.Contains(handler) && !PendingOwnerDecision.Contains(handler));
    }

    private static string ProgramPath()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "KoreNet.API", "Program.cs");
            if (File.Exists(candidate))
                return candidate;
        }
        throw new InvalidOperationException("Could not locate KoreNet.API/Program.cs from the test output directory.");
    }
}
