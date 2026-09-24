# KoreNet US Bank Packs — Master Index

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.
> Generated: 2026-07-09 07:17 UTC

This bundle contains sovereign onboarding packs for **30 major US banks** on KoreNet rails.
Every pack has: Overview · Rails Topology · Vault Topology · Handbook · Technical Manual · Tenant.

## Common infrastructure
- **RTGS:** Fedwire (Federal Reserve `FRNYUS33`) · **Currency:** USD · **Instant:** FedNow
- **Clearing:** CHIPS (`CHIPUS33`) · **Cross-border:** SWIFT GPI → ISO 20022 `pacs.008`
- **Tenant hub:** `https://tenant.korenet.cloud`
- **API:** `https://api.korenet.cloud` · **OAuth:** `https://auth.korenet.cloud`
- **Security:** OAuth2 + mTLS + LICK HMAC; KoreChain-anchored; 2-signatory quorum; fail-closed.

## Banks
| # | Bank | BIC | HQ | Corridor vault | Subdomain |
|---|---|---|---|---|---|
| 1 | JPMorgan Chase Bank, N.A. | `CHASUS33` | New York | `CHASUS33_CORRIDOR` | `jpmorgan.korenet.cloud` |
| 2 | Bank of America, N.A. | `BOFAUS3N` | Charlotte | `BOFAUS3N_CORRIDOR` | `bank-of-america.korenet.cloud` |
| 3 | Citibank, N.A. | `CITIUS33` | New York | `CITIUS33_CORRIDOR` | `citibank.korenet.cloud` |
| 4 | Wells Fargo Bank, N.A. | `WFBIUS6S` | San Francisco | `WFBIUS6S_CORRIDOR` | `wells-fargo.korenet.cloud` |
| 5 | Goldman Sachs Bank USA | `GSCMUS33` | New York | `GSCMUS33_CORRIDOR` | `goldman-sachs.korenet.cloud` |
| 6 | Morgan Stanley Bank, N.A. | `MSTCUS33` | New York | `MSTCUS33_CORRIDOR` | `morgan-stanley.korenet.cloud` |
| 7 | U.S. Bank National Association | `USBKUS44` | Minneapolis | `USBKUS44_CORRIDOR` | `us-bancorp.korenet.cloud` |
| 8 | PNC Financial Services | `PNCCUS33` | Pittsburgh | `PNCCUS33_CORRIDOR` | `pnc-financial.korenet.cloud` |
| 9 | Truist Financial | `SNTRUS3A` | Charlotte | `TRUSUS33_CORRIDOR` | `truist.korenet.cloud` |
| 10 | Capital One, N.A. | `HIBKUS3E` | McLean | `HIBKUS3E_CORRIDOR` | `capital-one.korenet.cloud` |
| 11 | TD Bank US | `TDOMUS33` | Cherry Hill | `TDOMUS33_CORRIDOR` | `td-bank-us.korenet.cloud` |
| 12 | HSBC Bank USA, N.A. | `MRMDUS33` | New York | `MRMDUS33_CORRIDOR` | `hsbc-us.korenet.cloud` |
| 13 | BNY Mellon | `IRVTUS3N` | New York | `IRVTUS3N_CORRIDOR` | `bny-mellon.korenet.cloud` |
| 14 | State Street Bank & Trust | `SBOSUS33` | Boston | `SBOSUS33_CORRIDOR` | `state-street.korenet.cloud` |
| 15 | Northern Trust | `CNORUS44` | Chicago | `CNORUS44_CORRIDOR` | `northern-trust.korenet.cloud` |
| 16 | Ally Financial | `ALLYNK21` | Detroit | `ALLYNK21_CORRIDOR` | `ally-financial.korenet.cloud` |
| 17 | Discover Financial | `DCRDUS31` | Riverwoods | `DCRDUS31_CORRIDOR` | `discover-financial.korenet.cloud` |
| 18 | Synchrony Financial | `SYCFUS33` | Stamford | `SYCFUS33_CORRIDOR` | `synchrony.korenet.cloud` |
| 19 | Citizens Financial | `CTZIUS33` | Providence | `CTZIUS33_CORRIDOR` | `citizens-financial.korenet.cloud` |
| 20 | Fifth Third Bank | `FTBCUS3C` | Cincinnati | `FTBCUS3C_CORRIDOR` | `fifth-third.korenet.cloud` |
| 21 | KeyBank, N.A. | `KEYBUS33` | Cleveland | `KEYBUS33_CORRIDOR` | `keybank.korenet.cloud` |
| 22 | Regions Financial | `UPNBUS44` | Birmingham | `UPNBUS44_CORRIDOR` | `regions-financial.korenet.cloud` |
| 23 | M&T Bank | `MANTUS33` | Buffalo | `MANTUS33_CORRIDOR` | `m-and-t-bank.korenet.cloud` |
| 24 | Huntington Bancshares | `HUNTUS33` | Columbus | `HUNTUS33_CORRIDOR` | `huntington.korenet.cloud` |
| 25 | Zions Bancorporation | `ZFNBUS55` | Salt Lake City | `ZFNBUS55_CORRIDOR` | `zions-bancorp.korenet.cloud` |
| 26 | Comerica Bank | `MNBDUS33` | Dallas | `MNBDUS33_CORRIDOR` | `comerica.korenet.cloud` |
| 27 | First Citizens Bank | `FCNBUS33` | Raleigh | `FCNBUS33_CORRIDOR` | `first-citizens.korenet.cloud` |
| 28 | Charles Schwab Bank | `CSCHUS6S` | Westlake | `CSCHUS6S_CORRIDOR` | `charles-schwab.korenet.cloud` |
| 29 | SVB Financial Successor | `SVBKUS6S` | Santa Clara | `SVBKUS6S_CORRIDOR` | `svb-successor.korenet.cloud` |
| 30 | First Republic Successor | `FRBKUS6S` | San Francisco | `FRBKUS6S_CORRIDOR` | `first-republic-successor.korenet.cloud` |

## Regulators / infrastructure
- Federal Reserve System · `FRNYUS33` — Fedwire RTGS + FedNow instant
- FDIC · `FDICUSWW` — Deposit insurance 250K USD
- Office of the Comptroller (OCC) · `OCCUUSWW` — National bank charter authority
- SEC · `SECUUSWW` — Securities regulation
- CHIPS Clearing House · `CHIPUS33` — CHIPS interbank clearing ~1.8T USD daily
- FedNow Service · `FEDNUSWW` — Instant payment rail 24/7/365
- CFTC · `CFTCUSWW` — Derivatives regulation
- FINRA · `FINRUSWW` — Broker-dealer regulation

## Sources (grounded, not fabricated)
- `korenet_infrastructure/sovereign/usa_topology.py`
- `korenet_infrastructure/sovereign/us_correspondent_bank_registry.py`
- `korenet_infrastructure/banking_rails/*.py`
- `korenet_portal/packs_meta/<bank>/`
