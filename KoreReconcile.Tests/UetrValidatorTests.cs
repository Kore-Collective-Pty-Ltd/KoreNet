using Microsoft.Extensions.Logging;
using Moq;
using KoreReconcile.Core.Validation;

namespace KoreReconcile.Tests
{
    public class UetrValidatorTests
    {
        private readonly IUetrValidator _validator;

        public UetrValidatorTests()
        {
            var logger = new Mock<ILogger<UetrValidator>>();
            _validator = new UetrValidator(logger.Object);
        }

        [Fact]
        public void Validate_ValidUetr_ReturnsValid()
        {
            var uetr = "550e8400-e29b-41d4-a716-446655440000";
            var result = _validator.Validate(uetr);

            Assert.True(result.IsValid);
            Assert.False(result.IsTruncated);
            Assert.Equal(UetrErrorCode.None, result.ErrorCode);
            Assert.Equal(uetr.ToLowerInvariant(), result.NormalizedValue);
        }

        [Fact]
        public void Validate_UppercaseUetr_NormalizesToLowercase()
        {
            var uetr = "550E8400-E29B-41D4-A716-446655440000";
            var result = _validator.Validate(uetr);

            Assert.True(result.IsValid);
            Assert.Equal("550e8400-e29b-41d4-a716-446655440000", result.NormalizedValue);
        }

        [Fact]
        public void Validate_HexOnlyUetr_NormalizesToDashedUuid()
        {
            var uetr = "550e8400e29b41d4a716446655440000";
            var result = _validator.Validate(uetr);

            Assert.True(result.IsValid);
            Assert.Equal("550e8400-e29b-41d4-a716-446655440000", result.NormalizedValue);
        }

        [Fact]
        public void Validate_UrnUuidUetr_UnwrapsAndNormalizes()
        {
            var uetr = "urn:uuid:550e8400-e29b-41d4-a716-446655440000";
            var result = _validator.Validate(uetr);

            Assert.True(result.IsValid);
            Assert.Equal("550e8400-e29b-41d4-a716-446655440000", result.NormalizedValue);
        }

        [Fact]
        public void Validate_NonHexUetr_ReturnsInvalid()
        {
            var uetr = "l4iki0m6-915l-2j06-6m51-n1jn7l62kk42";
            var result = _validator.Validate(uetr);

            Assert.False(result.IsValid);
            Assert.Equal(UetrErrorCode.InvalidFormat, result.ErrorCode);
        }

        [Fact]
        public void Compare_HexVsDashedSameValue_ReturnsMatch()
        {
            var canonical = "550e8400-e29b-41d4-a716-446655440000";
            var observed = "550E8400E29B41D4A716446655440000";

            var result = _validator.Compare(canonical, observed);

            Assert.True(result.IsMatch);
            Assert.Equal(UetrMismatchType.None, result.MismatchType);
        }

        [Fact]
        public void Normalize_HexOnlyUetr_ReturnsDashedUuid()
        {
            var normalized = _validator.Normalize("550e8400e29b41d4a716446655440000");

            Assert.Equal("550e8400-e29b-41d4-a716-446655440000", normalized);
        }

        [Fact]
        public void Validate_NullUetr_ReturnsInvalid()
        {
            var result = _validator.Validate(null);

            Assert.False(result.IsValid);
            Assert.Equal(UetrErrorCode.Empty, result.ErrorCode);
        }

        [Fact]
        public void Validate_EmptyUetr_ReturnsInvalid()
        {
            var result = _validator.Validate("");

            Assert.False(result.IsValid);
            Assert.Equal(UetrErrorCode.Empty, result.ErrorCode);
        }

        [Fact]
        public void Validate_TruncatedUetr_35Chars_DetectsTruncation()
        {
            var uetr = "550e8400-e29b-41d4-a716-44665544000";
            var result = _validator.Validate(uetr);

            Assert.False(result.IsValid);
            Assert.True(result.IsTruncated);
            Assert.Equal(UetrErrorCode.Truncated, result.ErrorCode);
        }

