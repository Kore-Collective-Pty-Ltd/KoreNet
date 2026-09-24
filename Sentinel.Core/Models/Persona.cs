using System.Text.Json;

namespace Sentinel.Core.Models;

public abstract class Persona
{
    public string Name { get; protected set; } = string.Empty;
    public string Role { get; protected set; } = string.Empty;
    public string Description { get; protected set; } = string.Empty;
    public List<string> Specialties { get; protected set; } = new();
    public List<TrainingModule> TrainingModules { get; protected set; } = new();
    public PersonaStatus Status { get; set; } = PersonaStatus.Inactive;
    public DateTime LastTrainingDate { get; set; }
    public int TrainingCompletionPercentage { get; set; }
    public Dictionary<string, object> Metrics { get; set; } = new();

    protected Persona(string name, string role)
    {
        Name = name;
        Role = role;
    }

    public virtual async Task<ProcessResult> ExecuteTrainingModule(string moduleName)
    {
        var module = TrainingModules.FirstOrDefault(m => m.Name == moduleName);
        if (module == null)
        {
            return ProcessResult.Failed($"Training module '{moduleName}' not found for persona {Name}");
        }

        return await module.ExecuteAction();
    }

    public virtual async Task<List<ProcessResult>> ExecuteAllTrainingModules()
    {
        var results = new List<ProcessResult>();
        
        foreach (var module in TrainingModules)
        {
            var result = await ExecuteTrainingModule(module.Name);
            results.Add(result);
        }

        UpdateTrainingMetrics(results);
        return results;
    }

    private void UpdateTrainingMetrics(List<ProcessResult> results)
    {
        var successCount = results.Count(r => r.IsSuccess);
        TrainingCompletionPercentage = (int)((double)successCount / results.Count * 100);
        LastTrainingDate = DateTime.UtcNow;
        
        Metrics["LastTrainingResults"] = results.Select(r => new { r.IsSuccess, r.Message }).ToList();
        Metrics["SuccessRate"] = (double)successCount / results.Count;
    }
}

public class TrainingModule
{
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public Func<Task<ProcessResult>> ExecuteAction { get; set; } = () => Task.FromResult(ProcessResult.Success("Training completed successfully"));
    public List<string> Prerequisites { get; set; } = new();
    public TimeSpan EstimatedDuration { get; set; }
    public TrainingDifficulty Difficulty { get; set; }
    public List<string> ValidationCriteria { get; set; } = new();

    public TrainingModule(string name, Func<Task<ProcessResult>> action)
    {
        Name = name;
        ExecuteAction = action;
    }

    public TrainingModule(string name, string description, Func<Task<ProcessResult>> action)
    {
        Name = name;
        Description = description;
        ExecuteAction = action;
    }
}

public enum PersonaStatus
{
    Inactive,
    Active,
    Training,
    Deployed,
    Maintenance,
    Error
}

public enum TrainingDifficulty
{
    Beginner,
    Intermediate,
    Advanced,
    Expert,
    WorldClassExpert
}
