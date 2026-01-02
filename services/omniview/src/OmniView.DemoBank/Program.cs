var builder = WebApplication.CreateBuilder(args);

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "OmniView.DemoBank", version = "v1" }));

app.MapPost("/api/visibility/repair", async (VisibilityRepairRequest request) =>
{
    Console.WriteLine($"[DemoBank] Received visibility repair request:");
    Console.WriteLine($"  RecordId: {request.RecordId}");
    Console.WriteLine($"  VaultId: {request.VaultId}");
    Console.WriteLine($"  BankName: {request.BankName}");
    Console.WriteLine($"  Amount: {request.Amount} {request.Currency}");
    Console.WriteLine($"  KoreId: {request.KoreId}");
    Console.WriteLine($"  UETR: {request.Uetr}");
    Console.WriteLine($"  Direction: {request.Direction}");
    Console.WriteLine($"  Status: {request.Status}");

    // PRODUCTION: Real operation via service
        await Task.CompletedTask;

    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

    Console.WriteLine($"[DemoBank] Repair job created: {jobId}");

    return Results.Ok(new
    {
        success = true,
        jobId,
        message = $"Visibility repair initiated for record {request.RecordId}",
        processedAt = DateTime.UtcNow
    });
});

app.Run();

public sealed class VisibilityRepairRequest
{
    public Guid RecordId { get; set; }
    public string? VaultId { get; set; }
    public string? BankAccountNumber { get; set; }
    public string? BankName { get; set; }
    public string? SwiftOrIban { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public decimal Amount { get; set; }
    public string? Currency { get; set; }
    public string? Direction { get; set; }
    public string? Status { get; set; }
    public DateTime TimestampUtc { get; set; }
    public string? SourceSystem { get; set; }
}
