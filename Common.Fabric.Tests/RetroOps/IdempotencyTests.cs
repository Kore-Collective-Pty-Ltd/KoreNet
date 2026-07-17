using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Idempotency;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.RetroOps
{
    public class IdempotencyTests
    {
        [Fact]
        public void GenerateIdempotencyKey_SameInputs_ProducesSameKey()
        {
            var key1 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");
            
            var key2 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");

            Assert.Equal(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_DifferentTxId_ProducesDifferentKey()
        {
            var key1 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");
            
            var key2 = IdempotencyKeyGenerator.Generate(
                "TX002", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");

            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_DifferentUetr_ProducesDifferentKey()
        {
            var key1 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");
            
            var key2 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR002", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");

            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_DifferentAmount_ProducesDifferentKey()
        {
            var key1 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");
            
            var key2 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                2000.00m, "USD");

            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_DifferentCurrency_ProducesDifferentKey()
        {
            var key1 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");
            
            var key2 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "EUR");

            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_DifferentTimestamp_ProducesDifferentKey()
        {
            var key1 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");
            
            var key2 = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-02T12:00:00Z"),
                1000.00m, "USD");

            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void GenerateIdempotencyKey_LocaleIndependent()
        {
            var originalCulture = Thread.CurrentThread.CurrentCulture;
            try
            {
                Thread.CurrentThread.CurrentCulture = new System.Globalization.CultureInfo("de-DE");
                var key1 = IdempotencyKeyGenerator.Generate(
                    "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                    1000.50m, "USD");

                Thread.CurrentThread.CurrentCulture = new System.Globalization.CultureInfo("en-US");
                var key2 = IdempotencyKeyGenerator.Generate(
                    "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                    1000.50m, "USD");

                Assert.Equal(key1, key2);
            }
            finally
            {
                Thread.CurrentThread.CurrentCulture = originalCulture;
            }
        }

        [Fact]
        public void GenerateIdempotencyKey_ReturnsValidSha256Hash()
        {
            var key = IdempotencyKeyGenerator.Generate(
                "TX001", "UETR001", DateTime.Parse("2025-01-01T12:00:00Z"),
                1000.00m, "USD");

            Assert.Equal(64, key.Length);
            Assert.Matches("^[a-f0-9]+$", key);
        }
    }
}
