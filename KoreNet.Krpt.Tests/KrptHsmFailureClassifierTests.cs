using System.IO;
using System.Net.Http;
using System.Net.Sockets;
using KoreNet.API.Security;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// KRPT.CRYPTO.HSM_FAILURE is CRITICAL and SECURITY-classified, so the cost of a false positive
/// is an on-call engineer hunting hardware that is fine. These tests pin the classifier's one
/// job: only evidence that the module itself failed may reach that trigger.
/// </summary>
public sealed class KrptHsmFailureClassifierTests
{
    [Theory]
    [InlineData(401, KrptHsmFailureClass.Authorization, "HSM_UNAUTHENTICATED")]
    [InlineData(403, KrptHsmFailureClass.Authorization, "HSM_FORBIDDEN")]
    [InlineData(400, KrptHsmFailureClass.Configuration, "HSM_BAD_REQUEST")]
    [InlineData(404, KrptHsmFailureClass.Configuration, "HSM_KEY_NOT_FOUND")]
    [InlineData(409, KrptHsmFailureClass.Configuration, "HSM_KEY_STATE_CONFLICT")]
    [InlineData(408, KrptHsmFailureClass.Connectivity, "HSM_REQUEST_TIMEOUT")]
    [InlineData(429, KrptHsmFailureClass.Connectivity, "HSM_THROTTLED")]
    [InlineData(502, KrptHsmFailureClass.Connectivity, "HSM_UNAVAILABLE")]
    [InlineData(503, KrptHsmFailureClass.Connectivity, "HSM_UNAVAILABLE")]
    [InlineData(504, KrptHsmFailureClass.Connectivity, "HSM_UNAVAILABLE")]
    [InlineData(0, KrptHsmFailureClass.Connectivity, "HSM_TRANSPORT_FAILURE")]
    [InlineData(500, KrptHsmFailureClass.ModuleFailure, "HSM_INTERNAL_ERROR")]
    public void Each_status_is_attributed_to_what_it_actually_evidences(
        int status, KrptHsmFailureClass expected, string expectedCode)
    {
        Assert.True(KrptHsmFailureClassifier.TryClassifyResponse(status, out var failureClass, out var code));
        Assert.Equal(expected, failureClass);
        Assert.Equal(expectedCode, code);
    }

    /// <summary>
    /// The safety property, mechanical rather than promised in a comment: across every status a
    /// vault could return, 500 is the only one that may assert a module fault.
    /// </summary>
    [Fact]
    public void No_status_other_than_500_can_assert_a_module_failure()
    {
        var offenders = Enumerable.Range(0, 600)
            .Where(status => status != 500)
            .Where(status =>
            {
                KrptHsmFailureClassifier.TryClassifyResponse(status, out var failureClass, out _);
                return failureClass == KrptHsmFailureClass.ModuleFailure;
            })
            .ToArray();

        Assert.True(offenders.Length == 0,
            "These statuses would raise a CRITICAL hardware alert without evidence of a module "
            + "fault: " + string.Join(", ", offenders));
    }

    /// <summary>
    /// korenet-api holds no access policy on the premium vault, so this is the failure production
    /// would actually see first. It must not be a hardware alert.
    /// </summary>
    [Fact]
    public void The_failure_production_would_see_first_today_is_not_a_module_failure()
    {
        Assert.True(KrptHsmFailureClassifier.TryClassifyResponse(403, out var failureClass, out _));
        Assert.Equal(KrptHsmFailureClass.Authorization, failureClass);
    }

    /// <summary>A status carrying no attribution must assert nothing rather than guess.</summary>
    [Theory]
    [InlineData(200)]
    [InlineData(302)]
    [InlineData(418)]
    [InlineData(451)]
    [InlineData(501)]
    [InlineData(599)]
    public void An_unattributable_status_asserts_nothing(int status)
    {
        Assert.False(KrptHsmFailureClassifier.TryClassifyResponse(status, out var failureClass, out var code));
        Assert.Equal(KrptHsmFailureClass.None, failureClass);
        Assert.Equal(string.Empty, code);
    }

    private static readonly Exception[] TransportFaults =
    [
        new HttpRequestException("name resolution failed"),
        new SocketException(10060),
        new IOException("connection reset"),
        new TimeoutException("no response"),
    ];

    private static readonly Exception[] UnattributableFaults =
    [
        new OperationCanceledException(),
        new TaskCanceledException(),
        new InvalidOperationException("something nobody anticipated"),
        new NotSupportedException(),
    ];

    private static TheoryData<Exception> Rows(Exception[] faults)
    {
        var rows = new TheoryData<Exception>();
        foreach (var fault in faults)
        {
            rows.Add(fault);
        }

        return rows;
    }

    public static TheoryData<Exception> Transport() => Rows(TransportFaults);

    [Theory]
    [MemberData(nameof(Transport))]
    public void Transport_faults_never_reached_the_module(Exception error)
    {
        Assert.True(KrptHsmFailureClassifier.TryClassifyTransport(error, out var failureClass, out var code));
        Assert.Equal(KrptHsmFailureClass.Connectivity, failureClass);
        Assert.Equal("HSM_TRANSPORT_FAILURE", code);
    }

    /// <summary>
    /// Cancellation is the caller giving up, not the module failing, so it stays unclassified and
    /// propagates as cancellation.
    /// </summary>
    public static TheoryData<Exception> Unattributable() => Rows(UnattributableFaults);

    [Theory]
    [MemberData(nameof(Unattributable))]
    public void What_cannot_be_attributed_from_evidence_is_not_attributed(Exception error)
    {
        Assert.False(KrptHsmFailureClassifier.TryClassifyTransport(error, out var failureClass, out var code));
        Assert.Equal(KrptHsmFailureClass.None, failureClass);
        Assert.Equal(string.Empty, code);
    }

    /// <summary>
    /// No transport fault may assert a module failure: by definition it never reached the module.
    /// </summary>
    [Fact]
    public void No_transport_fault_can_assert_a_module_failure()
    {
        foreach (var error in TransportFaults.Concat(UnattributableFaults))
        {
            KrptHsmFailureClassifier.TryClassifyTransport(error, out var failureClass, out _);
            Assert.NotEqual(KrptHsmFailureClass.ModuleFailure, failureClass);
        }
    }

    /// <summary>
    /// The handler records only ModuleFailure, so the classifier must be able to produce it -
    /// otherwise the trigger is unreachable by construction and the wiring is theatre.
    /// </summary>
    [Fact]
    public void The_only_class_the_handler_records_is_one_the_classifier_can_actually_emit()
    {
        var emitted = Enumerable.Range(0, 600)
            .Select(status =>
            {
                KrptHsmFailureClassifier.TryClassifyResponse(status, out var failureClass, out _);
                return failureClass;
            })
            .Distinct()
            .ToArray();

        Assert.Contains(KrptHsmFailureClass.ModuleFailure, emitted);
        Assert.Contains(KrptHsmFailureClass.Authorization, emitted);
        Assert.Contains(KrptHsmFailureClass.Configuration, emitted);
        Assert.Contains(KrptHsmFailureClass.Connectivity, emitted);
        Assert.All(emitted, failureClass => Assert.True(Enum.IsDefined(failureClass)));
    }
}
