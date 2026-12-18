using System.Text.Json;
using FluentAssertions;
using KoreNet.Approvals.Application.Services;
using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Enums;
using KoreNet.Approvals.Host.Services;
using KoreNet.Common.Eventing;
using Xunit;

namespace KoreNet.Approvals.Host.Tests;

public class ApprovalMessageDispatcherTests
{
    private const string CorrelationId = "corr-123";

    private static readonly JsonSerializerOptions Web = new(JsonSerializerDefaults.Web);

    // Round-trips through JSON so the envelope's Payload becomes a JsonElement,
    // exactly as it arrives off the Service Bus at runtime.
    private static EventEnvelope Envelope(string type, object? payload)
    {
        var env = EventEnvelope.Create(type, payload);
        var json = JsonSerializer.Serialize(env, Web);
        return JsonSerializer.Deserialize<EventEnvelope>(json, Web)!;
    }

    [Fact]
    public async Task Request_message_calls_RequestApproval_and_returns_true()
    {
        var svc = new FakeApprovalsService();
        var payload = new ApprovalRequestMessage
        {
            TenantId = Guid.NewGuid(),
            SubjectType = ApprovalSubjectType.TreasurySwiftRequest,
            SubjectId = Guid.NewGuid(),
            PolicyKey = "swift.high-value",
            RequestedBy = "alice"
        };

        var handled = await ApprovalMessageDispatcher.DispatchAsync(
            ApprovalMessageTypes.Request, Envelope(ApprovalMessageTypes.Request, payload), svc, CorrelationId);

        handled.Should().BeTrue();
        svc.Calls.Should().ContainSingle().Which.Should().Be("Request");
        svc.LastRequestedBy.Should().Be("alice");
        svc.LastActor.Should().Be(ApprovalMessageDispatcher.ConsumerActor);
    }

    [Fact]
    public async Task Approve_message_calls_Approve_with_decidedBy()
    {
        var svc = new FakeApprovalsService();
        var id = Guid.NewGuid();
        var payload = new ApprovalDecisionMessage { ApprovalId = id, DecidedBy = "bob" };

        var handled = await ApprovalMessageDispatcher.DispatchAsync(
            ApprovalMessageTypes.Approve, Envelope(ApprovalMessageTypes.Approve, payload), svc, CorrelationId);

        handled.Should().BeTrue();
        svc.Calls.Should().ContainSingle().Which.Should().Be("Approve");
        svc.LastApprovalId.Should().Be(id);
        svc.LastApprovedBy.Should().Be("bob");
    }

    [Fact]
    public async Task Approve_message_without_decidedBy_throws_permanent()
    {
        var svc = new FakeApprovalsService();
        var payload = new ApprovalDecisionMessage { ApprovalId = Guid.NewGuid() };

        var act = () => ApprovalMessageDispatcher.DispatchAsync(
            ApprovalMessageTypes.Approve, Envelope(ApprovalMessageTypes.Approve, payload), svc, CorrelationId);

        var ex = await act.Should().ThrowAsync<ArgumentException>();
        ApprovalMessageDispatcher.IsPermanent(ex.Which).Should().BeTrue();
        svc.Calls.Should().BeEmpty();
    }

    [Fact]
    public async Task Decision_without_approvalId_throws_permanent()
    {
        var svc = new FakeApprovalsService();
        var payload = new ApprovalDecisionMessage { ApprovalId = Guid.Empty, Actor = "sys" };

        var act = () => ApprovalMessageDispatcher.DispatchAsync(
            ApprovalMessageTypes.Reject, Envelope(ApprovalMessageTypes.Reject, payload), svc, CorrelationId);

        await act.Should().ThrowAsync<ArgumentException>();
        svc.Calls.Should().BeEmpty();
    }

