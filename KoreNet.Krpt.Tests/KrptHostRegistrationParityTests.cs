using System.Reflection;
using System.Text.RegularExpressions;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// <see cref="KrptHandlerRegistrationTests"/> asserts the aggregate <c>AddKrptTriggerHandlers</c>
/// covers every compiled handler. Production never calls that aggregate: the composition root
/// wires a hand-maintained list of per-family extensions instead. So the aggregate could gain a
/// family, the inventory test stay green, and the host still resolve nothing for it - which is how
/// ACB, SECURITY and LIQUIDITY (30 handlers) shipped compiled, listed and unregistered.
///
/// These tests read the real composition root and compare what it registers against the aggregate,
/// so the two registration paths cannot drift apart again.
/// </summary>
public sealed class KrptHostRegistrationParityTests
{
    private static string ProgramPath()
    {
        var dir = AppContext.BaseDirectory;
        while (dir is not null)
        {
            var candidate = Path.Combine(dir, "KoreNet.API", "Program.cs");
            if (File.Exists(candidate))
            {
                return candidate;
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException("Could not locate KoreNet.API/Program.cs.");
    }

    /// <summary>
    /// Replays the registration extensions the composition root actually calls. Reading the file
    /// rather than referencing KoreNet.API keeps this test in the leaf test project and, more
    /// importantly, measures the deployed wiring instead of a restatement of it.
    /// </summary>
    private static HashSet<Type> HostRegistered()
    {
        var program = File.ReadAllText(ProgramPath());
        var called = Regex.Matches(program, @"\b(AddKrpt\w+)\s*\(\s*builder\.Services\s*\)")
            .Select(match => match.Groups[1].Value)
            .ToHashSet(StringComparer.Ordinal);

        var services = new ServiceCollection();
        var invoked = 0;
        foreach (var method in typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => type is { IsClass: true, IsAbstract: true, IsSealed: true })
            .SelectMany(type => type.GetMethods(BindingFlags.Public | BindingFlags.Static))
            .Where(method => called.Contains(method.Name)
                && method.GetParameters() is [{ ParameterType: var p }] && p == typeof(IServiceCollection)))
        {
            method.Invoke(null, [services]);
            invoked++;
        }

        // A rename that silently matched nothing would otherwise read as "the host registers nothing",
        // which compares equal to an empty aggregate and passes for the wrong reason.
        Assert.True(invoked > 0, "No KRPT registration extension named in Program.cs could be invoked.");

        var registered = services
            .Where(descriptor => descriptor.ServiceType == typeof(IKrptTriggerHandler))
            .Select(descriptor => descriptor.ImplementationType!)
            .ToHashSet();

        // Several families are wired one AddTransient line at a time rather than through an
        // extension; counting only extensions would report those as unwired.
        var byName = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => type is { IsClass: true, IsAbstract: false })
            .GroupBy(type => type.Name, StringComparer.Ordinal)
            .ToDictionary(group => group.Key, group => group.First(), StringComparer.Ordinal);

        foreach (Match match in Regex.Matches(program, @"IKrptTriggerHandler,\s*[\w\.]*?(\w+)>\s*\(\s*\)"))
        {
            if (byName.TryGetValue(match.Groups[1].Value, out var type))
            {
                registered.Add(type);
            }
        }

        return registered;
    }

    /// <summary>
    /// Health probes the host resolves as concrete types for <c>KrptHealthController</c>. They are
    /// deliberately outside the aggregate - <see cref="KrptHandlerRegistrationTests"/> excludes them
    /// as controller-constructed - so the reverse parity check must not read them as host-only drift.
    /// </summary>
    private static readonly HashSet<string> HostOnlyByDesign = new(StringComparer.Ordinal)
    {
        "KrptSystemHealthCheckHandler",
        "KrptSystemReadinessHandler",
        "KrptSystemLivenessHandler",
        "KrptSystemDegradedHandler",
    };

    private static HashSet<Type> AggregateRegistered()
    {
        var services = new ServiceCollection();
        services.AddKrptTriggerHandlers();
        return [.. services
            .Where(descriptor => descriptor.ServiceType == typeof(IKrptTriggerHandler))
            .Select(descriptor => descriptor.ImplementationType!)];
    }

    /// <summary>A handler the aggregate claims but the host never wires refuses as unimplemented in production.</summary>
    [Fact]
    public void The_composition_root_registers_every_handler_the_aggregate_declares()
    {
        var missing = AggregateRegistered().Except(HostRegistered())
            .Select(type => type.Name).OrderBy(name => name, StringComparer.Ordinal).ToArray();

        Assert.True(missing.Length == 0,
            $"Compiled, declared in AddKrptTriggerHandlers, and NOT registered by KoreNet.API/Program.cs: {string.Join(", ", missing)}");
    }

    /// <summary>
    /// The reverse direction: a family wired only in the host escapes the inventory test, so its
    /// handlers are never checked for a duplicate or absent canonical id.
    /// </summary>
    [Fact]
    public void The_composition_root_registers_nothing_the_aggregate_omits()
    {
        var unlisted = HostRegistered().Except(AggregateRegistered())
            .Select(type => type.Name)
            .Where(name => !HostOnlyByDesign.Contains(name))
            .OrderBy(name => name, StringComparer.Ordinal).ToArray();

        Assert.True(unlisted.Length == 0,
            $"Registered by KoreNet.API/Program.cs but absent from AddKrptTriggerHandlers: {string.Join(", ", unlisted)}");
    }

    /// <summary>
    /// A handler resolves only if its family audit sink resolves too, so an unregistered sink turns
    /// a registered handler into a resolution failure at first dispatch rather than at startup.
    /// </summary>
    [Fact]
    public void Every_audit_sink_a_registered_handler_depends_on_is_wired_by_the_composition_root()
    {
        var program = File.ReadAllText(ProgramPath());
        var required = HostRegistered()
            .SelectMany(type => type.GetConstructors())
            .SelectMany(constructor => constructor.GetParameters())
            .Select(parameter => parameter.ParameterType)
            .Where(type => type.IsInterface && type.Name.StartsWith("IKrpt", StringComparison.Ordinal)
                && type.Name.EndsWith("AuditSink", StringComparison.Ordinal))
            .Select(type => type.Name)
            .Distinct(StringComparer.Ordinal)
            .OrderBy(name => name, StringComparer.Ordinal)
            .ToArray();

        Assert.NotEmpty(required);

        var unwired = required
            .Where(name => !Regex.IsMatch(program, $@"AddTransient<[\w\.]*\b{Regex.Escape(name)}\b>"))
            .ToArray();

        Assert.True(unwired.Length == 0,
            $"Registered handlers depend on audit sinks the composition root never registers: {string.Join(", ", unwired)}");
    }
}
