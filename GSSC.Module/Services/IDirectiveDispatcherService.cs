using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IDirectiveDispatcherService
{
    Task<List<DirectiveRecord>> ExecuteDecisionAsync(string decisionId);
    Task<DirectiveRecord?> GetDirectiveAsync(string directiveId);
    Task<List<DirectiveRecord>> GetActiveDirectivesAsync();
    Task<DirectiveRecord> RollbackDirectiveAsync(string directiveId, string reason);
    Task<List<DirectiveRecord>> GetDirectivesByDecisionAsync(string decisionId);
}
