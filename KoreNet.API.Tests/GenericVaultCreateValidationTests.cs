using Fabric.Data.Data.Models;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class GenericVaultCreateValidationTests
{
    [Fact]
    public void ValidOperationalRequest_IsNormalized()
    {
        var valid = GenericVaultCreateValidator.TryNormalize(
            " bryanvault ",
            "human-owner",
            "zar",
            "operational",
            0,
            null,
            out var vaultName,
            out var ownerId,
            out var currency,
            out var vaultType,
            out var error);

        Assert.True(valid);
        Assert.Equal("bryanvault", vaultName);
        Assert.Equal("human-owner", ownerId);
        Assert.Equal("ZAR", currency);
        Assert.Equal(VaultType.Operational, vaultType);
        Assert.Empty(error);
    }

    [Theory]
    [InlineData("", "human-owner", "ZAR", "OPERATIONAL", 0, "Vault name is required")]
    [InlineData("bryanvault", "", "ZAR", "OPERATIONAL", 0, "Owner ID is required")]
    [InlineData("bryanvault", "human-owner", "ZA", "OPERATIONAL", 0, "Currency must be a three-letter code")]
    [InlineData("bryanvault", "human-owner", "ZAR", "UNKNOWN", 0, "Vault type is invalid")]
    [InlineData("bryanvault", "human-owner", "ZAR", "OPERATIONAL", 1, "Initial balance must be zero; fund the vault through an audited deposit")]
    public void InvalidRequest_FailsClosed(
        string vaultName,
        string ownerId,
        string currency,
        string vaultType,
        double initialBalance,
        string expectedError)
    {
        var valid = GenericVaultCreateValidator.TryNormalize(
            vaultName,
            ownerId,
            currency,
            vaultType,
            initialBalance,
            null,
            out _,
            out _,
            out _,
            out _,
            out var error);

        Assert.False(valid);
        Assert.Equal(expectedError, error);
    }

    [Fact]
    public void OversizedVaultId_FailsClosed()
    {
        var valid = GenericVaultCreateValidator.TryNormalize(
            "bryanvault",
            "human-owner",
            "ZAR",
            "OPERATIONAL",
            0,
            new string('V', 35),
            out _,
            out _,
            out _,
            out _,
            out var error);

        Assert.False(valid);
        Assert.Equal("Vault ID cannot exceed 34 characters", error);
    }
}