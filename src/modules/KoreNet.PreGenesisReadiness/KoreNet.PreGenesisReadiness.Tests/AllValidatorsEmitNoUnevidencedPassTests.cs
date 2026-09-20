using System.Reflection;
using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

/// <summary>
/// Runs every validator that can be constructed without external dependencies and asserts
/// none of them reports a pass it cannot evidence.
/// </summary>
public sealed class AllValidatorsEmitNoUnevidencedPassTests
{
    public static TheoryData<Type> SelfContainedValidators()
    {
        var data = new TheoryData<Type>();
        foreach (var type in ValidatorTypes().Where(CanConstructWithoutDependencies))
        {
            data.Add(type);
        }
        return data;
    }

    [Theory]
    [MemberData(nameof(SelfContainedValidators))]
    public async Task Validator_Emits_No_Pass_Without_Evidence(Type validatorType)
    {
        var validator = (IReadinessValidator)Construct(validatorType);

        var result = await validator.ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        // Zero passes is a valid outcome, so assert the absence of a bad pass rather than
        // a property of the passing set — OnlyContain throws on an empty collection.
        result.Checks.Should().NotContain(
            c => c.Status == CheckStatus.Passed && !c.IsEvidenced,
            "a passing check must record what it observed");
    }

    [Fact]
    public void Every_Validator_Is_Covered_Or_Explicitly_Excluded()
    {
        var all = ValidatorTypes().ToList();
        var covered = all.Where(CanConstructWithoutDependencies).ToList();
        var excluded = all.Except(covered).Select(t => t.Name).ToList();

        all.Should().HaveCountGreaterThan(20, "the module declares 22 validators");

        // LedgerIntegrityValidator needs a probe and has its own dedicated test class.
        excluded.Should().BeEquivalentTo(new[] { nameof(LedgerIntegrityValidator) });
    }

    /// <summary>
    /// The pre-fix behaviour: validators asserting without evidence produced a clean pass.
    /// They must now produce none.
    /// </summary>
    [Theory]
    [MemberData(nameof(SelfContainedValidators))]
    public async Task Validator_Cannot_Be_Classified_Ready_On_Unevidenced_Checks(Type validatorType)
    {
        var validator = (IReadinessValidator)Construct(validatorType);

        var result = await validator.ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        var unevidencedBlockers = result.Checks.Count(c => c.IsGenesisBlocker && !c.IsEvidenced);
        if (unevidencedBlockers > 0)
        {
            ReadinessClassifier.Classify(result.Checks).Classification
                .Should().Be(ReadinessClassification.NotReady);
        }
    }

    private static IEnumerable<Type> ValidatorTypes() =>
        typeof(LedgerIntegrityValidator).Assembly
            .GetTypes()
            .Where(t => t is { IsClass: true, IsAbstract: false } && typeof(IReadinessValidator).IsAssignableFrom(t));

    private static ConstructorInfo SingleConstructor(Type type) =>
        type.GetConstructors().Single();

    private static bool CanConstructWithoutDependencies(Type type) =>
        SingleConstructor(type).GetParameters()
            .All(p => IsLogger(p.ParameterType) || p.IsOptional);

    private static bool IsLogger(Type type) =>
        type.IsGenericType && type.GetGenericTypeDefinition() == typeof(Microsoft.Extensions.Logging.ILogger<>);

    private static object Construct(Type validatorType)
    {
        var ctor = SingleConstructor(validatorType);
        var args = ctor.GetParameters().Select(object? (p) =>
        {
            if (IsLogger(p.ParameterType))
            {
                var loggerType = typeof(Microsoft.Extensions.Logging.Logger<>)
                    .MakeGenericType(p.ParameterType.GetGenericArguments()[0]);
                return Activator.CreateInstance(loggerType, NullLoggerFactory.Instance);
            }
            return p.IsOptional ? p.DefaultValue : null;
        }).ToArray();

        return ctor.Invoke(args);
    }
}
