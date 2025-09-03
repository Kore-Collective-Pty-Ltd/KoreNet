<<<<<<< HEAD
using Microsoft.AspNetCore.Mvc.Testing;
using System.Text.Json;
using System.Threading.Tasks;
using Xunit;

namespace KoreNet.API.Tests
{
    public class KoreIdControllerTests : IClassFixture<WebApplicationFactory<Program>>
    {
        private readonly HttpClient _client;

        public KoreIdControllerTests(WebApplicationFactory<Program> factory)
        {
            _client = factory.CreateClient();
        }

        [Fact]
        public async Task Generate_ShouldReturnStructuredKoreIdResponse()
        {
            var response = await _client.GetAsync("/api/koreid/generate?type=Standard&entityType=corporate&verificationLevel=enhanced&legalName=Test%20Corp&jurisdiction=US");
            response.EnsureSuccessStatusCode();

            var content = await response.Content.ReadAsStringAsync();
            var json = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(json.TryGetProperty("identity", out var identity));
            Assert.True(identity.TryGetProperty("kore_id", out var koreIdProp));
            Assert.False(string.IsNullOrWhiteSpace(koreIdProp.GetString()));

            Assert.True(identity.TryGetProperty("entity_type", out var entityType));
            Assert.Equal("corporate", entityType.GetString());

            Assert.True(identity.TryGetProperty("verification_level", out var vlevel));
            Assert.Equal("enhanced", vlevel.GetString());

            Assert.True(json.TryGetProperty("entity_details", out var entityDetails));
            Assert.True(entityDetails.TryGetProperty("legal_name", out var legalName));
            Assert.Equal("Test Corp", legalName.GetString());

            Assert.True(entityDetails.TryGetProperty("jurisdiction", out var jurisdiction));
            Assert.Equal("US", jurisdiction.GetString());

            Assert.True(json.TryGetProperty("authorized_signatories", out var signatories));
            Assert.Equal(JsonValueKind.Array, signatories.ValueKind);

            Assert.True(json.TryGetProperty("compliance", out var compliance));
            Assert.Equal(JsonValueKind.Object, compliance.ValueKind);
        }
    }
}
||||||| merged common ancestors
=======
using Microsoft.AspNetCore.Mvc.Testing;
using System.Text.Json;
using System.Threading.Tasks;
using Xunit;

namespace KoreNet.API.Tests
{
    public class KoreIdControllerTests : IClassFixture<TestWebApplicationFactory>
    {
        private readonly HttpClient _client;

        public KoreIdControllerTests(TestWebApplicationFactory factory)
        {
            _client = factory.CreateClient();
        }

        [Fact]
        public async Task Generate_ShouldReturnStructuredKoreIdResponse()
        {
            var response = await _client.GetAsync("/api/koreid/generate?type=Standard&entityType=corporate&verificationLevel=enhanced&legalName=Test%20Corp&jurisdiction=US");
            response.EnsureSuccessStatusCode();

            var content = await response.Content.ReadAsStringAsync();
            var json = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(json.TryGetProperty("identity", out var identity));
            Assert.True(identity.TryGetProperty("kore_id", out var koreIdProp));
            Assert.False(string.IsNullOrWhiteSpace(koreIdProp.GetString()));

            Assert.True(identity.TryGetProperty("entity_type", out var entityType));
            Assert.Equal("corporate", entityType.GetString());

            Assert.True(identity.TryGetProperty("verification_level", out var vlevel));
            Assert.Equal("enhanced", vlevel.GetString());

            Assert.True(json.TryGetProperty("entity_details", out var entityDetails));
            Assert.True(entityDetails.TryGetProperty("legal_name", out var legalName));
            Assert.Equal("Test Corp", legalName.GetString());

            Assert.True(entityDetails.TryGetProperty("jurisdiction", out var jurisdiction));
            Assert.Equal("US", jurisdiction.GetString());

            Assert.True(json.TryGetProperty("authorized_signatories", out var signatories));
            Assert.Equal(JsonValueKind.Array, signatories.ValueKind);

            Assert.True(json.TryGetProperty("compliance", out var compliance));
            Assert.Equal(JsonValueKind.Object, compliance.ValueKind);
        }
    }
}
>>>>>>> origin/main
