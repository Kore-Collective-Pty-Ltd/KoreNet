namespace KoreNet.API.Services;

/// <summary>
/// No delegated-authority rule covers the payment, so no approval can be issued for it.
/// This is a policy denial, not a transient fault: retrying without a covering rule fails again.
/// </summary>
public sealed class ApprovalRuleRequiredException : InvalidOperationException
{
    public ApprovalRuleRequiredException(string message) : base(message)
    {
    }
}
