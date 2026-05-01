# KoreNet Module White Papers

This directory contains technical white papers for each major module of the KoreNet
sovereign-grade financial orchestration platform. Each paper is a reference document
intended for architects, compliance officers, operators, and integrators.

Each paper ships in two forms: the editable markdown source (`*.md`) and the
sovereign institutional-grade PDF (`pdf/*.pdf`) with Kore Nation crest, seal,
watermark, heraldic architecture infographic, and formal cover.

| # | Module | Role | Markdown | Branded PDF |
|---|--------|------|----------|-------------|
| 1 | KoreNet.API | Core platform gateway and transfer orchestration | [korenet-api.md](./korenet-api.md) | [pdf/korenet-api.pdf](./pdf/korenet-api.pdf) |
| 2 | KoreChain | Ledger anchoring and validator network | [korechain.md](./korechain.md) | [pdf/korechain.pdf](./pdf/korechain.pdf) |
| 3 | KoreID | Identity, passport, and entitlement | [koreid.md](./koreid.md) | [pdf/koreid.pdf](./pdf/koreid.pdf) |
| 4 | KoreVault | Sovereign vault and institutional custody | [korevault.md](./korevault.md) | [pdf/korevault.pdf](./pdf/korevault.pdf) |
| 5 | KorePulse | Real-time monitoring and universal orchestration signals | [korepulse.md](./korepulse.md) | [pdf/korepulse.pdf](./pdf/korepulse.pdf) |
| 6 | Sentinel | Evidence-driven transaction monitoring and state machine | [sentinel.md](./sentinel.md) | [pdf/sentinel.pdf](./pdf/sentinel.pdf) |
| 7 | GBCC | Global Banking Correspondence and Clearing | [gbcc.md](./gbcc.md) | [pdf/gbcc.pdf](./pdf/gbcc.pdf) |
| 8 | KoreOrchestrator | Multi-level orchestration across modules and rails | [koreorchestrator.md](./koreorchestrator.md) | [pdf/koreorchestrator.pdf](./pdf/koreorchestrator.pdf) |
| 9 | LICK | Liquidity Instrument Control Kernel and signing layer | [lick.md](./lick.md) | [pdf/lick.pdf](./pdf/lick.pdf) |
| 10 | KoreMesh | Quantum-resistant satellite mesh transport | [koremesh.md](./koremesh.md) | [pdf/koremesh.pdf](./pdf/koremesh.pdf) |
| 11 | KoreBridge | Cross-chain and Bitcoin–Fiat bridge | [korebridge.md](./korebridge.md) | [pdf/korebridge.pdf](./pdf/korebridge.pdf) |
| 12 | KoreCard | Card issuance and processing (PCI-DSS) | [korecard.md](./korecard.md) | [pdf/korecard.pdf](./pdf/korecard.pdf) |
| 13 | KORS.GoLive | Genesis activation pipeline | [kors-golive.md](./kors-golive.md) | [pdf/kors-golive.pdf](./pdf/kors-golive.pdf) |
| 14 | Hummingbird | AI behavioural monitoring and sniff-trace | [hummingbird.md](./hummingbird.md) | [pdf/hummingbird.pdf](./pdf/hummingbird.pdf) |
| 15 | OmniView | Multi-tier ledger visibility (UV / Omnivision) | [omniview.md](./omniview.md) | [pdf/omniview.pdf](./pdf/omniview.pdf) |
| 16 | QU.E.S.T. | General Benjii strategic operations system | [quest.md](./quest.md) | [pdf/quest.pdf](./pdf/quest.pdf) |
| 17 | KoreTreasury | Institutional treasury and liquidity planning | [koretreasury.md](./koretreasury.md) | [pdf/koretreasury.pdf](./pdf/koretreasury.pdf) |
| 18 | PayLockX | Ultra-high-value payment orchestration and multi-sig | [paylockx.md](./paylockx.md) | [pdf/paylockx.pdf](./pdf/paylockx.pdf) |
| 19 | KoreNation | Sovereign jurisdiction policy and rail entitlement | [korenation.md](./korenation.md) | [pdf/korenation.pdf](./pdf/korenation.pdf) |
| 20 | KoreSettlement | SWIFT and ISO 20022 settlement engine | [koresettlement.md](./koresettlement.md) | [pdf/koresettlement.pdf](./pdf/koresettlement.pdf) |
| 21 | Escrow | Smart-contract escrow and atomic release | [escrow.md](./escrow.md) | [pdf/escrow.pdf](./pdf/escrow.pdf) |
| 22 | Kore Academy | Sovereign certification programme for the Kore Nation | [koreacademy.md](./koreacademy.md) | [pdf/koreacademy.pdf](./pdf/koreacademy.pdf) |
| 23 | KoreChain-DLT Certification | Distributed ledger certification pathway & Sovereign Validator Charter | [korechain-certification.md](./korechain-certification.md) | [pdf/korechain-certification.pdf](./pdf/korechain-certification.pdf) |
| 24 | KoreNet Certification — Role Families | Technical / Administrative / Governance / Operative role doctrine | [korenet-certification-roles.md](./korenet-certification-roles.md) | [pdf/korenet-certification-roles.pdf](./pdf/korenet-certification-roles.pdf) |
| 25 | KoreNet Certification Pathways | Named certification pathways and course combinations across Academy, DLT, and role families | [certification-pathways.md](./certification-pathways.md) | [pdf/certification-pathways.pdf](./pdf/certification-pathways.pdf) |
| 26 | KoreNet Certification Pathway Employer Matrix | Employer-facing quick-reference matrix for pathway hiring, staffing, and registrar review | [certification-pathway-employer-matrix.md](./certification-pathway-employer-matrix.md) | [pdf/certification-pathway-employer-matrix.pdf](./pdf/certification-pathway-employer-matrix.pdf) |

