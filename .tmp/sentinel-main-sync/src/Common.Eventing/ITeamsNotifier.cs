namespace KoreNet.Common.Eventing;

public interface ITeamsNotifier
{
    Task NotifyAsync(ErrorEvent error, CancellationToken ct = default);
}