    [Theory]
    [InlineData("approvals.reject", "Reject")]
    [InlineData("approvals.cancel", "Cancel")]
    [InlineData("APPROVALS.REJECT", "Reject")] // case-insensitive routing
    public async Task Reject_and_cancel_route_correctly(string type, string expectedCall)
    {
        var svc = new FakeApprovalsService();
        var payload = new ApprovalDecisionMessage { ApprovalId = Guid.NewGuid(), Actor = "sys" };

        var handled = await ApprovalMessageDispatcher.DispatchAsync(type, Envelope(type, payload), svc, CorrelationId);

        handled.Should().BeTrue();
        svc.Calls.Should().ContainSingle().Which.Should().Be(expectedCall);
    }

    [Fact]
    public async Task Unknown_type_returns_false()
    {
        var svc = new FakeApprovalsService();

        var handled = await ApprovalMessageDispatcher.DispatchAsync(
            "approvals.explode", Envelope("approvals.explode", new { }), svc, CorrelationId);

        handled.Should().BeFalse();
        svc.Calls.Should().BeEmpty();
    }

    [Fact]
    public void IsPermanent_classifies_transient_vs_permanent()
    {
        ApprovalMessageDispatcher.IsPermanent(new ArgumentException()).Should().BeTrue();
        ApprovalMessageDispatcher.IsPermanent(new InvalidOperationException()).Should().BeTrue();
        ApprovalMessageDispatcher.IsPermanent(new JsonException()).Should().BeTrue();
        ApprovalMessageDispatcher.IsPermanent(new TimeoutException()).Should().BeFalse();
        ApprovalMessageDispatcher.IsPermanent(new HttpRequestException()).Should().BeFalse();
    }

    private sealed class FakeApprovalsService : IApprovalsService
    {
        public List<string> Calls { get; } = [];
        public string? LastRequestedBy { get; private set; }
        public string? LastActor { get; private set; }
        public Guid LastApprovalId { get; private set; }
        public string? LastApprovedBy { get; private set; }

        public Task<Approval> RequestApprovalAsync(
            Guid tenantId, ApprovalSubjectType subjectType, Guid subjectId,
            string policyKey, string requestedBy, string? requestPayloadJson = null,
            string? correlationId = null, DateTime? expiresAt = null,
            string actor = "system", CancellationToken ct = default)
        {
            Calls.Add("Request");
            LastRequestedBy = requestedBy;
            LastActor = actor;
            return Task.FromResult<Approval>(null!);
        }

        public Task<Approval> ApproveAsync(Guid id, string approvedBy, string actor, string? reason = null, CancellationToken ct = default)
        {
            Calls.Add("Approve");
            LastApprovalId = id;
            LastApprovedBy = approvedBy;
            LastActor = actor;
            return Task.FromResult<Approval>(null!);
        }

        public Task<Approval> RejectAsync(Guid id, string actor, string? reason = null, CancellationToken ct = default)
        {
            Calls.Add("Reject");
            LastApprovalId = id;
            LastActor = actor;
            return Task.FromResult<Approval>(null!);
        }

        public Task<Approval> CancelAsync(Guid id, string actor, CancellationToken ct = default)
        {
            Calls.Add("Cancel");
            LastApprovalId = id;
            LastActor = actor;
            return Task.FromResult<Approval>(null!);
        }

        public Task<Approval?> GetByIdAsync(Guid id, CancellationToken ct = default) => throw new NotSupportedException();
        public Task<IReadOnlyList<Approval>> GetPendingAsync(int limit = 100, CancellationToken ct = default) => throw new NotSupportedException();
        public Task<IReadOnlyList<Approval>> GetBySubjectAsync(ApprovalSubjectType subjectType, Guid subjectId, CancellationToken ct = default) => throw new NotSupportedException();
        public Task<IReadOnlyList<ApprovalQueueItemDto>> GetQueueAsync(ApprovalStatus? status = null, int limit = 100, CancellationToken ct = default) => throw new NotSupportedException();
        public Task<ApprovalQueueItemDto?> GetQueueItemAsync(Guid id, CancellationToken ct = default) => throw new NotSupportedException();
    }
}
