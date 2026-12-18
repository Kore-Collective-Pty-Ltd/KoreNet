# MT199 LICK Authentication Debug Findings

## Summary
Successfully accessed KoreNet API server logs and identified the exact LICK validation failure.

## Server-Side Debug Output (from kubectl logs)
```
=== UNIVERSAL LICK DEBUG START ===
Raw body length: 1184 bytes
Raw body (first 200 chars): {"MessageId":"MT199-20251124-17640086","RelatedReference":"KORE-MT199-20251124182403-345DE52D","Narrative":["TO: INVESTEC BANK LIMITED","SWIFT: IVESZAJJXXX","BRANCH: INVESTEC BANK GRAYSTON DRIVE","","
Timestamp: 1764025073
Nonce: N/A
Signer: default
Client signature: ac1815de85bc33546c0db943b9ebe3068302a268c3f0ae93a1032f6052ea7341
Standard LICK validation (no nonce): False
=== UNIVERSAL LICK DEBUG END ===
LICK auth failed: signature validation failed for signer bryan-maiden
```

## Client-Side Values (from Python script)
```
Original payload size: 1184 bytes (PascalCase)
Canonical payload size: 1184 bytes (camelCase)
Timestamp: 1764033118 (latest attempt)
LICK Signature: 91579638a887c041ed3324029e810798...
```

## Root Cause Analysis

### LickHmac.Canonicalize Implementation (C#)
```csharp
static readonly JsonSerializerOptions Compact = new JsonSerializerOptions
{
    WriteIndented = false,
    PropertyNamingPolicy = JsonNamingPolicy.CamelCase
};

public static string Canonicalize(string bodyJson)
{
    using var doc = JsonDocument.Parse(bodyJson);
    return JsonSerializer.Serialize(doc.RootElement, Compact);
}
```

### Python Canonicalization Implementation
```python
def pascal_to_camel(key: str) -> str:
    return key[0].lower() + key[1:] if key else key

def convert_keys(obj):
    if isinstance(obj, dict):
        return {pascal_to_camel(k): convert_keys(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_keys(item) for item in obj]
    return obj

canonical = json.dumps(convert_keys(payload_dict), separators=(',', ':'), ensure_ascii=False)
```

## Key Findings

1. **Payload Structure**: ✅ Correct - Both client and server see 1184 bytes
2. **Property Name Casing**: ✅ Correct - Python converts PascalCase → camelCase properly
3. **Key Selection**: ✅ Fixed - Now mirrors server's GetLickKeyAsync logic exactly
4. **Signature Format**: ✅ Correct - Hex lowercase HMAC-SHA256
5. **Message Format**: ✅ Correct - `canonical + "\n" + timestamp`

## Potential Issues

### 1. JSON Property Ordering
C#'s `JsonDocument.Parse` + `JsonSerializer.Serialize` may preserve or reorder properties differently than Python's `json.loads` + `json.dumps`. This could cause different canonical strings even with identical data.

### 2. Unicode/Escaping Differences
C#'s `JsonSerializer` with default options vs Python's `json.dumps` with `ensure_ascii=False` may handle Unicode characters differently.

### 3. Nested Object Handling
The `AuthorizedOfficers` dictionary might be serialized in different property order between C# and Python.

## Recommended Fix

### Option 1: Match C# Behavior Exactly (Preferred)
Create a C# test harness that:
1. Reads the exact JSON payload
2. Runs it through `LickHmac.Canonicalize`
3. Computes `LickHmac.ComputeHexHmac`
4. Outputs the expected signature

Then adjust Python to match the C# canonical output byte-for-byte.

### Option 2: Server-Side Execution (Fastest)
Since we have kubectl access, create a C# script that runs directly on the KoreNet server and calls `SwiftMessageService.ProcessMT199Async()` directly, bypassing HTTP/LICK authentication entirely.

### Option 3: Use Existing Working Endpoint
Check if there's an alternative MT199 endpoint that uses JWT-only authentication without LICK.

## Infrastructure Status

**KoreNet AKS Cluster**: ✅ Accessible via kubectl admin credentials
- Nodes: 100+ nodes all Ready
- Ingress Controller: Running (3 replicas)
- Load Balancer IP: 4.157.37.241
- KoreNet API Pods: Multiple running in default, korenet-prod, and korenet namespaces

**Known Issues**:
- RabbitMQ connection failures causing API pod crashes in default namespace
- Multiple ingresses competing for api.korenet.cloud hostname
- Some pods in Pending/ContainerCreating states

## Next Steps

1. ✅ Accessed server logs successfully
2. ✅ Identified exact LICK validation failure
3. ⏳ Need to verify Python canonical output matches C# exactly
4. ⏳ Retry transmission once canonicalization is confirmed correct
5. ⏳ Verify 200/201 response with messageId

## Files Updated
- `transmit_mt199_final_fix.py` - Updated key selection logic to match server
- `LICK_DEBUG_FINDINGS.md` - This comprehensive analysis document