        [Fact]
        public void Validate_InvalidFormat_ReturnsInvalid()
        {
            var uetr = "not-a-valid-uuid-format";
            var result = _validator.Validate(uetr);

            Assert.False(result.IsValid);
            Assert.Equal(UetrErrorCode.InvalidLength, result.ErrorCode);
        }

        [Fact]
        public void Validate_UetrWithWhitespace_TrimsAndValidates()
        {
            var uetr = "  550e8400-e29b-41d4-a716-446655440000  ";
            var result = _validator.Validate(uetr);

            Assert.True(result.IsValid);
            Assert.Equal("550e8400-e29b-41d4-a716-446655440000", result.NormalizedValue);
        }

        [Fact]
        public void Normalize_ValidUetr_ReturnsLowercase()
        {
            var uetr = "550E8400-E29B-41D4-A716-446655440000";
            var normalized = _validator.Normalize(uetr);

            Assert.Equal("550e8400-e29b-41d4-a716-446655440000", normalized);
        }

        [Fact]
        public void GenerateUetr_ReturnsValidUetr()
        {
            var uetr = _validator.GenerateUetr();

            Assert.NotNull(uetr);
            Assert.Equal(36, uetr.Length);
            Assert.True(_validator.IsValidFormat(uetr));
            Assert.Equal(uetr.ToLowerInvariant(), uetr);
        }

        [Fact]
        public void IsValidFormat_ValidUetr_ReturnsTrue()
        {
            var uetr = "550e8400-e29b-41d4-a716-446655440000";
            Assert.True(_validator.IsValidFormat(uetr));
        }

        [Fact]
        public void IsValidFormat_InvalidUetr_ReturnsFalse()
        {
            Assert.False(_validator.IsValidFormat("invalid"));
            Assert.False(_validator.IsValidFormat(null));
            Assert.False(_validator.IsValidFormat(""));
        }

        [Fact]
        public void IsTruncated_35CharUetr_ReturnsTrue()
        {
            var uetr = "550e8400-e29b-41d4-a716-44665544000";
            Assert.True(_validator.IsTruncated(uetr));
        }

        [Fact]
        public void IsTruncated_36CharUetr_ReturnsFalse()
        {
            var uetr = "550e8400-e29b-41d4-a716-446655440000";
            Assert.False(_validator.IsTruncated(uetr));
        }

        [Fact]
        public void Compare_IdenticalUetrs_ReturnsMatch()
        {
            var canonical = "550e8400-e29b-41d4-a716-446655440000";
            var observed = "550e8400-e29b-41d4-a716-446655440000";

            var result = _validator.Compare(canonical, observed);

            Assert.True(result.IsMatch);
            Assert.Equal(UetrMismatchType.None, result.MismatchType);
        }

        [Fact]
        public void Compare_CaseDifferentUetrs_ReturnsMatch()
        {
            var canonical = "550e8400-e29b-41d4-a716-446655440000";
            var observed = "550E8400-E29B-41D4-A716-446655440000";

            var result = _validator.Compare(canonical, observed);

            Assert.True(result.IsMatch);
        }

        [Fact]
        public void Compare_TruncatedObserved_DetectsTruncation()
        {
            var canonical = "550e8400-e29b-41d4-a716-446655440000";
            var observed = "550e8400-e29b-41d4-a716-44665544000";

            var result = _validator.Compare(canonical, observed);

            Assert.False(result.IsMatch);
            Assert.Equal(UetrMismatchType.ObservedTruncated, result.MismatchType);
        }

        [Fact]
        public void Compare_DifferentUetrs_ReturnsMismatch()
        {
            var canonical = "550e8400-e29b-41d4-a716-446655440000";
            var observed = "660e8400-e29b-41d4-a716-446655440000";

            var result = _validator.Compare(canonical, observed);

            Assert.False(result.IsMatch);
            Assert.Equal(UetrMismatchType.ValueMismatch, result.MismatchType);
        }
    }
}
