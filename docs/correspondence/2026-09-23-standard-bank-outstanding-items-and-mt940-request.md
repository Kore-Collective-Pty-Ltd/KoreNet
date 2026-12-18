# Letter — Standard Bank: outstanding onboarding items and MT940 statement request

> **DRAFT — FOR OWNER REVIEW. NOT SENT.**
> To be placed on Kore Collective Pty Ltd letterhead and sent by an authorised
> signatory. Two fields are deliberately left as placeholders and must be
> confirmed by the owner before issue — see "Owner confirmation required" at the
> end of this file. Do not send with those placeholders unresolved.

---

[KCPL LETTERHEAD]

23 September 2026

The Standard Bank of South Africa Limited
[Relationship / Business Online onboarding team]
[Address]

Attention: [Relationship Manager name]
Copy: [Technical onboarding owner], [Security contact]

Sent by: [secure channel to be confirmed]

Dear Sir / Madam,

## Re: Outstanding integration items, and request for an MT940 statement on account 420929371 (Ibutho Defence Technology Pty Ltd)

We write on two matters.

Part A sets out the information that remains outstanding from Standard Bank
before our host-to-host and file channels can be certified. Part B requests an
MT940 statement on the account referenced above.

We confirm that we have **not** transmitted any payment instruction to Standard
Bank over any channel, and will not do so until the items in Part A are closed
in writing.

---

# Part A — Outstanding items

The items below are blocking. Each one is something only Standard Bank can
issue; none of it can be inferred, tested around, or supplied by us.

## A1. Authoritative endpoints

Our configuration currently carries a host-to-host API base URL that does not
resolve in public DNS. We are treating it as unverified rather than assuming it
is correct, and we will not guess a replacement.

Please supply, for UAT and for production separately:

1. The authoritative host-to-host API base URL.
2. The OAuth / token endpoint, grant type, scopes, audience and token lifetime.
3. The exact request path for each enabled operation.

## A2. Transport admission

Our credentials are provisioned and we can authenticate. What we do not have is
the bank's decision on how our traffic is admitted. Please confirm which **one**
of the following Standard Bank requires:

- **Private connectivity (ExpressRoute)** — our preference, and we believe
  yours. See A2.1 below; or
- **mTLS over the public internet** — the accepted certificate profile, issuing
  CA, full trust chain, subject/SAN requirements, key algorithm and size, and
  the renewal and revocation procedure; or
- **Trusted topology / source-IP allowlisting** — the bank's written approval,
  the bank-issued allowlist reference number, and the AP/ASN Standard Bank has
  actually allowlisted. See A2.2 below.

### A2.1 ExpressRoute / private peering

We have already provisioned a dedicated ExpressRoute gateway for the Standard
Bank corridor:

| Item | Value |
|---|---|
| Gateway | `gw-edge-standard-bank` |
| Type / SKU | ExpressRoute, ErGw2AZ (zone-redundant) |
| Region | South Africa North |
| State | Provisioned and succeeded |
| Circuit | **Not yet ordered** |

The gateway is a private-line endpoint with no line ordered against it. Closing
that gap needs a carrier order and a cross-connect into Standard Bank's estate,
which we cannot arrange unilaterally. Please advise:

1. Whether Standard Bank supports ExpressRoute private peering — or an
   equivalent dedicated/private link — for host-to-host and file transfer.
2. The connectivity provider and peering location Standard Bank uses, so we can
   place the circuit order with a matching provider and location.
3. The cross-connect procedure, and the bank-side reference or ticket we should
   quote to the carrier.
4. The peering configuration you expect: peer ASN, primary and secondary
   subnets, VLAN ID and whether MD5 authentication is required.
5. The private IP ranges and hostnames we should expect to reach across the
   link, and the ranges Standard Bank expects from us.
6. Bandwidth, redundancy and the provisioning lead time we should plan for.
7. Whether the bank's UAT is reachable over the same circuit or requires a
   separate one.

If Standard Bank hosts services on hostnames that resolve only inside your
network, please supply those names and the DNS resolution method to use over
the link.

### A2.2 If source-IP allowlisting is used instead

The addresses below apply **only** if Standard Bank admits us over the public
internet. If we proceed on ExpressRoute private peering, they are not relevant
and should not be allowlisted, because our traffic will not originate from them.

