# KoreVaults read-only MCP adapter

The default vault listing route is `GET /api/v1/vaults`, matching
`KoreNet.API/Controllers/VaultListController.cs`. Its response is a page:
`totalCount`, `page`, `pageSize`, and `vaults`. The adapter preserves those
fields without replacing a total with the current page length. An empty page,
even with totalCount zero, is not evidence of a zero reserve balance.

`KOREVAULTS_LIST_PATH` may explicitly select an approved alternate route,
including pagination query parameters. The legacy `/api/v1/vault-manager/list`
override retains its `total`/`vaults` response contract, but the adapter does
not retry it automatically when the canonical route fails.

Bearer authentication, client mTLS, LICK signing and source allowlisting
remain unchanged. HTTP 401/403, missing routes and malformed paginated
responses are failures, not empty successful results. Source fixes require a
separately approved candidate build and rollout before changing production.
They do not repair identity grants or establish asset backing.

From this directory:

```powershell
node .\node_modules\jest\bin\jest.js --runInBand
npm run typecheck
```
