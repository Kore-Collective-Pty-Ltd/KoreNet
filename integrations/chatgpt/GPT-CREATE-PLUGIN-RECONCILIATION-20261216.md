# ChatGPT Create Plugin reconciliation — 2026-12-16

## Source and scope

The current private owner-account Create Plugin release for KoreNet Sovereign Intelligence was inspected directly: version **0.20.5**, release `pluginrel_6b1c4fcce5688191ac021a2dd8aa2b65`. It contains 78 files (77 text, one PNG). All 77 text files were fetched from the owner account and compared against recovery commit `e61bd798eb4f6ea18b8f7d42be8a513d24209a5b`: 74 exact matches, no missing files. Three intentional differences are final-newline/whitespace or Python formatting in SHIPPING_STATUS.md, connections/secretless-mcp.json, and skills/ecosystem-control-centre/scripts/validate_catalogue.py. Existing repository formatting is retained. The binary logo has not been verified byte-for-byte; archive download did not return a readable ZIP. No secret or OAuth token was exported.

Eight omitted text files were restored: ENGINEERING-EXPANSION-0.18.0.md, V2-ENHANCEMENT-REGISTER.md, and the Azure Functions, Enterprise Management, KQL, AKS/Azure, Logic Apps and Sentinel skills. Seven of these also match the checked-in gateway-consolidation branch.

Exact-head text reconstruction passed the repository catalogue validator: 49 expected skills, 22 domains, 101 requested labels, runtime verification NOT_PERFORMED. These counts are the validator's actual scope, not evidence of live connected tools.

## Standalone app-backed Gateway

The separate private App-backed plugin is version 1.0.0, release `PluginRelease_dbac368d6dd08191aeffc0fe83327558`. Its generated internal package name differs from the user-facing display name. The Intelligence package's `.app.json` already points at the same App ID. The following exact two-file wrapper is retained as evidence, not installed as a second plugin or substituted for the main package.

### .app.json

```json
{
  "apps": {
    "dev-6b1c4422e7b48191b96f1208601f26b1": {
      "id": "asdk_app_6b1c4422e7b48191b96f1208601f26b1"
    }
  }
}
```

### .codex-plugin/plugin.json

```json
{
  "apps": "./.app.json",
  "author": {
    "name": "App developer"
  },
  "description": "KoreNet gateway with Microsoft Entra sign-in, fleet tools and governed operations.",
  "interface": {
    "capabilities": [],
    "category": "Other",
    "defaultPrompt": null,
    "developerName": "App developer",
    "displayName": "KoreNet Sovereign Gateway",
    "longDescription": "KoreNet gateway with Microsoft Entra sign-in, fleet tools and governed operations.",
    "shortDescription": "KoreNet gateway with Microsoft Entra sign-in, fleet tools and governed operations."
  },
  "name": "dev-6b1c4422e7b48191b96f1208601f26b1",
  "version": "1.0.0"
}
```

## Integration boundary

The user branch `gateway-consolidation` at `e825439803fa980310c513c4d8e9dcba54a47a0f` diverges from main (4 commits ahead, 98 behind at comparison time). It contains a broad workspace snapshot beyond plugin scope, including removed gateway security/build workflows. Its Intelligence package root manifest is v0.16.0 and lacks the current host and compatibility manifests. Do not substitute it wholesale for the reconciled v0.20.5 package. Review unrelated changes separately against current main.

Git source parity does not configure the ChatGPT host's App registration, OAuth redirect URI, tenant consent, server authentication, live tool discovery, production image or deployment. Preserve existing private scope and App ID; validate these operational controls separately before release. No production or financial action was performed.
