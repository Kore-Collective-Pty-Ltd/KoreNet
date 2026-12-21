# INSTRUCTIONS — Deutsche Bank (funding rail requirements)

KoreNet Treasury Operations · 11 October 2026

**To: Deutsche Bank AG — custodian desk / relationship team (DEUTDEFF)**
**Re: KoreNet funding rail — account readiness, verification, connectivity**

This document states what KoreNet requires from Deutsche Bank to operate
the funding rail for the international liquidity program: outbound wires
from the custodied position and inbound verification of the facility
position. It is the counterpart to the Investec receiving-bank
instruction document.

## 1. Position and account readiness — REQUIRED FIRST

1. Written confirmation of the **custodied position** held for KoreNet /
   Kore Collective: instrument, ISIN or account reference, currency,
   current mark, and the **immediately drawable cash balance**;
2. Confirmation that the source account is **active, debitable, and free
   of hold, reserve, or compliance flag** — and if any flag exists, the
   exact release procedure and owner;
3. The **debtor account number** to be quoted on outbound payment
   instructions (completes the pacs.008/pacs.009 drafts already issued);
4. Cut-off times per currency and any **large-value pre-notification**
   thresholds for wires at the contemplated sizes.

## 2. Outbound wire capability — REQUIRED FOR EXECUTION

1. The desk's accepted instruction channels: **pacs.008 / pacs.009 via
   SWIFT**, authenticated instruction through the custodian portal, or
   S2S host-to-host — confirm which wrapper the desk accepts;
2. Whether **UETR-consistent gpi tracking** is enabled on outbound USD
   wires and how gpi status is made visible to us;
3. The desk's **callback/verification protocol** for payment
   instructions at size (named officers, secure channel, T+0 same-day
   release windows);
4. Immediate confirmation on submission: **payment reference, UETR,
   value date, and the outgoing MT103/pacs.008 copy** — required for our
   fail-closed ledger, which does not mark a leg sent without
   bank-issued evidence.

## 3. Inbound and reporting — REQUIRED FOR CONTROL

1. **camt.052 intraday / camt.053 / camt.054** reporting on the custodied
   account — push and pull access;
2. **MT940/MT942** equivalent statement delivery schedule;
3. Near-real-time credit/debit notification to a named KoreNet endpoint
   or email;
4. Named desk contact for **same-day tracer/repair** rights.

## 4. Connectivity, keys and whitelisting — REQUIRED ASAP

1. FileAct DNs and receiving endpoints if S2S is used;
2. SSH host keys for SFTP/EBICS; PGP keys for file encryption/signing;
3. mTLS certificate and CA-chain requirements; API credentials or
   certificate-bound access for the custodian portal;
4. **Bidirectional IP whitelisting**: KoreNet egress IPs supplied under
   separate cover; Deutsche Bank to supply its inbound ranges/endpoints;
5. UAT/sandbox access and test credentials for message-flow proving.

## 5. Verification of the inbound facility — REQUIRED FOR THE PROGRAM

1. Deutsche Bank's willingness to act as **verifying correspondent** for
   the inbound facility (Investec route): receipt and onward confirmation
   of bank-to-bank authenticated messages (MT799/MT760 or equivalent);
2. Any source-of-funds documentation requirements for flows at
   multi-trillion facility scale, stated upfront so tranches arrive
   documented rather than stalling in repair;
3. Written statement of any **sanctions/compliance conditions** that
   apply to the contemplated China, ECB, UK, US and Netherlands tranches.

## 6. What we provide

Facility and program documentation, authorised signatory list, corporate
KYC pack, payment purpose declarations, and the full audit trail for
each tranche on request.

## Contacts

KoreNet Treasury Operations — [ops contact]
Authorised signatory: Bryan Maiden
