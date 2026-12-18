using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// Guards for the second wave of manufactured-approval fixes, beyond the NowPayments
/// controller copies covered by ManufacturedApprovalFailClosedTests:
///
///   - ManagementController.force-vault-payment counted caller-supplied strings as
///     approvals and executed; its transaction id was a fixed GUID.
///   - ManagementController.approve-transaction verified the signature against a
///     caller-nominated signer id and a 0x01,0x02,0x03 default in the request model.
///   - Management.razor minted AUTO_SIGNATURE_* / DEFAULT_AUTO_SIGNATURE / random
///     bytes and shipped them as AutomaticSignatures.
///   - Vault.razor minted a random LICK signature and a random signer GUID.
///   - Request models across the codebase defaulted a missing signature to the
///     magic bytes { 0x01, 0x02, 0x03 }.
/// </summary>
public sealed class ApprovalSurfacesFailClosedTests
{
    private static readonly string[] ManagementControllers =
    [
        "Sentinel/API/Controllers/ManagementController.cs",
        "SentinelWebApi/Controllers/ManagementController.cs",
    ];

    private static readonly string[] RazorPages =
    [
        "Sentinel/Web/Pages/Management.razor",
        "Sentinel/Web/Pages/Vault.razor",
        "SentinelWebApp/Pages/Management.razor",
        "SentinelWebApp/Pages/Vault.razor",
    ];

    private static readonly string[] SignatureDefaultModels =
    [
        "Sentinel/Core/Models/VaultManagement.cs",
        "Sentinel/Core/Models/VaultModels.cs",
        "Sentinel/Core/Models/PhilippineBankTransferRequest.cs",
        "Sentinel.Core/Models/VaultManagement.cs",
        "Sentinel.Core/Models/VaultModels.cs",
        "Sentinel.Core/Models/PhilippineBankTransferRequest.cs",
        "SentinelMobileApp/Models/VaultModels.cs",
    ];

    public static TheoryData<string> Controllers() => Data(ManagementControllers);
    public static TheoryData<string> Pages() => Data(RazorPages);
    public static TheoryData<string> Models() => Data(SignatureDefaultModels);

    private static TheoryData<string> Data(IEnumerable<string> paths)
    {
        var data = new TheoryData<string>();
        foreach (var p in paths)
        {
            data.Add(p);
        }

        return data;
    }

    private static string Source(string relative)
    {
        var dir = AppContext.BaseDirectory;
        while (dir is not null)
        {
            var candidate = Path.Combine(dir, relative.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(candidate))
            {
                return File.ReadAllText(candidate);
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException($"Could not locate {relative}.");
    }

    private static int Occurrences(string haystack, string needle)
    {
        var count = 0;
        for (var i = haystack.IndexOf(needle, StringComparison.Ordinal); i >= 0;
             i = haystack.IndexOf(needle, i + needle.Length, StringComparison.Ordinal))
        {
            count++;
        }

        return count;
    }

    [Theory]
    [MemberData(nameof(Controllers))]
    public void Force_vault_payment_requires_verified_approvals(string relative)
    {
        var src = Source(relative);

        Assert.Contains("await UnverifiedApprovalReason(\"Bryan\", \"GeneralBenjii\")", src, StringComparison.Ordinal);
        Assert.Contains("return StatusCode(403, new { error = \"Approval not verified\"", src, StringComparison.Ordinal);
        Assert.DoesNotContain("AutomaticSignatures?.Count", src, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(Controllers))]
    public void Approve_transaction_resolves_the_signer_server_side(string relative)
    {
        var src = Source(relative);

        // The caller may name the approver, but never the key that verifies it.
        Assert.Contains("MultisigApproverResolver.ResolveSignerId(_configuration, request.ApproverName)", src, StringComparison.Ordinal);
        Assert.DoesNotContain("ValidateSignatureAsync(request.Signature, request.SignerId)", src, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(Pages))]
    public void Ui_pages_do_not_mint_signatures(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("RandomNumberGenerator.GetBytes", src, StringComparison.Ordinal);
        Assert.DoesNotContain("AUTO_SIGNATURE_", src, StringComparison.Ordinal);
        Assert.DoesNotContain("DEFAULT_AUTO_SIGNATURE", src, StringComparison.Ordinal);
        Assert.DoesNotContain("LICK_SIGNATURE_BASE64", src, StringComparison.Ordinal);
    }

    [Fact]
    public void Management_page_sends_approvals_in_the_verified_header()
    {
        foreach (var page in RazorPages.Where(p => p.EndsWith("Management.razor", StringComparison.Ordinal)))
        {
            Assert.Contains("X-Kore-Approvals", Source(page), StringComparison.Ordinal);
        }
    }

    [Theory]
    [MemberData(nameof(Models))]
    public void No_model_defaults_a_signature_to_magic_bytes(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("0x01, 0x02, 0x03", src, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(Controllers))]
    public void Management_controllers_do_not_mint_approvals(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("GetEnvironmentVariable($\"AUTO_SIGNATURE_", src, StringComparison.Ordinal);
        Assert.DoesNotContain("GetEnvironmentVariable(\"DEFAULT_AUTO_SIGNATURE\")", src, StringComparison.Ordinal);
        Assert.DoesNotContain("RandomNumberGenerator.GetBytes", src, StringComparison.Ordinal);
    }
}
