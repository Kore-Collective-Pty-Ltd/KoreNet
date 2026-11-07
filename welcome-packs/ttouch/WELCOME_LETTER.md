# Welcome to KoreNet — T Touch Telecoms

**Kore Collective Pty Ltd / KoreNet**<br>
**To:** T Touch Telecoms — Technical and Payments Operations<br>
**Tenant:** `TENANT-TTOUCH` (slug `ttouch`)<br>
**Date:** 3 November 2026

Dear T Touch Telecoms team,

Welcome to KoreNet. We are pleased to set up T Touch Telecoms as a payment
service provider tenant on the KoreNet platform.

This arrangement is reciprocal:

- **You use our rails.** Your tenant gateway at `https://ttouch.korenet.cloud`
  gives you authenticated access to KoreNet's banking, messaging, settlement,
  PayShap payments and settlement-control modules.
- **We use yours.** The payment channels you enrol in the onboarding wizard
  (South African EFT, RTC, PayShap and mobile wallet, each with its sponsor
  bank) become KoreNet tenant rails, reachable through the same gateway.

## What happens next

1. **Complete the onboarding wizard** at `https://banks.korenet.cloud/`. Select
   your rails and sponsor banks, nominate one technical operator, and list
   your named users. Keep the `KN-BANK-XXXXXXXX` reference it gives you.
2. **Send us your certificate signing request (CSR)** over the secure channel
   we set up with your operator. We issue your client certificate from it.
   Your private key never leaves your systems.
3. **We provision your tenant** through runbook `RB-TTOUCH-TENANT-ONBOARD-001`
   and confirm when your gateway is live.
4. **Collect your credentials** (tenant client ID and secret, LICK signing key)
   over the secure channel. The *Credentials Sheet* (02) lists what you will
   receive and how. We never send credentials in this pack, by email or by chat.
5. **Make your first verified call:** `GET https://ttouch.korenet.cloud/health`
   with your client certificate.
6. **Joint activation ceremony.** We enable each rail only after both sides
   sign off the test plan. Before that, payment calls are refused.

## Making payments

The *Payment API Guide* in this pack covers authentication, request
headers, the PayShap credit-push and Request-to-Pay calls, status queries
and error handling. Please read its status note first. A payment counts as
settled only when your sponsor bank confirms the credit, never on a KoreNet
response alone.

## Contact

Onboarding: `onboarding@korenet.cloud` — please quote your `KN-BANK-`
reference and, for any failed call, its `X-Correlation-ID`.

We look forward to working with you.

Yours sincerely,

**Bryan Wayne Maiden**<br>
Director, Kore Collective Pty Ltd
