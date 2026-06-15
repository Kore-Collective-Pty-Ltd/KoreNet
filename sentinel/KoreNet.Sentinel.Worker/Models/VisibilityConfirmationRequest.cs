using System.ComponentModel.DataAnnotations;

namespace KoreNet.Sentinel.Worker.Models;

/// <summary>
/// Request model for manual visibility confirmation.
/// </summary>
public class VisibilityConfirmationRequest
{
    /// <summary>
    /// KoreNet transaction identifier.
    /// </summary>
    [Required]
    public Guid KoreId { get; set; }

    /// <summary>
    /// User or system confirming visibility.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string ConfirmedBy { get; set; } = string.Empty;

    /// <summary>
    /// Channel through which visibility was confirmed (e.g., "Phone", "Email", "Portal", "BankStatement").
    /// </summary>
    [Required]
    [MaxLength(50)]
    public string Channel { get; set; } = string.Empty;

    /// <summary>
    /// Optional note about the confirmation.
    /// </summary>
    [MaxLength(1000)]
    public string? Note { get; set; }

    /// <summary>
    /// Optional attachment reference (e.g., screenshot, bank statement).
    /// </summary>
    [MaxLength(500)]
    public string? AttachmentRef { get; set; }
}

/// <summary>
/// Response model for visibility confirmation.
/// </summary>
public class VisibilityConfirmationResponse
{
    public bool Success { get; set; }
    public Guid KoreId { get; set; }
    public string VisibilityStatus { get; set; } = string.Empty;
    public DateTime? ConfirmedAt { get; set; }
    public string? Message { get; set; }
    public int EscalationsStopped { get; set; }
}
