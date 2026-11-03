using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Kore Academy course catalogue (§50) — registry schema. Course keys are the
/// stable references used by curricula, templates and assignments.
/// </summary>
[Table("training_courses", Schema = "registry")]
public class TrainingCourseEntity
{
    [Key]
    [Column("course_id")]
    public Guid CourseId { get; set; } = Guid.NewGuid();

    /// <summary>Stable course key, e.g. koreid-fundamentals | aml-foundations.</summary>
    [Required]
    [Column("course_key")]
    [MaxLength(128)]
    public string CourseKey { get; set; } = string.Empty;

    [Required]
    [Column("title")]
    [MaxLength(256)]
    public string Title { get; set; } = string.Empty;

    /// <summary>core | security | banking | payments | finance | compliance | operations.</summary>
    [Column("domain")]
    [MaxLength(64)]
    public string Domain { get; set; } = string.Empty;

    /// <summary>foundation | intermediate | advanced.</summary>
    [Column("level")]
    [MaxLength(32)]
    public string Level { get; set; } = "foundation";

    [Column("duration_minutes")]
    public int DurationMinutes { get; set; }

    [Column("active")]
    public bool Active { get; set; } = true;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Kore Academy training assignment (§50) — one row per trainee × course per
/// onboarding. Training may block activation; BlockingCheck on AcademyService
/// is the pre-activation gate.
/// </summary>
[Table("training_assignments", Schema = "onboarding")]
public class TrainingAssignmentEntity
{
    [Key]
    [Column("assignment_id")]
    public Guid AssignmentId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>Trainee reference — KoreID or UPN of the person who must complete the course.</summary>
    [Column("trainee_ref")]
    [MaxLength(128)]
    public string TraineeRef { get; set; } = string.Empty;

    /// <summary>Resolved role driving the curriculum (bank_admin | treasury_officer | compliance_officer | admin | …).</summary>
    [Column("role")]
    [MaxLength(64)]
    public string Role { get; set; } = string.Empty;

    [Required]
    [Column("course_key")]
    [MaxLength(128)]
    public string CourseKey { get; set; } = string.Empty;

    /// <summary>Assignment dimension: template | capability | module | role | jurisdiction.</summary>
    [Required]
    [Column("source")]
    [MaxLength(32)]
    public string Source { get; set; } = "template";

    /// <summary>ASSIGNED | IN_PROGRESS | COMPLETED | FAILED | EXPIRED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = "ASSIGNED";

    /// <summary>Exam score 0–100; COMPLETED requires &gt;= 70.</summary>
    [Column("score")]
    public int? Score { get; set; }

    [Column("assigned_by")]
    [MaxLength(256)]
    public string AssignedBy { get; set; } = string.Empty;

    [Column("assigned_at")]
    public DateTime AssignedAt { get; set; } = DateTime.UtcNow;

    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

public class TrainingCourseConfiguration : IEntityTypeConfiguration<TrainingCourseEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<TrainingCourseEntity> e)
    {
        e.HasIndex(c => c.CourseKey).IsUnique();
        e.HasIndex(c => new { c.Domain, c.Active });
        e.Property(c => c.CreatedAt).HasColumnType("datetime2");
        e.Property(c => c.UpdatedAt).HasColumnType("datetime2");
    }
}

public class TrainingAssignmentConfiguration : IEntityTypeConfiguration<TrainingAssignmentEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<TrainingAssignmentEntity> e)
    {
        // Idempotent assignment: one row per onboarding × trainee × course.
        e.HasIndex(a => new { a.OnboardingId, a.TraineeRef, a.CourseKey }).IsUnique();
        e.HasIndex(a => new { a.OnboardingId, a.State });
        e.HasIndex(a => a.TraineeRef);
        e.Property(a => a.AssignedAt).HasColumnType("datetime2");
        e.Property(a => a.CompletedAt).HasColumnType("datetime2");
    }
}
