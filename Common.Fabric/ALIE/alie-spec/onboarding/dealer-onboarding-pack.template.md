# ALIE dealer onboarding pack (template)

Everything ALIE needs before it can route an order to a counterparty, and the exact
configuration each answer populates. A venue is not tradeable until every **Required**
row below is filled — `AddAlieFixVenues` skips any venue whose session configuration is
incomplete, and the fail-closed placeholder refuses its orders.

Copy this file per counterparty. Do not fill it in from assumption: every value in
section 2 is **issued by the dealer**, not chosen by us.

---

## 0. How to use this

| Step | Owner | Output |
|---|---|---|
| 1. Send sections 1–5 to the dealer's onboarding desk | Us | Completed pack |
| 2. Treasury ratifies the credit limit (section 6) | Treasury | `counterparty_limits` entry |
| 3. Credential lands in Key Vault; we record only its **name** | Ops | `CredentialSecretName` |
| 4. UAT certification (section 7) | Both | Dealer sign-off |
| 5. Production enablement | Dealer | `venues_ready` becomes non-zero |

Until step 5, ALIE reports `DEGRADED` with `venues_ready = 0`. That is correct and
expected — it means the engine can decide but cannot trade.

---

## 1. Legal entity — who we are actually facing

A brand is not a legal person. The ISO 9362 directory carries ~200 entities named
"Morgan" and ~41 named "Merrill"; a broker-dealer arm has a different balance sheet,
master agreement and default waterfall from the bank of the same name. Credit is
extended to exactly one entity, and the wrong answer here mis-states who owes us.

| Field | Value | Notes |
|---|---|---|
| Full legal name | | As it appears on the executed agreement |
| BIC (ISO 9362) | | 8 or 11 characters; verify against the directory, never compose one |
| LEI | | 20 characters, if issued |
| Jurisdiction of incorporation | | |
| Regulated status / regulator | | e.g. broker-dealer vs credit institution |
| Is this the entity on the master agreement? | | If not, name the one that is |

> Populates `counterparty_limits[].legal_entity` — **required for any new counterparty**.
> `AlieCounterpartyLegalEntityTests` fails the build without it.

---

## 2. FIX session — issued by the dealer

Nothing in this section can be self-provisioned.

| Field | Value | Config key |
|---|---|---|
| Venue code (our internal identifier) | | section name under `Alie:Venues` |
| Gateway host — **UAT** | | `Endpoint` |
| Gateway port — **UAT** | | `Port` |
| Gateway host — **Production** | | `Endpoint` |
| Gateway port — **Production** | | `Port` |
| `SenderCompID` (ours, assigned by dealer) | | `SenderCompId` |
| `TargetCompID` (theirs) | | `TargetCompId` |
| FIX version | | `BeginString` — e.g. `FIX.4.4` |
| Heartbeat interval (seconds) | | `HeartBtInt` |
| TLS required | | `UseSsl` |
| Session hours / weekly reset time | | Affects `StartTime` / `EndTime` |
| `ResetOnLogon` expected? | | Sequence-number policy |

**Supported today:** FIX 4.4. Versions 4.2 and 5.0SP2 differ materially in message
structure and are not yet implemented — if the dealer requires one, say so now rather
than at certification.

---

## 3. Credentials — handover method, never the value

We store the Key Vault **secret name**, never a password in configuration. The transport
is handed a name and asks the host to resolve it.

| Field | Value |
|---|---|
| Authentication method | Logon `Password` (554) / TLS client certificate / both |
| Handover channel | **Not email.** Dealer portal, secure transfer, or sealed exchange |
| Rotation cadence required by dealer | |
| Key Vault secret name once loaded | → `CredentialSecretName` |
| Certificate CN / expiry (if mTLS) | |

---

## 4. Network — allowlisting runs both ways

| Field | Value |
|---|---|
| Our egress IPs to allowlist | Fixed egress required; confirm with platform before quoting |
| Dealer gateway IPs (for our egress policy) | |
| DR / secondary gateway | |
| Does the dealer require a dedicated circuit or VPN? | |

---

## 5. Order handling — what the session will actually carry

| Field | Value | Why we ask |
|---|---|---|
| Instruments in scope | | Must match `allowed_instruments` |
| Supported `OrdType` | | We send `LIMIT` |
| Supported `TimeInForce` | | We default `IOC`; also map FOK/GTC/GTD |
| `Parties` / `NoPartyIDs` required? | | We send `PartyRole=ExecutingFirm` where named |
| `ExecutionReport` fields returned | | We read `OrderID`, `ExecType`, `OrdStatus`, `CumQty`, `AvgPx`, `Text` |
| Cancel supported? `OrderCancelRequest` | | We send `OrigClOrdID` + `Symbol` + `Side` |
| Expected ack latency | | Informs `AckTimeout`; beyond it we report `UNKNOWN`, not rejected |
| Reconciliation channel for unacknowledged orders | | An order we never got a report for is live until proven otherwise |

---

## 6. Credit — treasury, not engineering

| Field | Value |
|---|---|
| Venue kind | `DEALER` (bilateral) or `PLATFORM` (multi-dealer) |
| Per-order limit, ratified by treasury | → `counterparty_limits[].limit` |
| If `PLATFORM`: dealers reachable through it | Each needs its own limit and legal entity |
| Master agreement type and date | e.g. MSFTA, ISDA + CSA, give-up |
| Netting set / CSA thresholds | |

**On a `PLATFORM`, the credit counterparty is the dealer that fills, not the platform.**
The platform's own limit acts as a channel cap; the filling dealer's limit is the credit
control, and an order that does not name a dealer is refused before it reaches the wire.

---

## 7. Certification

| Field | Value |
|---|---|
| UAT window | |
| Conformance suite / test script provided? | |
| Test cases the dealer requires | |
| Sign-off contact | |
| Production enablement date | |

---

## 8. Operational contacts

| Role | Name | Channel | Hours |
|---|---|---|---|
| Onboarding desk | | | |
| FIX support / connectivity | | | |
| Credit / treasury counterpart | | | |
| Escalation (session down) | | | |

---

## 9. Completion check

A venue becomes tradeable only when all of these hold:

- [ ] Legal entity identified with a verified BIC → `legal_entity`
- [ ] `Endpoint`, `Port`, `SenderCompId`, `TargetCompId`, `CredentialSecretName` all set
- [ ] Venue classified in `venue_kinds`, matching `AlieVenueRegistry`
- [ ] Treasury-ratified limit in `counterparty_limits`
- [ ] Our egress IPs allowlisted by the dealer
- [ ] UAT certification signed off
- [ ] `HealthCheckAsync` reports logged on → `venues_ready` increments

Partial completion is deliberately **not** partial capability: a venue configured but not
logged on counts as `configured` and **not** `ready`, and its orders are refused. A venue
that looks wired but cannot log on is worse than one that plainly refuses.
