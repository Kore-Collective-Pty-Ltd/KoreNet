namespace KoreWorkflow.Fabric.Data;

public enum DefinitionVersionStatus
{
    Draft,
    Published,
    Superseded,
}

/// <summary>A designer-authored workflow definition; its content lives in immutable <see cref="WorkflowDefinitionVersion"/> rows.</summary>
public sealed class WorkflowDefinition
{
    public Guid Id { get; set; }
    public string TenantId { get; set; } = "";
    public string Name { get; set; } = "";
    public string? Description { get; set; }
    public int LatestVersion { get; set; }
    public int? PublishedVersion { get; set; }
    public string CreatedBy { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset UpdatedAt { get; set; }
    public byte[] RowVersion { get; set; } = [];
}

public sealed class WorkflowDefinitionVersion
{
    public long Id { get; set; }
    public Guid DefinitionId { get; set; }
    public string TenantId { get; set; } = "";
    public int Version { get; set; }
    public string DefinitionJson { get; set; } = "{}";
    public string Digest { get; set; } = "";
    public string ActionKey { get; set; } = "";
    public DefinitionVersionStatus Status { get; set; }
    public string? ChangeNote { get; set; }
    public string CreatedBy { get; set; } = "";
    public DateTimeOffset CreatedAt { get; set; }
    public Guid? PublishRunId { get; set; }
    public DateTimeOffset? PublishedAt { get; set; }
    public byte[] RowVersion { get; set; } = [];
}
