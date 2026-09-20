using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

/// <summary>
/// A validator must contain probe failures rather than propagate them. An exception escaping
/// <see cref="IReadinessValidator.ValidateAsync"/> destroys the whole domain result, which is
/// worse than a false pass — there is nothing left to report.
/// </summary>
public sealed class ValidatorFailureContainmentTests
{
    private static readonly Exception Unreachable = new TimeoutException("no route to host");

    public static TheoryData<string> ProbeBackedValidators() =>
        new() { nameof(PostgreSqlReadinessValidator), nameof(VaultTopologyValidator), nameof(LedgerIntegrityValidator) };

    [Theory]
    [MemberData(nameof(ProbeBackedValidators))]
    public async Task Validator_Does_Not_Throw_When_Every_Probe_Call_Fails(string validatorName)
    {
        var probe = new FakeFactProbe { Throws = Unreachable };
        IReadinessValidator validator = validatorName switch
        {
            nameof(PostgreSqlReadinessValidator) =>
                new PostgreSqlReadinessValidator(NullLogger<PostgreSqlReadinessValidator>.Instance, probe),
            nameof(VaultTopologyValidator) =>
                new VaultTopologyValidator(NullLogger<VaultTopologyValidator>.Instance, probe),
            nameof(LedgerIntegrityValidator) =>
                new LedgerIntegrityValidator(probe, NullLogger<LedgerIntegrityValidator>.Instance),
            _ => throw new ArgumentOutOfRangeException(nameof(validatorName)),
        };

        var act = async () => await validator.ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        var result = await act.Should().NotThrowAsync();
        result.Subject.Checks.Should().NotBeEmpty("a crashed domain reports nothing at all");
        result.Subject.Checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
        result.Subject.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}
