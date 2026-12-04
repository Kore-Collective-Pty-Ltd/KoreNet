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

    private static readonly Regex QuotedFileName =
        new(@"""file"""\s*:\s*""([^""]+)""", RegexOptions.Compiled);

    private static HashSet<string> AnonymousAllowList()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null)
        {
            var candidate = Path.Combine(dir.FullName, "config", "audit", "class-level-anonymous-allowlist.json");
            if (File.Exists(candidate))
            {
                var json = File.ReadAllText(candidate);
                return QuotedFileName.Matches(json)
                    .Select(m => m.Groups[1].Value)
                    .ToHashSet(StringComparer.OrdinalIgnoreCase);
            }

            dir = dir.Parent;
        }

        throw new InvalidOperationException(
            "Could not locate config/audit/class-level-anonymous-allowlist.json from the test output directory.");
    }

    /// <summary>
    /// G-P0-001 done-when: zero class-level [AllowAnonymous] outside an explicit,
    /// reviewed allow-list. Every controller file is scanned — not just financial
    /// names — because ZeroTrustMiddleware skips all zero-trust validation for
    /// IAllowAnonymous endpoints regardless of what the controller handles.
    /// </summary>
    [Fact]
    public void ClassLevelAllowAnonymousOnlyOnReviewedAllowList()
    {
        var allowed = AnonymousAllowList();
        var offenders = new List<string>();

        foreach (var file in ControllersDirectory().GetFiles("*.cs").OrderBy(f => f.Name))
        {
            if (allowed.Contains(file.Name))
                continue;

            if (HasClassLevelAllowAnonymous(File.ReadAllLines(file.FullName)))
                offenders.Add(file.Name);
        }

        Assert.True(
            offenders.Count == 0,
            "Class-level [AllowAnonymous] is only permitted on controllers listed in "
            + "config/audit/class-level-anonymous-allowlist.json (self-authenticating receivers "
            + "with documented in-code auth). Either add [Authorize] at class level or, if the "
            + "controller genuinely cannot use a registered scheme, document it in "
            + "ANONYMOUS-ENDPOINT-POSTURE.md and the allow-list JSON:"
            + Environment.NewLine
            + string.Join(Environment.NewLine, offenders.Select(o => "  - " + o)));
    }

    private static int CountMethodLevelAllowAnonymous(FileInfo file) =>
        File.ReadAllLines(file.FullName).Count(line => AllowAnonymousAttribute.IsMatch(line));

    [Fact]
    public void FailedLickValidationHasNoPathOrOverrideFallback()
    {
        var source = File.ReadAllText(Path.Combine(ControllersDirectory().Parent!.FullName, "Program.cs"));
        Assert.DoesNotContain("\"SovereignOverride\"", source);
        Assert.Matches(
            @"var identity = KoreNet\.API\.Auth\.TreasuryRequestAuthentication\.CreateVerifiedLickIdentity\(signerId\);\s*"
            + @"context\.User = new System\.Security\.Claims\.ClaimsPrincipal\(identity\);\s*"
            + @"await next\(\);\s*return;\s*\}\s*"
            + @"logger2\.LogWarning\(\$""LICK auth failed: signature validation failed for signer \{signerId\}""\);\s*"
            + @"context\.Response\.StatusCode = 401;\s*"
            + @"await context\.Response\.WriteAsync\(""LICK authentication failed: invalid signature""\);\s*return;",
            source);
    }

    private static IEnumerable<FileInfo> FinancialControllers() =>
        ControllersDirectory()
            .GetFiles("*.cs")
            .Where(f => FinancialMarkers.Any(marker =>
                Path.GetFileNameWithoutExtension(f.Name)
                    .ToLowerInvariant()
                    .Contains(marker, StringComparison.Ordinal)))
            .OrderBy(f => f.Name);

    [Fact]
    public void TransferControllerExposesNoAnonymousEndpoints()
    {
        // Every endpoint here initiates a transfer, dissolves a vault or emits a
        // payment artifact. 31 were reachable unauthenticated, including bonds with
        // hardcoded beneficiaries totalling USD 76.25bn. None may be public.
        var file = ControllersDirectory()
            .GetFiles("TransferController.cs")
            .SingleOrDefault();

        Assert.NotNull(file);
        Assert.Equal(0, CountMethodLevelAllowAnonymous(file!));
    }

    [Fact]
    public void TreasuryCryptoAutoExecuteRequiresAuthentication()
    {
        var controller = typeof(KoreNet.API.Controllers.TreasuryCryptoPurchaseController);
        var action = controller.GetMethod("InternalAutoExecute");

        Assert.NotNull(action);
        var controllerMetadata = controller.GetCustomAttributes(inherit: true);
        var actionMetadata = action!.GetCustomAttributes(inherit: true);

        Assert.Contains(controllerMetadata.Concat(actionMetadata), attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAuthorizeData);
        Assert.DoesNotContain(controllerMetadata.Concat(actionMetadata), attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAllowAnonymous);
        Assert.Contains(actionMetadata, attribute =>
            attribute is Microsoft.AspNetCore.Mvc.HttpPostAttribute route
            && route.Template == "internal/auto-execute");
    }

    [Fact]
    public void SettlementCallbackRequiresValidatedBearerAuthentication()
    {
        var controller = typeof(KoreNet.API.Controllers.SettlementCallbacksController);
        var action = controller.GetMethod("LogicAppsCallback");
        Assert.NotNull(action);
        var metadata = controller.GetCustomAttributes(inherit: true)
            .Concat(action!.GetCustomAttributes(inherit: true)).ToArray();
        Assert.DoesNotContain(metadata, attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAllowAnonymous);
        Assert.Contains(metadata, attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAuthorizeData authorization
            && authorization.AuthenticationSchemes == "Bearer");
    }

    [Theory]
    [InlineData(typeof(KoreNet.API.Controllers.BankOnboardingController))]
    [InlineData(typeof(KoreNet.API.Controllers.ForcedCreditController))]
    public void OnboardingAndForcedCreditRequireValidatedBearerByDefault(Type controller)
    {
        Assert.Contains(controller.GetCustomAttributes(inherit: true), attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAuthorizeData authorization
            && authorization.AuthenticationSchemes == "Bearer");
    }

    [Fact]
    public void OnboardingSubmissionDoesNotOverrideAuthorization()
    {
        var action = typeof(KoreNet.API.Controllers.BankOnboardingController).GetMethod("SubmitApplication");
        Assert.NotNull(action);
        Assert.DoesNotContain(action!.GetCustomAttributes(inherit: true), attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAllowAnonymous);
    }

    [Theory]
    [InlineData("ListForcedCredits")]
    [InlineData("GetForcedCreditById")]
    [InlineData("GetForcedCreditByCorrelationId")]
    [InlineData("GetForcedCreditsByStatus")]
    [InlineData("GetForcedCreditsByClassification")]
    [InlineData("GetForcedCreditSummary")]
    [InlineData("TraceForcedCredit")]
    public void ForcedCreditFinancialReadsDoNotOverrideAuthorization(string method)
    {
        var action = typeof(KoreNet.API.Controllers.ForcedCreditController).GetMethod(method);
        Assert.NotNull(action);
        Assert.DoesNotContain(action!.GetCustomAttributes(inherit: true), attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAllowAnonymous);
    }

    /// <summary>
    /// A ratchet, not a clean bill of health. The remaining anonymous endpoints are
    /// being triaged; some (webhook callbacks) are legitimately public and verify a
    /// signature instead. This fails if the total grows, so the backlog cannot.
    /// </summary>
    [Fact]
    public void AnonymousFinancialEndpointsDoNotIncrease()
    {
        const int Baseline = 475;

        var counts = FinancialControllers()
            .Select(f => (Name: f.Name, Count: CountMethodLevelAllowAnonymous(f)))
            .Where(x => x.Count > 0)
            .ToList();

        var total = counts.Sum(x => x.Count);

        Assert.True(
            total <= Baseline,
            $"Anonymous endpoints on financial controllers rose from {Baseline} to {total}. "
            + "An unauthenticated financial endpoint must verify a signature or require [Authorize]. "
            + "Worst offenders:"
            + Environment.NewLine
            + string.Join(
                Environment.NewLine,
                counts.OrderByDescending(x => x.Count)
                      .Take(5)
                      .Select(x => $"  - {x.Name}: {x.Count}")));
    }

    [Fact]
    public void OpenBankingNostroAccountsRequiresAuthentication()
    {
        var controller = typeof(KoreNet.API.Controllers.OpenBankingController);
        var action = controller.GetMethod("GetAllNostroAccounts");
        Assert.NotNull(action);
        var metadata = controller.GetCustomAttributes(inherit: true)
            .Concat(action!.GetCustomAttributes(inherit: true));
        Assert.Contains(metadata, attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAuthorizeData);
        Assert.DoesNotContain(metadata, attribute =>
            attribute is Microsoft.AspNetCore.Authorization.IAllowAnonymous);
    }
}
