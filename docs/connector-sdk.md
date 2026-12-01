# Continental Bridge Connector SDK

> `korenet_infrastructure/bridges/continental_bridge/connector_sdk.py`

A bank or rail integrates by shipping **configuration + one adapter**, never a
new architecture.

## The contract

```python
class BridgeConnectorAdapter(Protocol):
    connector_id: str
    institution_id: str
    capabilities: Set[str]          # explicit — declare only what exists

    def connect(self, session: BridgeSession) -> BridgeSession
    def authenticate(self, session) -> BridgeSession
    def healthCheck(self) -> BridgeHealth
    def submitInstruction(self, instruction) -> BridgeEvent   # gated downstream
    def cancelInstruction(self, instruction_id) -> BridgeEvent
    def queryInstruction(self, instruction_id) -> Dict
    def queryAccount(self, account_id) -> Dict
    def queryBalance(self, account_id) -> Dict
    def queryLedger(self, ledger_id, since) -> List[Dict]
    def queryTransaction(self, ref) -> Dict
    def queryConfirmation(self, ref) -> Dict
    def querySettlement(self, ref) -> Dict
    def receiveEvent(self, raw) -> BridgeEvent
    def normalizeEvent(self, raw) -> BridgeEvent
    def produceEvidence(self, subject) -> BridgeEvidence
```

Capability names match verbs: `submitInstruction`, `queryLedger`, `receiveEvent`,
etc. `descriptor()` returns the capability set; `template_conformance()` verifies
an adapter declares what its institution template requires.

## Institution templates (§29)

`TEMPLATES`: `COMMERCIAL_BANK`, `CENTRAL_BANK`, `DIGITAL_BANK`,
`CORRESPONDENT_BANK`, `RTGS`, `ACH`, `INSTANT_PAYMENTS`, `CSD`, `CUSTODIAN`,
`TREASURY`, `SOVEREIGN_TREASURY`, `DLT_NETWORK` — each declaring transport,
verbs, and evidence classes typical for that institution type.

## NotConfiguredConnector

Catalogued connectors with no credentialed adapter are `NotConfiguredConnector`
instances: every verb returns `NOT_CONFIGURED` honestly. Nothing is simulated.

## Safe retry classes

`SAFE_IDEMPOTENT` (query verbs) — retry freely.
`SAFE_NON_FINANCIAL` (connect/health) — retry with backoff.
`MANUAL_REVIEW` — human decides.
`NEVER_AUTO` (`submitInstruction` et al.) — never retried automatically;
duplication risk requires the governed path.

## Circuit breaker

Per-connector breaker opens after N consecutive failures, half-opens after a
reset window. State is reported via `/connectors/state` — not hidden.

## Provenance

`hosting` is `KORENET_HOSTED` or `BANK_HOSTED` — marked truthfully. Evidence
produced by an adapter carries its source class so the authority model can cap
it correctly.
