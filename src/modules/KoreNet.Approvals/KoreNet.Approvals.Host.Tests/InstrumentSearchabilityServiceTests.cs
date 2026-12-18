using System.Text.Json;
using FluentAssertions;
using KoreNet.Approvals.Host.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Approvals.Host.Tests;

public sealed class InstrumentSearchabilityServiceTests : IDisposable
{
    private readonly string _tempDirectory = Path.Combine(Path.GetTempPath(), $"instrument-searchability-tests-{Guid.NewGuid():N}");

    [Fact]
    public async Task SearchAsync_DefaultsIsinToImmutable_WhenNoOverrideIsPresent()
    {
        Directory.CreateDirectory(_tempDirectory);
        var proofPath = Path.Combine(_tempDirectory, "proof.json");
        var registryPath = Path.Combine(_tempDirectory, "registry.json");

        await File.WriteAllTextAsync(proofPath, BuildProofJson(new
        {
            isin = "US1234567890",
            instrument_type = "NCD",
            issuer = "Issuer A",
            holder = "Holder A",
            deposit_reference = "DEP-1",
            status = "REGISTERED",
            searchable_identifiers = new
            {
                isin = "US1234567890",
                cusip = "",
                cins = "",
                bloomberg = "BBG-US1234567890",
                euroclear = "ECL-US1234567890",
                clearstream = "CST-US1234567890",
                oin = "OIN-US1234567890",
                listing = "Clearstream Banking S.A.",
            },
            additional_data = new { listing = "Clearstream Banking S.A." },
        }));

        await File.WriteAllTextAsync(registryPath, BuildRegistryJson(new
        {
            isin = "US1234567890",
            searchable_identifiers = new
            {
                cusip = "123456789",
                cins = "C12345678",
                listing = "Clearstream Banking S.A.",
            },
            additional_data = new
            {
                binance_ref = "BIN-US1234567890",
                okx_ref = "OKX-US1234567890",
            },
            tokenization = new
            {
                exchanges = new[] { "BINANCE", "OKX" },
            },
        }));

        var service = CreateService(proofPath, registryPath);

        var response = await service.SearchAsync(null, "all", 50, CancellationToken.None);

        response.Records.Should().ContainSingle();
        response.Records[0].IsinImmutable.Should().BeTrue();
        response.Records[0].IsinMutabilityNote.Should().Contain("immutable by default");
        response.Summary.CinsCount.Should().Be(1);
        response.Summary.BinanceCount.Should().Be(1);
        response.Summary.OkxCount.Should().Be(1);
        response.Summary.ExchangeTaggedCount.Should().Be(1);
    }

    [Fact]
    public async Task SearchAsync_AllowsExplicitMutableOverride_FromRegistryAdditionalData()
    {
        Directory.CreateDirectory(_tempDirectory);
        var proofPath = Path.Combine(_tempDirectory, "proof.json");
        var registryPath = Path.Combine(_tempDirectory, "registry.json");

        await File.WriteAllTextAsync(proofPath, BuildProofJson(new
        {
            isin = "US0987654321",
            instrument_type = "NCD",
            issuer = "Issuer B",
            holder = "Holder B",
            deposit_reference = "DEP-2",
            status = "REGISTERED",
            searchable_identifiers = new
            {
                isin = "US0987654321",
                cusip = "",
                cins = "",
                bloomberg = "BBG-US0987654321",
                euroclear = "ECL-US0987654321",
                clearstream = "CST-US0987654321",
                oin = "OIN-US0987654321",
                listing = "Euroclear",
            },
            additional_data = new { listing = "Euroclear" },
        }));

        await File.WriteAllTextAsync(registryPath, BuildRegistryJson(new
        {
            isin = "US0987654321",
            searchable_identifiers = new
            {
                cusip = "098765432",
                cins = "C09876543",
                listing = "Euroclear",
            },
            additional_data = new
            {
                allow_isin_reissue = true,
            },
            tokenization = new
            {
                exchanges = Array.Empty<string>(),
            },
        }));

        var service = CreateService(proofPath, registryPath);

        var response = await service.SearchAsync(null, "all", 50, CancellationToken.None);

        response.Records.Should().ContainSingle();
        response.Records[0].IsinImmutable.Should().BeFalse();
        response.Records[0].IsinMutabilityNote.Should().Contain("registry additional_data.allow_isin_reissue");
    }

    [Fact]
    public async Task SearchAsync_GapsFilterFlagsMissingCinsVenueAndExchangeCoverage()
    {
        Directory.CreateDirectory(_tempDirectory);
        var proofPath = Path.Combine(_tempDirectory, "proof.json");
        var registryPath = Path.Combine(_tempDirectory, "registry.json");

        await File.WriteAllTextAsync(proofPath, BuildProofJson(new
        {
            isin = "US1111111111",
            instrument_type = "NCD",
            issuer = "Issuer C",
            holder = "Holder C",
            deposit_reference = "DEP-3",
            status = "REGISTERED",
            searchable_identifiers = new
            {
                isin = "US1111111111",
                cusip = "111111111",
                cins = "",
                bloomberg = "BBG-US1111111111",
                euroclear = "ECL-US1111111111",
                clearstream = "CST-US1111111111",
                oin = "OIN-US1111111111",
                listing = "",
            },
            additional_data = new { },
        }));

        await File.WriteAllTextAsync(registryPath, BuildRegistryJson(new
        {
            isin = "US1111111111",
            searchable_identifiers = new
            {
                cusip = "111111111",
                cins = "",
                listing = "",
            },
            additional_data = new { },
            tokenization = new
            {
                exchanges = Array.Empty<string>(),
            },
        }));

        var service = CreateService(proofPath, registryPath);

        var response = await service.SearchAsync(null, "gaps", 50, CancellationToken.None);

        response.Records.Should().ContainSingle();
        response.Records[0].MissingIdentifiers.Should().Contain(new[] { "cins", "binance", "okx", "exchange" });
        response.Records[0].EscalationRequired.Should().BeTrue();
        response.Summary.UnresolvedCount.Should().Be(1);
    }