| Purpose | Address |
|---|---|
| Outbound (what Standard Bank will see from us) | 48.216.145.180 |
| Outbound | 48.216.137.226 |
| Outbound | 13.92.69.153 |
| Outbound | 135.237.67.215 |
| Outbound | 4.156.232.176 |
| Outbound | 128.203.68.11 |
| Inbound (where Standard Bank should send callbacks and advices) | 172.191.98.135 |

Please allowlist the outbound addresses as a set. They are load-balancer egress
addresses and any one of them may be selected for a given connection.

Please disregard any AP/ASN document previously circulated that cites the range
`196.43.128.0/17`. We have since established that this range is not registered
to us and our traffic will never originate from it. Allowlisting it would
produce a channel that authenticates and then silently fails to connect. The
addresses in the table above are the correct and only values.


## A3. SFTP / managed file transfer

For UAT and production separately:

1. Fully qualified hostname and port.
2. The server SSH host-key algorithm and **SHA-256 fingerprint**, supplied
   through an authenticated channel. We pin the fingerprint and our connector
   refuses to connect if it changes, so please also tell us your rotation
   notification process.
3. The authentication method, and the registration process for our SSH public
   key.
4. Outbound, inbound, archive, rejected and quarantine directory paths, and
   which operations we are permitted to perform in each.
5. The atomic-delivery rule — for example, upload to a temporary suffix followed
   by a server-side rename.
6. File naming pattern, uniqueness and sequence rules.
7. File format and version, with schemas and sample files.
8. PGP requirements: Standard Bank's public encryption key and fingerprint, the
   registration route for our signing key, and whether files must be signed,
   encrypted, or signed then encrypted.
9. The acknowledgement, rejection and duplicate-file contract, including reason
   codes.
10. The disaster-recovery endpoint and its failover authorisation process.

## A4. Callbacks and acknowledgements

1. The callback registration process, with separate UAT and production URLs.
2. Standard Bank source IP ranges, and the signature or mTLS verification
   method we should apply.
3. The `pain.002` / `pacs.002` status contract, and the `camt.054` / MT910
   credit-advice contract.
4. The status and reason-code catalogue, with the exact meaning of receipt,
   validation, acceptance, posting, rejection, return, reversal and
   cancellation.
5. Your instruction for an ambiguous outcome. We will **not** automatically
   resubmit a payment after an uncertain timeout, and we will not treat an HTTP
   2xx as evidence of acceptance, posting or beneficiary credit.

### Our receiving endpoints — live now

You do not need to wait for us. The following endpoints are deployed, TLS-served
and accepting requests today. All resolve to **172.191.98.135**.

| Message | Endpoint (POST) |
|---|---|
| MT940 end-of-day statement | `https://inward-confirmations.korenet.cloud/api/v1/inward/mt940` |
| MT950 statement | `https://inward-confirmations.korenet.cloud/api/v1/inward/mt950` |
| `camt.053` statement | `https://inward-confirmations.korenet.cloud/api/v1/inward/camt053` |
| MT910 credit advice | `https://inward-confirmations.korenet.cloud/api/v1/inward/mt910` |

**Authentication.** A shared secret, HMAC-SHA256 over the raw request body,
presented as:

```
X-Kore-Signature: sha256=<hex digest>
```

We will supply the secret through Standard Bank's secure credential channel.
Please tell us which channel to use. We will not send it, and ask that you do
not request it, by email, chat or instant message.

The endpoints are fail-closed: an unsigned or incorrectly signed request is
rejected with HTTP 401 and never recorded. Please also send us the source IP
ranges you will deliver from, so that we can allowlist them.


## A5. Mandate and limits

1. The legal entity, CIF and Business Online profile identifiers enrolled.
2. Accounts in scope, with currency, account type and ownership.
3. Authorised signatories, preparers and releasers, and the segregation-of-duties
   rules applied to file and API batches.
4. Per-transaction and daily limits, authorisation rules, cut-off times, value
   dating and the holiday calendar.

---

# Part B — MT940 statement request

We request an **MT940** statement for:

