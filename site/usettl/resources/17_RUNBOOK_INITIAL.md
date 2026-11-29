# Recommended Initial Runbook — the Member Bank

**RB-<BANKNODEID>-INITIAL-001**

1. `nodedesk.usettl_member {"bankNodeId":"<bankNodeId>"}` — verify manifest +
   scopes on file.
2. Desk health: GET `http://<bankNodeId>-agent-node.korenet.svc.cluster.local:8080/health`.
3. Sovereign handshake: `nodedesk.sovereign_status` — expect CONNECTED.
4. Test crossing (internal rail, symbolic amount):
   `nodedesk.crossing_create` from `<bankNodeId>` to a peer member, reference
   `TEST-<BANKNODEID>-001`, phrase `CONFIRM NODE DESK CROSSING: TEST-...`.
5. Verify MATCHED → SETTLED; collect crossing record + certificate.
6. Ledger-finality + DLT anchor check on the crossing reference.
7. Teams notify ops channel: desk live, first crossing complete.
