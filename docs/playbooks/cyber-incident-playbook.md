# Cyber Incident Playbook

## KoreNet Security Response — Compromise / Breach Handling

### Overview

Response to suspected or confirmed security compromise. Containment is prioritized over
evidence elegance; every containment step that touches production state is gated.

### Activation Criteria

- Confirmed or credibly suspected unauthorized access
- Malware, credential theft, or anomalous privileged activity detected
- Sentinel / KRPT security alerts with verified signals

### Containment Steps

1. Declare incident (`incident-create`, severity high/critical)
2. Isolate affected surface — network restriction, credential revocation, workload pause
3. Revoke/rotate suspected credentials through Key Vault paths only
4. Preserve evidence: logs, memory, event streams (see `evidence-create`/`evidence-seal`)
5. Eradicate: remove persistence, patch entry vector
6. Recover in stages; verify each stage before proceeding

### Hard Rules

- Never wipe a compromised host before evidence preservation is confirmed
- Never rotate a secret in place that must remain attributable — rotate forward, keep history
- Third-party/regulator disclosure follows `regulatory-request-playbook.md` timing
- Public/customer statements require executive approval

### Evidence Requirements

Chain of custody on all artifacts. Every containment action carries correlationId + actor.
Seal evidence before destructive remediation.