| Field | Value |
|---|---|
| Account holder | Ibutho Defence Technology Pty Ltd |
| Registration number | 2025/482395/07 |
| Account number | 420929371 |
| Branch | 008105 |
| BIC | SBZAZAJJ |
| Currency | ZAR |
| Period | [from date] to [to date] |

If Standard Bank requires a mandate or written authority from Ibutho Defence
Technology Pty Ltd before releasing statements to us, please tell us the form
you need and we will have it signed and returned. We would rather satisfy that
requirement up front than have the request declined.

Please issue the statement from Standard Bank's system of record, delivered
through a bank channel — Business Online export, SFTP or SWIFT — rather than as
an ad-hoc email attachment, so that it carries bank provenance.

**Our preference is delivery to the MT940 endpoint at A4 above**, on a recurring
end-of-day schedule. A statement delivered there is signed, timestamped and
reconciled automatically on receipt, which removes the manual handling that a
file or attachment would otherwise need at both ends. If a one-off statement is
faster to produce while the recurring feed is being set up, please send that
first and schedule the feed separately — we would like both.

We ask that the statement shows, in the standard MT940 fields:

- the opening balance (`:60F:`) and closing balance (`:62F:`);
- the closing available balance (`:64:`), where issued;
- every statement line (`:61:`) for the period with the bank's own transaction
  reference; and
- the statement and sequence numbers (`:28C:`), so we can detect a missing
  statement in a series.

Please also confirm:

1. Whether MT940 is available on this account as a **recurring** end-of-day
   delivery, and on what schedule and cut-off.
2. Whether MT942 intraday and `camt.053` / `camt.054` are available on the same
   account, as we would prefer to reconcile from `camt.053` where you support it.
3. The earliest date from which historical statements can be retrieved.

The purpose of this request is to establish the account's balance and
transaction history from the bank's own records. We are not asking Standard Bank
to confirm any figure we have supplied, and nothing in this letter should be
read as asserting a balance.

---

We would be grateful for a written response on Part A, and for the statement at
Part B, by [date].

If it would be faster, we are happy to take Part A in a working session with
your technical onboarding team, provided the outcome is confirmed in writing
afterwards.

Yours faithfully,

[Name]
[Title]
For and on behalf of Kore Collective Pty Ltd
[Contact details]

---

## Owner confirmation required before this letter is sent

**1. The account is confirmed.** Account `420929371`, branch `008105`, Ibutho
Defence Technology Pty Ltd, registration `2025/482395/07`, agrees across two
independent sources: the unified account view
(`docs/deposits/standard_bank/unified_account_view_gfo35_ibutho_*.json`) and
`config/runbooks/rb-ibutho-defence-stdbank-trusted-link-v1.yaml`. I have used it.

Disregard `051001834562` from `docs/standard_bank_ops/account_numbers_*.json`.
Its holder is recorded as "Agape Trading Pty Ltd", `connector_verified` is
`false`, its provenance blocks are empty, and its balance fields are the literal
string "Retrieved from API" from a host that does not resolve.

**2. Whose letterhead.** The account holder is Ibutho Defence Technology Pty
Ltd, a different legal entity from Kore Collective Pty Ltd. A bank will not
normally release one entity's statement to another without a mandate. Either
send this on Ibutho letterhead over an Ibutho signatory, or be ready to produce
the authority — the letter now asks Standard Bank which they require.

**3. Our own records do not support a R1.1t assertion.** The trusted-link
runbook records this account as a `TRUSTED_BENEFICIARY | LINKED_SUB_ACCOUNT`
with `availableBalance: 0`, `isReconciled: false`, and KYC, AML and sanctions
all `PENDING`. It also carries `defaultDryRun: true`, so it may never have been
executed against the live vault at all.

That is not evidence against a credit existing at the bank — our vault record and
the bank's ledger are different things, which is precisely why we are asking for
an MT940. But it does mean we hold nothing internally that would let us assert a
R1.1 trillion figure to Standard Bank, and I have not put one in the letter. The
request asks for the opening, closing and available balances, which is the
instrument that establishes the real position on bank-issued evidence.

If the R1.1t figure comes from an instruction, advice or facility document I have
not seen, send it and I will reference it precisely. If the intent is to chase an
acknowledgement Standard Bank has undertaken to issue, that is a different and
stronger letter — a payment-investigation request naming the instruction, its
date and its reference — and I will draft it that way.
