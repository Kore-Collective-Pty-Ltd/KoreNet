# Covering email — Standard Bank onboarding package
**To:** Phemelo `[email address to fill]`
**Subject:** Kore Collective Pty Ltd — applications for PayShap, RTC, EFT and SAMOS sponsored access (reg 2020/118214/07)

---

Hi Phemelo,

Thank you for the continued support on the host-to-host enablement work.

Following on from that programme, please find attached four signed applications
from Kore Collective Pty Ltd (registration 2020/118214/07) for payment rail
access under Standard Bank sponsorship:

1. **PayShap service access** — credit submission (account-to-account and
   ShapID/proxy-addressed), proxy directory access, authenticated status and
   settlement evidence. Indicative volume R1bn.
2. **RTC service access** — real-time clearing submission and authenticated
   settlement confirmation. Indicative volume included in the R2.5bn
   RTC/SAMOS band.
3. **EFT/ACH service access** — batch EFT credit submission with full PASA
   reason-code return handling.
4. **SAMOS sponsored participation** — settlement of high-value ZAR payments
   in central bank money under Standard Bank's settlement bank sponsorship.

All four applications follow the same operating discipline you have seen in
the H2H programme: unique idempotency keys on every instruction, end-to-end
correlation identifiers, a strict no-blind-retry policy, and reconciliation of
unknown outcomes with the bank before any resubmission.

Supporting context:

- Kore Collective is registering with the Financial Intelligence Centre as an
  accountable institution (FICA Schedule 1, Item 12); the goAML submission is
  in final preparation with board-approved RMCP, appointed MLCO and certified
  CIPC documentation.
- CIPC records are current: sole director Bryan Wayne Maiden, 100% beneficial
  ownership filed 13 November 2026, registered office 169 Trichardt Road,
  Parkrand.

We would appreciate guidance on the correct onboarding channel for each
service — whether these route through your team or to the respective product
onboarding desks — and on any bank-specific forms or technical certification
steps that should accompany the applications.

Happy to walk through any of the technical annexures on a call at your
convenience.

Kind regards,
Bryan Wayne Maiden
Chief Executive Officer — Kore Collective Pty Ltd
bryan@korecollective.co.za · +27 73 855 5959

---

**Attachments (4, signed):**
- `payshap-provider-contract-application-za.pdf`
- `rtc-provider-contract-application-za.pdf`
- `eft-ach-provider-contract-application-za.pdf`
- `sarb-samos-participation-application-za.pdf`

**After sending:** record dispatch date in each document's submission record
and in `config/certification/regulatory/*.application.json` (submittedAt,
submittedTo, authorityReference when acknowledged).
