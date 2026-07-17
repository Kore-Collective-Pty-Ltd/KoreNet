# OmniView Visibility Connectors

This module provides a pluggable connector pattern for synchronizing visibility between KoreNet/Vault systems and external bank/core systems.

## Overview

The Visibility Connector system enables OmniView to execute repair actions against external bank APIs when visibility gaps are detected. This is a configuration-only approach - no code changes are required to onboard new banks.

## Architecture

```
VisibilityRecord (gap detected)
        │
        ▼
IVisibilityConnectorRegistry.Resolve()
        │
        ▼
IVisibilityConnector.CanHandle() → true
        │
        ▼
IVisibilityConnector.ExecuteAsync()
        │
        ▼
ConnectorResult (success/failure + external ref)
        │
        ▼
Update VisibilityRecord status
```

## Components

### IVisibilityConnector

Interface for pluggable connectors:

```csharp
public interface IVisibilityConnector
{
    string Name { get; }
    bool CanHandle(VisibilityRecord record);
    Task<ConnectorResult> ExecuteAsync(VisibilityRecord record, CancellationToken ct = default);
}
```

### IVisibilityConnectorRegistry

Registry for managing and resolving connectors:

```csharp
public interface IVisibilityConnectorRegistry
{
    IEnumerable<IVisibilityConnector> GetAll();
    IVisibilityConnector? Resolve(VisibilityRecord record);
}
```

### HttpVisibilityConnector

Generic HTTP connector that routes repair requests based on configuration. Supports:
- Configurable endpoints per bank
- Environment variable-based authentication
- Custom headers
- Placeholder substitution in URLs

### NoOpVisibilityConnector

Fallback connector that returns a "not handled" result when no other connector matches.

## Configuration

Add bank mappings to `appsettings.json`:

```json
{
  "VisibilityConnectors": {
    "Mappings": [
      {
        "BankName": "FNB",
        "Endpoint": "https://fnb.example.com/api/visibility/repair",
        "AuthHeaderEnv": "FNB_API_TOKEN",
        "HttpMethod": "POST"
      },
      {
        "BankName": "StandardBank",
        "Endpoint": "https://standardbank.example.com/api/reconcile",
        "AuthHeaderEnv": "STANDARDBANK_API_KEY",
        "HttpMethod": "POST",
        "CustomHeaders": {
          "X-Client-Id": "korenet-omniview"
        }
      }
    ]
  }
}
```

### Configuration Options

| Field | Required | Description |
|-------|----------|-------------|
| `BankName` | Yes | Bank name to match against `VisibilityRecord.BankName` |
| `Endpoint` | Yes | HTTP endpoint URL. Supports placeholders: `{vaultId}`, `{koreId}`, `{uetr}`, `{amount}`, `{currency}` |
| `AuthHeaderEnv` | No | Environment variable name containing the Bearer token |
| `HttpMethod` | No | HTTP method (default: POST) |
| `CustomHeaders` | No | Additional headers to include in requests |

## Adding a New Bank

1. Add an entry to `VisibilityConnectors:Mappings` in configuration
2. Set the authentication environment variable (e.g., `FNB_API_TOKEN`)
3. Restart the service or trigger configuration reload

No code changes required.

## API Endpoints

### GET /api/visibility/connectors

Lists all registered connectors.

**Response:**
```json
[
  { "name": "http-generic" },
  { "name": "noop" }
]
```

### POST /api/visibility/execute-repair

Executes repair actions via configured connectors.

**Request (optional):**
```json
{
  "recordIds": ["guid1", "guid2"]
}
```

If no body or empty `recordIds`, executes repairs for all current gaps.

**Response:**
```json
{
  "totalAttempted": 5,
  "succeeded": 4,
  "failed": 1,
  "skipped": 0,
  "executedAtUtc": "2025-01-15T10:30:00Z",
  "results": [
    {
      "recordId": "...",
      "bankName": "FNB",
      "success": true,
      "message": "Repair executed successfully via FNB",
      "externalRef": "job-abc123",
      "connectorUsed": "http-generic",
      "newStatus": "Visible"
    }
  ]
}
```

## Expected Bank API Contract

The HTTP connector sends a POST request with the following JSON payload:

```json
{
  "recordId": "guid",
  "vaultId": "string",
  "bankAccountNumber": "string",
  "bankName": "string",
  "swiftOrIban": "string",
  "koreId": "string",
  "uetr": "string",
  "amount": 1000.00,
  "currency": "ZAR",
  "direction": "Out",
  "status": "Pending",
  "timestampUtc": "2025-01-15T10:00:00Z",
  "sourceSystem": "KoreVault"
}
```

Expected response for success:
```json
{
  "jobId": "string",  // or "traceId", "externalRef", "id"
  "success": true
}
```

The connector extracts `jobId`, `traceId`, `externalRef`, or `id` from the response as the external reference.

## Testing with DemoBank

A demo bank API is provided for local testing:

1. Start the demo bank: `cd OmniView.DemoBank && dotnet run`
2. The demo bank runs on `http://localhost:5100`
3. Configure a mapping for `BankName = "DemoBank"`
4. Seed a `VisibilityRecord` with `BankName = "DemoBank"`
5. Call `POST /api/visibility/execute-repair`
6. Verify the demo bank logs the request and the record status updates

## Custom Connector Implementation

To implement a custom connector (e.g., for non-HTTP protocols):

```csharp
public class MyCustomConnector : IVisibilityConnector
{
    public string Name => "my-custom";

    public bool CanHandle(VisibilityRecord record)
    {
        return record.BankName == "SpecialBank";
    }

    public async Task<ConnectorResult> ExecuteAsync(
        VisibilityRecord record, 
        CancellationToken ct = default)
    {
        // Custom logic here
        return ConnectorResult.Ok("Processed", "ref-123");
    }
}
```

Register in DI:
```csharp
builder.Services.AddSingleton<IVisibilityConnector, MyCustomConnector>();
```
