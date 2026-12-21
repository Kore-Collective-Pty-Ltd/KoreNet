using Xunit;
using KoreNet.Common.Core.Serialization;
using KoreNet.Common.Core.Models;

namespace KoreNet.Common.IntegrationTests;

public class SerializationTests
{
    [Fact]
    public void JsonDefaults_SerializeDeserialize_RoundTrips()
    {
        var corridor = new CorridorDefinition
        {
            CorridorId = "ZA-US-001",
            SourceInstitutionId = "INST001",
            DestinationInstitutionId = "INST002",
            SourceCountry = "ZA",
            DestinationCountry = "US",
            SourceCurrency = "ZAR",
            DestinationCurrency = "USD",
            RailType = "SWIFT"
        };
        var json = JsonDefaults.Serialize(corridor);
        var deserialized = JsonDefaults.Deserialize<CorridorDefinition>(json);
        Assert.NotNull(deserialized);
        Assert.Equal("ZA-US-001", deserialized!.CorridorId);
        Assert.Equal("SWIFT", deserialized.RailType);
    }

    [Fact]
    public void JsonDefaults_IgnoresNullProperties()
    {
        var result = Result<string>.Ok("test");
        var json = JsonDefaults.Serialize(result);
        Assert.DoesNotContain("errorCode", json);
        Assert.DoesNotContain("errorMessage", json);
    }
}
