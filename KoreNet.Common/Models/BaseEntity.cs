namespace KoreNet.Common.Models;

/// <summary>
/// Base entity for all KoreNet domain models
/// </summary>
public abstract class BaseEntity
{
    public string Id { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? UpdatedAt { get; set; }
    public string? CreatedBy { get; set; }
    public string? UpdatedBy { get; set; }
    public bool IsDeleted { get; set; }
}

/// <summary>
/// Base entity with KoreID support
/// </summary>
public abstract class KoreEntity : BaseEntity
{
    public string KoreId { get; set; } = string.Empty;
    public string? UETR { get; set; }
}
