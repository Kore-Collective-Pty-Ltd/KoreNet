# Recipient acknowledgement protocol

The dispatch correlation is the UUID in the agent-mail envelope. The Benjii plan can have a separate orchestrationCorrelationId. A successful dispatch writes the message to the mailbox. A worker checkpoint or completion requires separate evidence.

## Recipient

1. Use the existing QUEST-authenticated recipient inbox. Bind the connector and each recipient to their respective identities with AGENT_MAIL_RECIPIENT_BINDINGS. Do not use the historical namespace-wide change feed.
2. Validate the original destination, authorisation and message ID. Commit the message to the recipient's own durable inbox with a unique constraint on message ID. Only the recipient can attest this commit. The gateway cannot issue an acknowledgement on its behalf.
3. Have the recipient's authorised signer produce a compact Ed25519 JWS. The protected header has exactly alg (EdDSA), typ (agent-ack+jwt) and kid (the configured key ID). The payload has exactly these claims.

| Claim | Required value |
| --- | --- |
| iss | Exact destination agent slug from the original dispatch |
| aud | chatgpt-sovereign-connector |
| sub | Original 32-character lowercase hexadecimal message ID |
| correlationId | Original dispatch UUID |
| event | agent-mail.committed |
| jti | UUID of the durable recipient receipt |
| iat | Integer Unix timestamp in seconds, after commit |

4. Return an agent-message through the authenticated agent-mail channel to chatgpt-sovereign-connector, with its own correlation UUID, inReplyTo set to the dispatch UUID and message set to `agent-ack:<messageId>:<compact JWS>`. A replay of the same receipt does not represent new work. If an earlier dispatch lacks the ID, reconcile against the exact gateway record and original content before signing. Never issue a receipt based on an old RESPONDED label.

## Gateway

Provision AGENT_MAIL_RECEIPT_KEYS with a JSON array of trusted public key bindings containing agent, kid and publicKey (Ed25519 SPKI PEM). Use only independently verified recipient keys. No private key belongs in the gateway. Keep the durable NODE_DESK_CROSSING_STORE_DIR available across restarts. Unset, ambiguous and revoked bindings cannot verify receipts. Retiring a key makes its old receipts unverified until separately reconciled.

Call agents.inbox with verifiedOnly=true and the dispatch UUID. Check receipts for the specific message ID. The result separates receipts from reply messages. A verified receipt attests only the recipient's durable acceptance. Missing receipts return INBOX_NOT_VERIFIED. Old status labels remain on disk for investigation and are excluded from the verified view. Do not resend a dispatch to test this.

## Release checks

Build and test the gateway with the matching Benjii recipient inbox. Verify denial without QUEST, wrong recipient isolation, commit-before-ACK on the intended recipient, replay, key revocation, disk failure and an independent worker checkpoint. Roll back to the previous approved image if necessary. Preserve the mailbox and ignore unauthenticated terminal labels during rollback.