    [Fact]
    public async Task SearchAsync_IncludesRegistryOnlyIsins_WhenMissingFromProofArtifact()
    {
        Directory.CreateDirectory(_tempDirectory);
        var proofPath = Path.Combine(_tempDirectory, "proof.json");
        var registryPath = Path.Combine(_tempDirectory, "registry.json");

        await File.WriteAllTextAsync(proofPath, BuildProofJson(new
        {
            isin = "US1111111111",
            instrument_type = "NCD",
            issuer = "Issuer Existing",
            holder = "Holder Existing",
            deposit_reference = "DEP-EXISTING",
            status = "REGISTERED",
            searchable_identifiers = new
            {
                isin = "US1111111111",
                cusip = "",
                cins = "",
                bloomberg = "BBG-US1111111111",
                euroclear = "ECL-US1111111111",
                clearstream = "CST-US1111111111",
                oin = "",
                listing = "",
            },
            additional_data = new { },
        }));

        var registryPayload = new
        {
            isins = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase)
            {
                ["US1111111111"] = new
                {
                    isin = "US1111111111",
                    instrument_type = "NCD",
                    issuer = "Issuer Existing",
                    holder = "Holder Existing",
                    deposit_reference = "DEP-EXISTING",
                    status = "REGISTERED",
                    searchable_identifiers = new
                    {
                        isin = "US1111111111",
                        cusip = "",
                        cins = "",
                        bloomberg = "BBG-US1111111111",
                        euroclear = "ECL-US1111111111",
                        clearstream = "CST-US1111111111",
                        binance = "",
                        okx = "",
                        oin = "",
                        listing = "",
                    },
                    additional_data = new { },
                    tokenization = new { exchanges = Array.Empty<string>() },
                },
                ["GB9BAFA78579"] = new
                {
                    isin = "GB9BAFA78579",
                    instrument_type = "NCD",
                    issuer = "Issuer Registry Only",
                    holder = "Holder Registry Only",
                    deposit_reference = "DEP-REGISTRY-ONLY",
                    status = "REGISTERED",
                    searchable_identifiers = new
                    {
                        isin = "GB9BAFA78579",
                        cusip = "",
                        cins = "",
                        bloomberg = "GB9BAFA78579",
                        euroclear = "ECL-GB9BAFA78579",
                        clearstream = "CLR-GB9BAFA78579",
                        binance = "BIN-GB9BAFA78579",
                        okx = "OKX-GB9BAFA78579",
                        oin = "",
                        listing = "Clearstream Banking S.A.",
                    },
                    additional_data = new
                    {
                        listing = "Clearstream Banking S.A.",
                    },
                    tokenization = new { exchanges = new[] { "BINANCE", "OKX" } },
                },
            },
        };

        await File.WriteAllTextAsync(registryPath, JsonSerializer.Serialize(registryPayload));

        var service = CreateService(proofPath, registryPath);

        var response = await service.SearchAsync("GB9BAFA78579", "isin", 50, CancellationToken.None);

        response.Summary.TotalRecords.Should().Be(2);
        response.Records.Should().ContainSingle();
        response.Records[0].Isin.Should().Be("GB9BAFA78579");
        response.Records[0].ProviderStatuses.Isin.IsSearchable.Should().BeTrue();
        response.Records[0].ProviderStatuses.Bloomberg.IsSearchable.Should().BeTrue();
    }

    public void Dispose()
    {
        if (Directory.Exists(_tempDirectory))
        {
            Directory.Delete(_tempDirectory, recursive: true);
        }
    }

    private static InstrumentSearchabilityService CreateService(string proofPath, string registryPath)
    {
        var options = Options.Create(new SearchabilityOptions
        {
            ProofArtifactPath = proofPath,
            RegistryPath = registryPath,
        });

        return new InstrumentSearchabilityService(new HttpClient(), options, NullLogger<InstrumentSearchabilityService>.Instance);
    }

    private static string BuildProofJson(object record)
    {
        return JsonSerializer.Serialize(new
        {
            generated_at = "2026-05-12T00:00:00Z",
            summary = new
            {
                total_filtered_records = 1,
                searchable_identifier_presence = new
                {
                    isin = 1,
                    cusip = 0,
                    bloomberg = 1,
                    euroclear = 1,
                    clearstream = 1,
                },
                unresolved_provider_search_records = 0,
            },
            records = new[] { record },
        });
    }

    private static string BuildRegistryJson(object record)
    {
        return JsonSerializer.Serialize(new
        {
            isins = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase)
            {
                [GetIsin(record)] = record,
            },
        });
    }

    private static string GetIsin(object record)
    {
        return record.GetType().GetProperty("isin")?.GetValue(record)?.ToString()
            ?? throw new InvalidOperationException("Test record is missing an isin property.");
    }
}