# S2S INBOUND INSTRUCTIONS — server-to-server alternative to pacs.008
## For Emanuel Portes — remitter bank host-to-host channel into KoreNet

**Reference:** RB-CHINA-FACILITY-001 ingestion · alternative channel to the
pacs.008 in `pacs008-deutsche-to-investec-ingest.draft.xml`
**Date:** 11 October 2026

---

> **What S2S means here:** server-to-server is an *institution-to-institution*
> channel — your bank's host connects directly to the receiving host and
> submits the payment message file (the same pacs.008 payload) over a secured
> session, instead of routing via SWIFT FIN/InterAct. You cannot send S2S as
> an individual; your bank's treasury/ops desk does it. Give them this sheet.

## 1. Channel options we accept inbound (in priority order)

| Option | Channel | Use when |
|---|---|---|
| A | **SWIFTNet FileAct** | Your bank (DEUTDEFF) is a FileAct participant — most standard interbank S2S |
| B | **Host-to-host SFTP** | Deutsche's DB-direct / corporate H2H channel toward the receiving bank |
| C | **EBICS** | If your bank's EBICS profile supports credit submission to the receiving host |
| D | **Investec API** | Investec's corporate API channel — requires the receiving bank to onboard your institution |

For options A–C the receiving institution is **Investec (IVESZAJJ)** — the
payment lands on nostro **50023258486** for further credit to KCSA Master,
identical to the pacs.008 leg. Option D is Investec-owned onboarding.

## 2. What your bank needs from us to establish the channel

| Item | Ours to provide |
|---|---|
| Receiving endpoint / FileAct destination | Investec DNs/endpoint details — request on confirmation of channel |
| DN (Distinguished Name) for FileAct | Investec's receiving DN — supplied per-channel |
| IP allowlist / mTLS certs | Exchanged during channel setup — both sides provide |
| Test-file window | Scheduled with receiving ops before first live file |

## 3. Payload — the same pacs.008 file

The message inside the S2S envelope is identical to
`pacs008-deutsche-to-investec-ingest.draft.xml` — same creditor coordinates
(IVESZAJJ / 50023258486 / further credit KCSA MASTER VAULT), same reference
(`CHINA-FACILITY-INGEST-<tranche-id>`), charges OUR.

File naming convention for SFTP/FileAct:
`KORENET-INGEST-<sender-bic>-<yyyymmdd>-<seq>.xml` wrapped in the channel's
security envelope (PGP or channel-native MAC).

## 4. Receipt and acknowledgment discipline

- Our side acknowledges transport with **pacs.002** (status) and confirms
  value with **camt.054 / camt.053** credit notification on the nostro.
- **Funds count only on bank-confirmed credit at Investec.** A submitted file,
  a transmission receipt, or a transaction/reference code is not funding —
  the confirmed ledger credit is.
- Any "S2S login," "IP access," or "server download" that involves **you**
  (not your bank) connecting somewhere is not a real S2S channel — real S2S
  is bank-to-bank only. Treat any request for you to run software, join a
  screen-share, or pay for server access as a fraud indicator and stop.

## 5. Sender checklist (your bank's ops desk)

- [ ] Confirm channel: FileAct / H2H SFTP / EBICS / Investec API
- [ ] Exchange DNs, certs, IPs with receiving bank ops
- [ ] Test file + pacs.002 acknowledgment before live tranche
- [ ] Live file: same pacs.008 payload, charges OUR
- [ ] Provide KoreNet: file reference + UETR + camt.054 confirmation request
