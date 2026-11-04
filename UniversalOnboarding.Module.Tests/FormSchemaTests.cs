using System.Text.Json.Nodes;
using FluentAssertions;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// §54 Configuration-as-Data: the same FormSchemaEngine catalogue that renders
/// the portal also validates backend payloads — these tests read the schema
/// exactly like both consumers do (via FormSchemaService).
/// </summary>
public class FormSchemaTests
{
    private readonly FormSchemaService _svc = new(new DsmHasher());

    private static int RequiredFieldCount(JsonObject schema)
        => schema["sections"]!.AsArray()
            .SelectMany(s => s!["fields"]!.AsArray())
            .Count(f => f!["required"]!.GetValue<bool>());

    [Fact]
    public async Task EveryKind_HasSchema_WithAtLeastOneRequiredField()
    {
        var kinds = await _svc.ListKindsAsync();
        kinds.Select(k => k!["kind"]!.GetValue<string>())
            .Should().BeEquivalentTo(Enum.GetNames<OnboardingKind>());

        foreach (var kind in Enum.GetValues<OnboardingKind>())
        {
            var schema = await _svc.GetSchemaAsync(kind.ToString());
            schema.Should().NotBeNull($"{kind} must expose a form schema");
            schema!["kind"]!.GetValue<string>().Should().Be(kind.ToString());
            schema["version"]!.GetValue<string>().Should().Be(FormSchemaEngine.Version);
            RequiredFieldCount(schema).Should().BeGreaterThanOrEqualTo(
                1, $"{kind} must require at least one field");
        }
    }

    [Fact]
    public async Task Validate_CatchesMissingRequired_BadEnum_AndBadPattern()
    {
        var result = await _svc.ValidatePayloadAsync("USER", new JsonObject
        {
            ["userType"] = "not_a_type",     // enum violation
            ["upn"] = "not-an-email"         // email pattern violation
            // displayName / roles / mfa / privilegedAccess omitted → required
        });

        result.Should().NotBeNull();
        result!.Valid.Should().BeFalse();
        result.Errors.Should().Contain(e => e.Code == "required" && e.Field == "displayName");
        result.Errors.Should().Contain(e => e.Code == "required" && e.Field == "roles");
        result.Errors.Should().Contain(e => e.Code == "enum" && e.Field == "userType");
        result.Errors.Should().Contain(e => e.Code == "pattern" && e.Field == "upn");
    }

    [Fact]
    public async Task Validate_RejectsArray_ForNonRepeatableScalar()
    {
        var result = await _svc.ValidatePayloadAsync("USER", new JsonObject
        {
            ["userType"] = "employee",
            ["displayName"] = new JsonArray("a", "b"), // scalar field, array value
            ["upn"] = "test.user@korenet.cloud",
            ["roles"] = new JsonArray("operator"),
            ["mfa"] = "totp",
            ["privilegedAccess"] = false
        });

        result!.Valid.Should().BeFalse();
        result.Errors.Should().ContainSingle(e => e.Code == "type" && e.Field == "displayName");
    }

    [Fact]
    public async Task Validate_AcceptsValidPayload_AndIgnoresHiddenConditionals()
    {
        var result = await _svc.ValidatePayloadAsync("USER", new JsonObject
        {
            ["userType"] = "employee",
            ["displayName"] = "Test User",
            ["upn"] = "test.user@korenet.cloud",
            ["roles"] = new JsonArray("operator"),
            ["mfa"] = "totp",
            ["privilegedAccess"] = false
            // transactionLimit is visibleWhen(signingAuthority=true) → hidden → ignored
        });

        result!.Valid.Should().BeTrue();
        result.Errors.Should().BeEmpty();
    }

    [Fact]
    public async Task Checksum_IsStableAcrossCalls_AndCaseInsensitive()
    {
        var a = await _svc.GetSchemaAsync("BANK");
        var b = await _svc.GetSchemaAsync("bank");

        var checksumA = a!["checksum"]!.GetValue<string>();
        var checksumB = b!["checksum"]!.GetValue<string>();
        checksumA.Should().HaveLength(64);       // SHA-256 hex
        checksumA.Should().Be(checksumB);        // canonical content hash is deterministic
        a!["fieldCount"]!.GetValue<int>().Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task Beneficiary_RequiresIbanOrAccount_AND_BicOrWallet()
    {
        // Both groups empty → two required_group errors.
        var none = await _svc.ValidatePayloadAsync("BENEFICIARY", new JsonObject());
        none!.Errors.Where(e => e.Code == "required_group").Select(e => e.Field)
            .Should().BeEquivalentTo("iban|account", "bic|wallet");

        // One group satisfied, the other still open.
        var ibanOnly = await _svc.ValidatePayloadAsync("BENEFICIARY",
            new JsonObject { ["iban"] = "DE89370400440532013000" });
        ibanOnly!.Errors.Where(e => e.Code == "required_group").Select(e => e.Field)
            .Should().BeEquivalentTo("bic|wallet");

        var walletOnly = await _svc.ValidatePayloadAsync("BENEFICIARY",
            new JsonObject { ["wallet"] = "0x1234567890abcdef1234567890abcdef12345678" });
        walletOnly!.Errors.Where(e => e.Code == "required_group").Select(e => e.Field)
            .Should().BeEquivalentTo("iban|account");

        // Either member satisfies its group: account + wallet clears both.
        var altIds = await _svc.ValidatePayloadAsync("BENEFICIARY", new JsonObject
        {
            ["account"] = "62012345678",
            ["wallet"] = "0x1234567890abcdef1234567890abcdef12345678"
        });
        altIds!.Errors.Should().NotContain(e => e.Code == "required_group");
    }

    [Fact]
    public async Task Beneficiary_FullyValidPayload_Passes()
    {
        var result = await _svc.ValidatePayloadAsync("BENEFICIARY", new JsonObject
        {
            ["name"] = "Acme Trading (Pty) Ltd",
            ["jurisdiction"] = "ZA",
            ["relationship"] = "supplier",
            ["purpose"] = "trade",
            ["bank"] = "First National Bank",
            ["account"] = "62012345678",
            ["bic"] = "FIRNZAJJ",
            ["currency"] = "ZAR",
            ["limits"] = 5000000
        });

        result!.Valid.Should().BeTrue();
        result.Errors.Should().BeEmpty();
    }

    [Fact]
    public async Task UiHints_MirrorSchemaSections_AndUnknownKindsFailClosed()
    {
        var hints = await _svc.UiHintsAsync("VENDOR");
        hints.Should().NotBeNull();
        var sections = hints!["sections"]!.AsArray();
        sections.Should().NotBeEmpty();
        sections.SelectMany(s => s!["fields"]!.AsArray())
            .Should().OnlyContain(f =>
                f!["key"] != null && f["label"] != null
                && f["type"] != null && f["order"] != null);

        (await _svc.GetSchemaAsync("HOLOGRAM")).Should().BeNull();
        (await _svc.UiHintsAsync("HOLOGRAM")).Should().BeNull();
        (await _svc.ValidatePayloadAsync("HOLOGRAM", new JsonObject())).Should().BeNull();
    }
}
