# Approval and signing process

BPMN 2.0 source: [approval-signing-process.bpmn](./approval-signing-process.bpmn) (opens in any BPMN modeller).
This is a documented model. No BPMN engine executes it. Teams bot cards link here.

```mermaid
flowchart LR
    A([Request raised]) --> B[Review in inbox<br/>signing.korenet.cloud]
    B --> C{Item type?}
    C -->|escrow| D[Escrow sign-off<br/>owner, or two distinct signers]
    C -->|approval| E[Workflow approval<br/>maker-checker]
    C -->|envelope| F[Quorum envelope signatures]
    D --> G[Record decision and evidence]
    E --> G
    F --> G
    G --> H[Runbook gate and PNR preflight]
    H --> I[Bank leg dispatched separately]
    I --> J[Notify Teams]
    J --> K([Closed])
```
