# Fleet settlement handoff

The shared SDK discovers an allowed route. It cannot submit a crossing. The approved network, pipeline and engine remain USETTL, UNIVERSAL_SETTLEMENT and UNIFIED_SETTLEMENT. The default is `unified`. Select `slt` explicitly for shared-ledger routing. DLT broadcast stays outside this policy.

Use the original STL identifier as the crossing reference. The gateway tracks it as `settlementReference` on the crossing, linked reservation and registration. Read the crossing with `nodedesk.crossing_status` and that same reference. An identifier or a local entry cannot establish bank settlement. Never mint a substitute reference on timeout.

## Deployment checks

1. Reconcile open crossings and reservations before switching policy. The revision changes from `9ded84f7c6ff` to `ae75e11d8901`. Keep previous records and signed mandates pinned. Drain old workflows or route them to the matching version. Obtain fresh mandates for the new revision and exact mode.
2. Build the shared client into each consumer image. Read the target set from `KoreNet.API/fleet-liveness-registry.json`. Keep tenant and workload identity isolated. Provide KORENET_AGENT_ID, KORENET_TENANT_ID, KORENET_FLEET_JWT and the per-agent LICK key through the established identity provider. Mount the trust bundle, client chain and private key with Workload Identity and set KORENET_FLEET_CA_FILE, KORENET_FLEET_CERT_FILE and KORENET_FLEET_KEY_FILE to their paths.
3. Configure KORENET_NATIVE_ROUTE_ORIGIN to the approved HTTPS origin serving the native-route API. The ingress must require client authentication and verify the peer against the tenant and agent identity. Test rejection without a client certificate. A manifest setting alone cannot enforce peer authentication on a remote server.
4. After release approval, deploy the matching immutable ConfigMaps and verify the gateway and both API namespaces report the intended revision. Canary the following read from each provisioned workload, using a test reference and a fresh correlation ID. Do not invoke a financial action.

```python
import uuid
from treasury_ops_sdk import client_from_env

result = client_from_env().settlement_handoff(
    "STL-readiness-only", mode="slt", policy_revision="ae75e11d8901",
    correlation_id=str(uuid.uuid4()),
)
assert result["scope"] == "MEMBER_LEDGER_ONLY"
assert result["submitted"] is False and result["settled"] is False
```

5. Retain revision, workload ID, correlation, negotiated TLS version, peer-authentication evidence and time per target. Reject incomplete coverage. The SDK enforces TLS 1.3 on this handoff. Other MCP clients must consume the transport contract and provide their own handshake evidence. No permission changes are part of this rollout.
6. On drift, stop expansion. Restore the previous workloads and ConfigMap references as a unit through the approved release path. Preserve audit records and reconcile any in-flight references before retrying.