## Rebuilding the PDFs

The full pack is regenerated from the markdown sources with:

```bash
pip install playwright pypdf markdown Pillow
playwright install chromium
python3 docs/whitepapers/build/build_pdfs.py
```

Outputs land in `docs/whitepapers/pdf/` (final branded PDFs) and
`docs/whitepapers/infographics/` (standalone SVG architecture diagrams).
Brand assets live in `docs/whitepapers/assets/`; build scripts and the
metadata manifest live in `docs/whitepapers/build/`.

## Cross-Cutting Principles

All KoreNet modules are designed around the same non-negotiable principles,
restated here so individual papers can assume them:

- **Evidence-driven.** No transaction state change is accepted without
  cryptographic evidence (ISO 20022 messages, SWIFT MT acknowledgements, bank
  acknowledgements, blockchain confirmations, or a system-generated
  `TIMEOUT_BREACH`).
- **Policy-gated.** Every state transition and every external call is gated
  against policy (entitlement, compliance, rate-limit, jurisdiction, and
  sanctions checks) before execution.
- **Audit-anchored.** Every accepted operation produces an immutable audit
  record with SHA-256 payload hashing and forward-chained record hashes.
  Audit is mirrored to the KoreChain anchor layer (double-anchoring).
- **LICK-signed.** Production operations are signed by the LICK kernel
  (HMAC-SHA256 or RSA-4096 via Azure HSM) before being accepted by any
  downstream module.
- **Fail-closed.** Any validation failure, policy violation, or evidence gap
  halts execution. The platform never "best-effort" proceeds with partial
  evidence.

## Platform Context

KoreNet is built on .NET 10 / ASP.NET Core for the module mesh, with a Python
FastAPI control plane (`korenet_infrastructure`) for rail connectors and
sovereign services. Modules communicate over gRPC on the internal fabric and
expose REST + SignalR at the edge through `KoreNet.API`. Persistence is
PostgreSQL with Redis caching; messaging is Azure Service Bus; deployment is
Kubernetes (AKS) with Helm umbrella charts under `Infrastructure/helm/`.

## Document Conventions

Each white paper follows the same outline:

1. **Abstract** — one-paragraph summary.
2. **Scope & Positioning** — what the module is and is not.
3. **Architecture** — components, data flow, deployment shape.
4. **Key Concepts** — domain terms specific to the module.
5. **Public Interfaces** — REST, gRPC, and event surfaces.
6. **Security & Compliance** — trust model, standards, controls.
7. **Data & Persistence** — schema highlights, retention, anchoring.
8. **Operations** — configuration, observability, SLOs.
9. **Integration Points** — upstream and downstream modules.
10. **References** — source locations inside this repository.

## Source of Truth

The papers reflect the state of the repository at the commit that introduced
them. For the authoritative behaviour, always consult the source directories
referenced in each paper's "References" section.
