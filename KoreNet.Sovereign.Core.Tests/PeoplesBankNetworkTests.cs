using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Tests;

public class PeoplesBankNetworkTests
{
    [Fact]
    public void PeoplesBankNetwork_Creation_ShouldHaveDefaultValues()
    {
        var network = new PeoplesBankNetwork();

        network.Id.Should().NotBeEmpty();
        network.Name.Should().Be("Kore Nation People's Bank Network");
        network.Code.Should().Be("KNPBN");
        network.BaseCurrency.Should().Be("EUR");
        network.IsActive.Should().BeTrue();
        network.Members.Should().BeEmpty();
        network.Services.Should().BeEmpty();
        network.Settlements.Should().BeEmpty();
    }

    [Fact]
    public void NetworkMember_ShouldTrackMembership()
    {
        var member = new NetworkMember
        {
            MemberCode = "BANK-001",
            InstitutionName = "Test People's Bank",
            SwiftCode = "TESTUS33",
            MemberType = PeoplesBankMemberType.FULL_MEMBER,
            JoinedAtUtc = DateTime.UtcNow
        };

        member.MemberType.Should().Be(PeoplesBankMemberType.FULL_MEMBER);
        member.IsActive.Should().BeTrue();
    }

    [Theory]
    [InlineData(PeoplesBankMemberType.FULL_MEMBER)]
    [InlineData(PeoplesBankMemberType.ASSOCIATE)]
    [InlineData(PeoplesBankMemberType.CORRESPONDENT)]
    [InlineData(PeoplesBankMemberType.OBSERVER)]
    [InlineData(PeoplesBankMemberType.AGENT)]
    [InlineData(PeoplesBankMemberType.CLEARING_MEMBER)]
    [InlineData(PeoplesBankMemberType.SETTLEMENT_MEMBER)]
    [InlineData(PeoplesBankMemberType.SUSPENDED)]
    public void NetworkMember_ShouldSupportAllMembershipTypes(PeoplesBankMemberType type)
    {
        var member = new NetworkMember { MemberType = type };
        member.MemberType.Should().Be(type);
    }

    [Fact]
    public void NetworkService_ShouldDefineCapabilities()
    {
        var service = new NetworkService
        {
            ServiceCode = "SVC-001",
            ServiceName = "Real-Time Gross Settlement",
            ServiceType = "RTGS",
            MinimumAmount = 1000m,
            MaximumAmount = 1000000000m
        };

        service.ServiceType.Should().Be("RTGS");
        service.IsActive.Should().BeTrue();
    }

    [Fact]
    public void SettlementInstruction_ShouldTrackStatus()
    {
        var instruction = new SettlementInstruction
        {
            InstructionNumber = "SI-2026-001",
            PayerMemberId = new Guid(RandomNumberGenerator.GetBytes(16)),
            PayeeMemberId = new Guid(RandomNumberGenerator.GetBytes(16)),
            Amount = 1000000m,
            Currency = "EUR",
            PaymentMethod = "RTGS"
        };

        instruction.InstructionStatus.Should().Be("PENDING");
    }

    [Fact]
    public void CorrespondentRelationship_ShouldDefineTerms()
    {
        var relationship = new CorrespondentRelationship
        {
            RelationshipCode = "CR-001",
            PrincipalMemberId = new Guid(RandomNumberGenerator.GetBytes(16)),
            CorrespondentMemberId = new Guid(RandomNumberGenerator.GetBytes(16)),
            RelationshipType = "NOSTRO_VOSTRO"
        };

        relationship.RelationshipType.Should().Be("NOSTRO_VOSTRO");
        relationship.IsActive.Should().BeTrue();
    }

    [Fact]
    public void NetworkSettlement_ShouldCalculatePositions()
    {
        var settlement = new NetworkSettlement
        {
            SettlementNumber = "NS-2026-001",
            SettlementType = "MULTILATERAL",
            SettlementCycle = "T+0",
            TotalGrossValue = 10000000000m,
            TotalNetValue = 500000000m,
            Currency = "EUR"
        };

        settlement.TotalNetValue.Should().BeLessThan(settlement.TotalGrossValue);
        settlement.SettlementStatus.Should().Be("PENDING");
    }

    [Fact]
    public void SettlementPosition_ShouldTrackNetPosition()
    {
        var position = new SettlementPosition
        {
            MemberId = new Guid(RandomNumberGenerator.GetBytes(16)),
            MemberCode = "BANK-001",
            GrossPayable = 5000000m,
            GrossReceivable = 4500000m,
            NetPosition = -500000m,
            Currency = "EUR"
        };

        position.NetPosition.Should().Be(position.GrossReceivable - position.GrossPayable);
        position.IsSettled.Should().BeFalse();
    }

    [Fact]
    public void NetworkAgreement_ShouldDefineTerms()
    {
        var agreement = new NetworkAgreement
        {
            AgreementNumber = "NA-2026-001",
            AgreementType = "MEMBERSHIP",
            Title = "Network Membership Agreement",
            EffectiveDateUtc = DateTime.UtcNow
        };

        agreement.IsActive.Should().BeTrue();
        agreement.Signatures.Should().BeEmpty();
    }

    [Fact]
    public void MemberAccount_ShouldTrackDetails()
    {
        var account = new MemberAccount
        {
            AccountType = "SETTLEMENT",
            AccountNumber = "123456789",
            AccountName = "Settlement Account",
            Currency = "EUR",
            Iban = "DE89370400440532013000"
        };

        account.IsActive.Should().BeTrue();
        account.Iban.Should().StartWith("DE");
    }
}
