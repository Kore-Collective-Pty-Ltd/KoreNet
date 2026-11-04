# KoreNet — Google Play store listing package

App: `cloud.korenet.mobile` — signed AAB is `cloud.korenet.mobile-Signed.aab` in this folder.

## Store listing

**App name** (max 30 chars)

```
KoreNet
```

**Short description** (max 80 chars)

```
Sovereign financial operations — payments, approvals, settlement, vaults.
```

(80 chars exactly)

**Full description** (max 4000 chars)

```
KoreNet is the mobile operations console for the KoreNet financial platform. It gives authorised KoreNet users a single, secure surface to monitor balances, initiate payments, action approvals, and track settlement and reconciliation — wherever they are.

KEY FEATURES

• Operational dashboard — ledger balance, vaults, payments, pending approvals and reconciliation exceptions at a glance.
• Payments — initiate and track payments against approved beneficiaries with full provenance.
• Approvals — review and action pending approval items; material approvals require biometric step-up.
• Settlement and vaults — monitor vault balances and settlement state with clear provenance labelling.
• Reconciliation — view discrepancies and exceptions surfaced by the platform.
• Observability — module health, orchestration and ledger explorer views for operations staff.

SECURITY BY DESIGN

• KoreID sign-in — all sessions are issued by the KoreNet identity plane and are fully audited.
• Device-bound LICK signing — every request carries a hardware-bound cryptographic signature with timestamp and nonce replay protection.
• Biometric step-up — sensitive operations require on-device biometric confirmation.
• Least privilege — role-scoped access (Viewer / Operator); sensitive surfaces stay gated server-side.
• No shortcuts — where a capability is not yet available, the app says so honestly rather than showing placeholder or inferred data.

KoreNet is intended for authorised KoreNet platform users. Access is provisioned by your KoreNet administrator.
```

## Listing fields

| Field | Value |
|---|---|
| Category | Finance |
| Tags (suggested) | finance, payments, business |
| Contact email | *(owner to confirm — e.g. ops@korenet.cloud)* |
| Website | https://korenet.cloud *(confirm)* |
| Privacy policy URL | **REQUIRED — owner to provide.** The app handles credentials and financial data; Play will reject without this. |
| Countries | South Africa + others as required |
| Contains ads | No |
| In-app purchases | No |

## Graphics (in `graphics/`)

| File | Size | Play slot |
|---|---|---|
| `icon.png` | 512×512 PNG (transparent) | App icon |
| `feature-graphic.png` | 1024×500 PNG | Feature graphic |
| `screenshot-1-login.png` | 1080×1920 | Phone screenshot 1 — sign-in |
| `screenshot-2-dashboard.png` | 1080×1920 | Phone screenshot 2 — dashboard |
| `screenshot-3-payment.png` | 1080×1920 | Phone screenshot 3 — payments |

Screenshots are faithful mockups of the app's real screens (same layout/colors as
`Views/LoginPage.xaml` and `Views/DashboardPage.xaml`). For production release,
replace with captures from a physical device on the internal track.

## Data safety form (draft answers)

| Question | Answer |
|---|---|
| Collects or shares user data? | Yes — collects |
| Email address | Collected — app functionality; not shared; encrypted in transit; not deletable on request (account is provisioned/enterprise-managed) |
| User IDs | Collected — app functionality |
| Device or other IDs | Collected — device enrolment (LICK signing); required for security |
| Financial info (payment history) | Displayed from employer's own platform — declare as collected if prompted |
| Data encrypted in transit | Yes (TLS) |
| Data deletion | No self-serve deletion (enterprise-provisioned accounts) — declare "data can't be deleted" |
| Committed to Play Families policy | No (not targeted at children) |

## Content rating questionnaire (draft)

- Category: Business/Finance utility → answer the finance questionnaire
- No gambling, no user-generated content, no social features
- Expected rating: **Everyone** / **3+**

## Upload steps (owner)

1. Play Console → Create app → name `KoreNet`, default language `en-ZA` (or `en-US`), type App, Free.
2. Enable **Play App Signing** (recommended — keeps the app signing key with Google; our release key becomes the upload key).
3. Internal testing track → New release → upload `cloud.korenet.mobile-Signed.aab`.
4. Complete store listing with copy above + graphics above.
5. Complete Data safety + Content rating + Privacy policy URL.
6. Add internal testers (email list or Google Group), roll out, install on a device, smoke test sign-in.
7. Promote internal → closed testing → production staged rollout per `docs/mobile/release.md`.

## Signing provenance

AAB signed with the shared KoreNet release key (`CN=KoreNet Chat`, alias
`korenet-chat`, cert SHA-256 `f19c033e…`, expires 2053) — the same key as the
`chat.korenet.cloud` app. Signing assets: `koreconfigsa` Key Vault secrets
`KORENET-CHAT-ANDROID-KEYSTORE-B64` / `KORENET-CHAT-ANDROID-KEYSTORE-PROPERTIES`
(and the `benjii` container of the `koreconfigsa` storage account).
