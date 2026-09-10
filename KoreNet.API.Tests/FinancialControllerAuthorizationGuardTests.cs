using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// A class-level [AllowAnonymous] on a bank, ledger, credit or treasury controller is an
/// uncontrolled financial path. Individual endpoints were fixed twice before without the
/// class of defect being closed, so this guards the shape rather than the instances.
/// </summary>
public sealed class FinancialControllerAuthorizationGuardTests
{
    private static readonly string[] FinancialMarkers =
    {
        "bank", "ledger", "credit", "payment", "treasury", "settle", "swift", "iso20022",
        "nostro", "vostro", "escrow", "vault", "card", "transfer", "deposit", "withdraw",
        "custody", "wallet", "fund", "remit", "clearing", "bond", "loan", "overdraft",
        "invoice", "payout", "disburse", "collateral", "reserve", "mint", "burn", "token",
    };

    private static readonly Regex AllowAnonymousAttribute =
        new(@"^\s*\[\s*AllowAnonymous\s*\]\s*$", RegexOptions.Compiled);

    private static readonly Regex ClassDeclaration =
        new(@"^\s*(?:public|internal)\s+(?:sealed\s+|abstract\s+|partial\s+)*class\b", RegexOptions.Compiled);

    private static DirectoryInfo ControllersDirectory()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null)
        {
            var candidate = Path.Combine(dir.FullName, "KoreNet.API", "Controllers");
            if (Directory.Exists(candidate))
                return new DirectoryInfo(candidate);

            dir = dir.Parent;
        }

        throw new InvalidOperationException("Could not locate KoreNet.API/Controllers from the test output directory.");
    }

    private static bool HasClassLevelAllowAnonymous(string[] lines)
    {
        for (var i = 0; i < lines.Length; i++)
        {
            if (!AllowAnonymousAttribute.IsMatch(lines[i]))
                continue;

            for (var j = i + 1; j < Math.Min(i + 8, lines.Length); j++)
            {
                var next = lines[j].Trim();
                if (next.Length == 0 || next.StartsWith("//", StringComparison.Ordinal))
                    continue;

                if (ClassDeclaration.IsMatch(lines[j]))
                    return true;

                if (next.StartsWith("[", StringComparison.Ordinal))
                    continue;

                break;
            }
        }

        return false;
    }

    [Fact]
    public void NoFinancialControllerIsAnonymousAtClassLevel()
    {
        var offenders = new List<string>();

        foreach (var file in ControllersDirectory().GetFiles("*.cs").OrderBy(f => f.Name))
        {
            var name = Path.GetFileNameWithoutExtension(file.Name).ToLowerInvariant();
            if (!FinancialMarkers.Any(marker => name.Contains(marker, StringComparison.Ordinal)))
                continue;

            if (HasClassLevelAllowAnonymous(File.ReadAllLines(file.FullName)))
                offenders.Add(file.Name);
        }

        Assert.True(
            offenders.Count == 0,
            "Class-level [AllowAnonymous] on a financial surface exposes it to unauthenticated callers. "
            + "Use [Authorize] on the class and [AllowAnonymous] only on the specific endpoints that must be public:"
            + Environment.NewLine
            + string.Join(Environment.NewLine, offenders.Select(o => "  - " + o)));
    }
}
